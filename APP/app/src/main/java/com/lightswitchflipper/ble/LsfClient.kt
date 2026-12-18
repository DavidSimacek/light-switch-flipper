package com.lightswitchflipper.ble

import com.lightswitchflipper.protocol.Action
import com.lightswitchflipper.protocol.DeviceState
import com.lightswitchflipper.protocol.FrameCodec
import com.lightswitchflipper.protocol.Incoming
import com.lightswitchflipper.protocol.KeyList
import com.lightswitchflipper.protocol.LogPage
import com.lightswitchflipper.protocol.Lsf
import com.lightswitchflipper.protocol.Motion
import com.lightswitchflipper.protocol.Op
import com.lightswitchflipper.protocol.ProtocolException
import com.lightswitchflipper.protocol.SchedEntry
import com.lightswitchflipper.protocol.StatusException
import com.lightswitchflipper.protocol.le
import com.lightswitchflipper.protocol.setTimePayload
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withTimeout

/**
 * A protocol session on a connected [LsfGatt]: one request at a time, each
 * answered by a response with the same counter. STATE events can arrive in
 * between and go to [events]. With key == null the session runs on the
 * bonded link (slot 0xFF), which only allows the key commands.
 */
class LsfClient(
    private val gatt: LsfGatt,
    private val key: ByteArray?,
    private val slot: Int,
) {
    private lateinit var codec: FrameCodec
    private val responses = Channel<Incoming.Response>(Channel.UNLIMITED)
    private val _events = MutableSharedFlow<DeviceState>(extraBufferCapacity = 16)
    private val lock = Mutex()
    private var reader: Job? = null

    val events: SharedFlow<DeviceState> = _events

    /** Reads the session nonce and starts dispatching notifications. */
    suspend fun start(scope: CoroutineScope) {
        codec = FrameCodec(key, slot, gatt.readSession())
        reader = scope.launch {
            try {
                for (frame in gatt.notifications) {
                    when (val m = codec.parse(frame)) {
                        is Incoming.StateEvent -> _events.emit(m.state)
                        is Incoming.Response -> responses.send(m)
                    }
                }
            } catch (e: ProtocolException) {
                responses.close(e)
                gatt.close()
            } finally {
                responses.close()
            }
        }
    }

    fun stop() {
        reader?.cancel()
    }

    suspend fun request(op: Op, payload: ByteArray = ByteArray(0)): ByteArray = lock.withLock {
        val (counter, frame) = codec.request(op, payload)
        gatt.writeControl(frame)
        withTimeout(5000) {
            var r: Incoming.Response
            do {
                r = responses.receive()
            } while (r.counter != counter) // skip a late reply to a timed-out request
            if (r.op != (op.code or 0x80)) throw ProtocolException("reply to the wrong command")
            if (r.status != 0) throw StatusException(op, r.status)
            r.payload
        }
    }

    suspend fun getState() = DeviceState.parse(request(Op.GET_STATE))

    suspend fun action(a: Action) {
        request(Op.ACTION, byteArrayOf(a.code.toByte()))
    }

    suspend fun jog(us: Int) {
        request(Op.JOG, le(2).putShort(us.toShort()).array())
    }

    suspend fun setTime(utc: Long, posixTz: String) {
        request(Op.SET_TIME, setTimePayload(utc, posixTz))
    }

    suspend fun getMotion() = Motion.parse(request(Op.GET_MOTION))

    suspend fun setMotion(m: Motion) {
        request(Op.SET_MOTION, m.encode())
    }

    suspend fun getSchedule(): List<SchedEntry> =
        (0 until Lsf.SCHED_MAX).map { SchedEntry.parse(request(Op.GET_SCHED, byteArrayOf(it.toByte()))) }

    suspend fun setSched(e: SchedEntry) {
        request(Op.SET_SCHED, e.encode())
    }

    suspend fun listKeys(): KeyList {
        val p = request(Op.LIST_KEYS)
        return KeyList(p[0].toInt() and 0xFF, p[1].toInt() and 0xFF)
    }

    suspend fun addKey(slot: Int): ByteArray = request(Op.ADD_KEY, byteArrayOf(slot.toByte()))

    suspend fun factoryReset() {
        request(Op.FACTORY_RESET)
    }

    suspend fun getLog(from: Long): LogPage =
        LogPage.parse(request(Op.GET_LOG, le(4).putInt(from.toInt()).array()))
}
