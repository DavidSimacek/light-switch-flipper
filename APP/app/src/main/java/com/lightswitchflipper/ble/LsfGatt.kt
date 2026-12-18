package com.lightswitchflipper.ble

import android.annotation.SuppressLint
import android.bluetooth.BluetoothDevice
import android.bluetooth.BluetoothGatt
import android.bluetooth.BluetoothGattCallback
import android.bluetooth.BluetoothGattCharacteristic
import android.bluetooth.BluetoothGattDescriptor
import android.bluetooth.BluetoothProfile
import android.bluetooth.BluetoothStatusCodes
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import com.lightswitchflipper.protocol.Lsf
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.channels.ReceiveChannel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withTimeout
import java.io.IOException

/**
 * One GATT connection to a flipper, as suspend functions. Android allows a
 * single outstanding GATT operation, so every operation takes [opLock] and
 * waits for its callback. Notifications from the Response characteristic
 * arrive on [notifications].
 *
 * Single use: make a new one for every connection. Callers must hold
 * BLUETOOTH_CONNECT (the UI asks before connecting).
 */
@SuppressLint("MissingPermission")
class LsfGatt(private val context: Context, val device: BluetoothDevice) {
    private var gatt: BluetoothGatt? = null
    private val opLock = Mutex()
    private var pending: CompletableDeferred<Any?>? = null
    private var connected = CompletableDeferred<Unit>()
    private val notifyChannel = Channel<ByteArray>(Channel.UNLIMITED)
    private val _isConnected = MutableStateFlow(false)

    val isConnected: StateFlow<Boolean> = _isConnected
    val notifications: ReceiveChannel<ByteArray> = notifyChannel

    private val callback = object : BluetoothGattCallback() {
        override fun onConnectionStateChange(g: BluetoothGatt, status: Int, newState: Int) {
            if (newState == BluetoothProfile.STATE_CONNECTED && status == BluetoothGatt.GATT_SUCCESS) {
                _isConnected.value = true
                connected.complete(Unit)
            } else if (newState == BluetoothProfile.STATE_DISCONNECTED) {
                _isConnected.value = false
                val err = IOException("disconnected (status $status)")
                connected.completeExceptionally(err)
                pending?.completeExceptionally(err)
                notifyChannel.close(err)
                g.close()
            }
        }

        override fun onServicesDiscovered(g: BluetoothGatt, status: Int) = finish(status, null)

        override fun onMtuChanged(g: BluetoothGatt, mtu: Int, status: Int) = finish(status, mtu)

        override fun onCharacteristicRead(
            g: BluetoothGatt, c: BluetoothGattCharacteristic, value: ByteArray, status: Int,
        ) = finish(status, value)

        override fun onCharacteristicWrite(g: BluetoothGatt, c: BluetoothGattCharacteristic, status: Int) =
            finish(status, null)

        override fun onDescriptorWrite(g: BluetoothGatt, d: BluetoothGattDescriptor, status: Int) =
            finish(status, null)

        override fun onCharacteristicChanged(
            g: BluetoothGatt, c: BluetoothGattCharacteristic, value: ByteArray,
        ) {
            if (c.uuid == Lsf.RESPONSE) notifyChannel.trySend(value)
        }
    }

    private fun finish(status: Int, value: Any?) {
        val p = pending ?: return
        if (status == BluetoothGatt.GATT_SUCCESS) p.complete(value)
        else p.completeExceptionally(IOException("GATT error $status"))
    }

    /** Runs one GATT operation: [start] returns false if Android refused it. */
    private suspend fun <T> op(timeoutMs: Long = 5000, start: (BluetoothGatt) -> Boolean): T =
        opLock.withLock {
            val g = gatt ?: throw IOException("not connected")
            val d = CompletableDeferred<Any?>()
            pending = d
            try {
                if (!start(g)) throw IOException("GATT busy")
                @Suppress("UNCHECKED_CAST")
                withTimeout(timeoutMs) { d.await() } as T
            } finally {
                pending = null
            }
        }

    private fun characteristic(uuid: java.util.UUID): BluetoothGattCharacteristic =
        gatt?.getService(Lsf.SERVICE)?.getCharacteristic(uuid)
            ?: throw IOException("not a light switch flipper (service missing)")

    /** Connects, discovers, raises the MTU and subscribes to Response. */
    suspend fun connect() {
        connected = CompletableDeferred()
        // The replacement (connectGatt with BluetoothGattConnectionSettings)
        // only exists from API 37; minSdk is 33.
        @Suppress("DEPRECATION")
        gatt = device.connectGatt(context, false, callback, BluetoothDevice.TRANSPORT_LE)
            ?: throw IOException("connectGatt failed")
        withTimeout(15_000) { connected.await() }
        op<Any?>(10_000) { it.discoverServices() }
        val mtu: Int = op { it.requestMtu(247) }
        if (mtu < Lsf.MIN_MTU) throw IOException("MTU too small ($mtu)")

        val resp = characteristic(Lsf.RESPONSE)
        gatt!!.setCharacteristicNotification(resp, true)
        val cccd = resp.getDescriptor(Lsf.CCCD) ?: throw IOException("no CCCD on Response")
        op<Any?> {
            it.writeDescriptor(cccd, BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE) ==
                BluetoothStatusCodes.SUCCESS
        }
    }

    suspend fun readSession(): ByteArray {
        val c = characteristic(Lsf.SESSION)
        return op { it.readCharacteristic(c) }
    }

    suspend fun writeControl(frame: ByteArray) {
        val c = characteristic(Lsf.CONTROL)
        op<Any?> {
            it.writeCharacteristic(c, frame, BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT) ==
                BluetoothStatusCodes.SUCCESS
        }
    }

    fun close() {
        gatt?.disconnect()
        gatt?.close()
        gatt = null
        _isConnected.value = false
        notifyChannel.close()
    }

    /**
     * Bonds with the device unless it already is. On the open-pairing
     * firmware Android just asks "Pair?"; with a passkey it asks for the
     * 6 digits. Throws if the user cancels or pairing fails.
     */
    suspend fun bond(timeoutMs: Long = 60_000) {
        if (device.bondState == BluetoothDevice.BOND_BONDED) return
        val done = CompletableDeferred<Unit>()
        val receiver = object : BroadcastReceiver() {
            override fun onReceive(c: Context, i: Intent) {
                val d = i.getParcelableExtra(BluetoothDevice.EXTRA_DEVICE, BluetoothDevice::class.java)
                if (d?.address != device.address) return
                when (i.getIntExtra(BluetoothDevice.EXTRA_BOND_STATE, BluetoothDevice.ERROR)) {
                    BluetoothDevice.BOND_BONDED -> done.complete(Unit)
                    BluetoothDevice.BOND_NONE -> done.completeExceptionally(
                        IOException("pairing failed or cancelled"))
                }
            }
        }
        context.registerReceiver(receiver, IntentFilter(BluetoothDevice.ACTION_BOND_STATE_CHANGED),
            Context.RECEIVER_EXPORTED)
        try {
            if (!device.createBond()) throw IOException("Android refused to start pairing")
            withTimeout(timeoutMs) { done.await() }
        } finally {
            context.unregisterReceiver(receiver)
        }
    }
}
