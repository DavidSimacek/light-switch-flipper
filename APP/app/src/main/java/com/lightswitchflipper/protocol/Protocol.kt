package com.lightswitchflipper.protocol

import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.security.MessageDigest
import java.util.UUID
import javax.crypto.Mac
import javax.crypto.spec.SecretKeySpec

/*
 * BLE control protocol v1, as specified in SW/docs/ble-protocol.md (the
 * firmware side is SW/src/proto.c, the reference client SW/tools/ble_client.py).
 * Transport-free: this file only builds and checks frames.
 */
object Lsf {
    val SERVICE: UUID = UUID.fromString("9e1f0001-6c73-4a66-8a2b-5d3c4f7e1a00")
    val SESSION: UUID = UUID.fromString("9e1f0002-6c73-4a66-8a2b-5d3c4f7e1a00")
    val CONTROL: UUID = UUID.fromString("9e1f0003-6c73-4a66-8a2b-5d3c4f7e1a00")
    val RESPONSE: UUID = UUID.fromString("9e1f0004-6c73-4a66-8a2b-5d3c4f7e1a00")
    val CCCD: UUID = UUID.fromString("00002902-0000-1000-8000-00805f9b34fb")

    const val VERSION = 1
    const val SLOT_LINK = 0xFF
    const val KEY_SLOTS = 4
    const val KEY_LEN = 16
    const val NONCE_LEN = 16
    const val MAC_LEN = 8
    const val SCHED_MAX = 16
    const val MIN_MTU = 100
    const val EVENT_OP = 0xC0
}

enum class Op(val code: Int) {
    GET_STATE(0x01), ACTION(0x02), JOG(0x03), SET_TIME(0x04), GET_MOTION(0x05),
    SET_MOTION(0x06), GET_SCHED(0x07), SET_SCHED(0x08), LIST_KEYS(0x09), ADD_KEY(0x0A),
    REMOVE_KEY(0x0B), FACTORY_RESET(0x0C), GET_LOG(0x0D),
}

enum class Action(val code: Int) { ON(1), OFF(2), IDLE(3), RELEASE(4) }

enum class SwitchState { UNKNOWN, ON, OFF }

/** The device answered with a non-zero status. */
class StatusException(val op: Op, val status: Int) :
    Exception("${op.name}: ${statusText(status)}")

/** A frame that doesn't check out: wrong key, spoofed device or a bug. */
class ProtocolException(message: String) : Exception(message)

fun statusText(status: Int): String = when (status) {
    0 -> "ok"
    1 -> "bad frame"
    3 -> "busy, a flip is running"
    4 -> "invalid value"
    5 -> "not calibrated: set ON and OFF first"
    6 -> "needs the bonded link"
    7 -> "no such key"
    8 -> "unknown command (firmware too old?)"
    9 -> "storage error"
    else -> "status $status"
}

fun le(size: Int): ByteBuffer = ByteBuffer.allocate(size).order(ByteOrder.LITTLE_ENDIAN)
fun ByteArray.le(): ByteBuffer = ByteBuffer.wrap(this).order(ByteOrder.LITTLE_ENDIAN)

/** First 8 bytes of HMAC-SHA256(key, nonce || body). */
fun frameMac(key: ByteArray, nonce: ByteArray, body: ByteArray): ByteArray {
    val mac = Mac.getInstance("HmacSHA256")
    mac.init(SecretKeySpec(key, "HmacSHA256"))
    mac.update(nonce)
    return mac.doFinal(body).copyOf(Lsf.MAC_LEN)
}

sealed interface Incoming {
    data class Response(val counter: Long, val op: Int, val status: Int, val payload: ByteArray) :
        Incoming

    data class StateEvent(val state: DeviceState) : Incoming
}

/**
 * One connection's framing: the nonce read from the Session characteristic,
 * the key slot (or [Lsf.SLOT_LINK] with no key, on the bonded link) and the
 * request counter, which must grow strictly within the connection.
 */
