package com.lightswitchflipper.ble

import android.annotation.SuppressLint
import android.bluetooth.BluetoothDevice
import android.bluetooth.BluetoothManager
import android.bluetooth.le.ScanCallback
import android.bluetooth.le.ScanFilter
import android.bluetooth.le.ScanResult
import android.bluetooth.le.ScanSettings
import android.content.Context
import android.os.ParcelUuid
import com.lightswitchflipper.protocol.Lsf
import kotlinx.coroutines.channels.awaitClose
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.callbackFlow

data class Found(val device: BluetoothDevice, val name: String, val rssi: Int)

/** Advertising flippers (filtered on our service UUID), while collected. */
@SuppressLint("MissingPermission")
fun scanFlippers(context: Context): Flow<Found> = callbackFlow {
    val scanner = context.getSystemService(BluetoothManager::class.java)?.adapter?.bluetoothLeScanner
    if (scanner == null) {
        close(IllegalStateException("Bluetooth is off"))
        return@callbackFlow
    }
    val cb = object : ScanCallback() {
        override fun onScanResult(type: Int, r: ScanResult) {
            trySend(Found(r.device, r.scanRecord?.deviceName ?: r.device.name ?: r.device.address, r.rssi))
        }

        override fun onScanFailed(errorCode: Int) {
            close(IllegalStateException("scan failed ($errorCode)"))
        }
    }
    val filter = ScanFilter.Builder().setServiceUuid(ParcelUuid(Lsf.SERVICE)).build()
    val settings = ScanSettings.Builder().setScanMode(ScanSettings.SCAN_MODE_LOW_LATENCY).build()
    scanner.startScan(listOf(filter), settings, cb)
    awaitClose { scanner.stopScan(cb) }
}

fun bluetoothAdapter(context: Context) = context.getSystemService(BluetoothManager::class.java)?.adapter