class FrameCodec(private val key: ByteArray?, slot: Int, private val nonce: ByteArray) {
    val slot: Int = if (key != null) slot else Lsf.SLOT_LINK
    var counter: Long = 0
        private set

    init {
        require(nonce.size == Lsf.NONCE_LEN) { "nonce must be ${Lsf.NONCE_LEN} bytes" }
        require(key == null || key.size == Lsf.KEY_LEN) { "key must be ${Lsf.KEY_LEN} bytes" }
    }

    /** Returns the counter used and the frame to write to Control. */
    fun request(op: Op, payload: ByteArray = ByteArray(0)): Pair<Long, ByteArray> {
        counter++
        val body = le(7 + payload.size).apply {
            put(Lsf.VERSION.toByte()); put(slot.toByte()); putInt(counter.toInt())
            put(op.code.toByte()); put(payload)
        }.array()
        val tag = if (key != null) frameMac(key, nonce, body) else ByteArray(Lsf.MAC_LEN)
        return counter to body + tag
    }

    fun parse(frame: ByteArray): Incoming {
        if (frame.size < 7 + Lsf.MAC_LEN) throw ProtocolException("short frame (${frame.size} bytes)")
        val body = frame.copyOfRange(0, frame.size - Lsf.MAC_LEN)
        val tag = frame.copyOfRange(frame.size - Lsf.MAC_LEN, frame.size)
        if (key != null && !MessageDigest.isEqual(tag, frameMac(key, nonce, body))) {
            throw ProtocolException("response MAC mismatch: wrong key or not our device")
        }
        val b = body.le()
        if (b.get().toInt() != Lsf.VERSION) throw ProtocolException("unknown protocol version")
        val counter = b.int.toLong() and 0xFFFFFFFFL
        val op = b.get().toInt() and 0xFF
        val status = b.get().toInt() and 0xFF
        val payload = body.copyOfRange(7, body.size)
        return if (op == Lsf.EVENT_OP) {
            Incoming.StateEvent(DeviceState.parse(payload))
        } else {
            Incoming.Response(counter, op, status, payload)
        }
    }
}

/** STATE, 18 bytes. */
data class DeviceState(
    val switch: SwitchState,
    val busy: Boolean,
    val timeValid: Boolean,
    val calibrated: Boolean,
    val passkeySet: Boolean,
    val pairingOpen: Boolean,
    val utc: Long,          // -1 if the clock isn't synced
    val pulseUs: Int,       // 0 = servo limp
    val keyMask: Int,
    val bonds: Int,
    val fwMajor: Int,
    val fwMinor: Int,
) {
    companion object {
        const val LEN = 18

        fun parse(p: ByteArray): DeviceState {
            if (p.size < LEN) throw ProtocolException("short STATE")
            val b = p.le()
            b.get() // proto version
            val sw = b.get().toInt()
            val busy = b.get().toInt() != 0
            val flags = b.get().toInt()
            val utc = b.long
            val pulse = b.short.toInt() and 0xFFFF
            val keys = b.get().toInt() and 0xFF
            val bonds = b.get().toInt() and 0xFF
            val fw = b.short.toInt() and 0xFFFF
            return DeviceState(
                switch = SwitchState.entries.getOrElse(sw) { SwitchState.UNKNOWN },
                busy = busy,
                timeValid = flags and 1 != 0,
                calibrated = flags and 2 != 0,
                passkeySet = flags and 4 != 0,
                pairingOpen = flags and 8 != 0,
                utc = utc, pulseUs = pulse, keyMask = keys, bonds = bonds,
                fwMajor = fw shr 8, fwMinor = fw and 0xFF,
            )
        }
    }
}

enum class EndMode(val label: String) {
    IDLE_RELEASE("Back to idle, release"),
    IDLE_HOLD("Back to idle, hold 3 s"),
    STAY_RELEASE("Stay, release"),
    STAY_HOLD("Stay, hold 3 s"),
}

/** MOTION, 17 bytes. */
data class Motion(
    val onUs: Int, val offUs: Int, val idleUs: Int,
    val kickOnUs: Int, val kickOffUs: Int,
    val kickMs: Int, val travelMs: Int, val returnMs: Int,
    val endMode: EndMode,
) {
    fun encode(): ByteArray = le(LEN).apply {
        listOf(onUs, offUs, idleUs, kickOnUs, kickOffUs, kickMs, travelMs, returnMs)
            .forEach { putShort(it.toShort()) }
        put(endMode.ordinal.toByte())
    }.array()

    companion object {
        const val LEN = 17
        const val CLAMP_MIN_US = 600
        const val CLAMP_MAX_US = 2400

        fun parse(p: ByteArray): Motion {
            if (p.size < LEN) throw ProtocolException("short MOTION")
            val b = p.le()
            val v = IntArray(8) { b.short.toInt() and 0xFFFF }
            return Motion(v[0], v[1], v[2], v[3], v[4], v[5], v[6], v[7],
                EndMode.entries.getOrElse(b.get().toInt()) { EndMode.IDLE_RELEASE })
        }
    }

    /** Same checks as the firmware (config.c motion_valid), or null if fine. */
    fun problem(): String? {
        val inClamp = { us: Int -> us in CLAMP_MIN_US..CLAMP_MAX_US }
        if (!inClamp(onUs) || !inClamp(offUs) || !inClamp(idleUs)) {
            return "Positions must be within $CLAMP_MIN_US–$CLAMP_MAX_US µs"
        }
        if (onUs != idleUs && offUs != idleUs && (onUs > idleUs) == (offUs > idleUs)) {
            return "ON and OFF must be on opposite sides of idle"
        }
        if (kickOnUs > kotlin.math.abs(offUs - idleUs) || kickOffUs > kotlin.math.abs(onUs - idleUs)) {
            return "A kick can't go past the opposite end point"
        }
        if (kickMs > 2000 || travelMs > 3000 || returnMs > 3000) {
            return "Kick ≤ 2000 ms, travel and return ≤ 3000 ms"
        }
        return null
    }
}

/** One schedule entry; days bit 0 = Monday … bit 6 = Sunday. */
data class SchedEntry(
    val index: Int,
    val enabled: Boolean,
    val days: Int,
    val hour: Int,
    val minute: Int,
    val action: Action,
) {
    val used: Boolean get() = enabled || days != 0

    fun encode(): ByteArray = byteArrayOf(
        index.toByte(), (if (enabled) 1 else 0).toByte(), days.toByte(), hour.toByte(),
        minute.toByte(), action.code.toByte(),
    )

    companion object {
        fun parse(p: ByteArray): SchedEntry {
            if (p.size < 6) throw ProtocolException("short SCHED")
            return SchedEntry(
                index = p[0].toInt(), enabled = p[1].toInt() != 0, days = p[2].toInt() and 0x7F,
                hour = p[3].toInt(), minute = p[4].toInt(),
                action = if (p[5].toInt() == Action.ON.code) Action.ON else Action.OFF,
            )
        }

        fun cleared(index: Int) = SchedEntry(index, false, 0, 0, 0, Action.OFF)
    }
}

data class KeyList(val mask: Int, val sessionSlot: Int) {
    fun freeSlot(): Int? = (0 until Lsf.KEY_SLOTS).firstOrNull { mask and (1 shl it) == 0 }
}

/** SET_TIME payload: UTC seconds, then the POSIX TZ. */
fun setTimePayload(utc: Long, posixTz: String): ByteArray {
    val tz = posixTz.toByteArray(Charsets.US_ASCII)
    return le(9 + tz.size).apply { putLong(utc); put(1); put(tz) }.array()
}
