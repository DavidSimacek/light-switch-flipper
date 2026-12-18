package com.lightswitchflipper.data

import android.content.Context
import com.lightswitchflipper.protocol.LogRecord
import java.io.File

/**
 * Local copy of the device's event log: the raw 20-byte records, appended
 * as they're fetched, so only new events travel over BLE.
 */
class LogStore(context: Context) {
    private val file = File(context.filesDir, "events.bin")

    fun load(): List<LogRecord> {
        if (!file.exists()) return emptyList()
        val bytes = file.readBytes()
        return List(bytes.size / LogRecord.LEN) { LogRecord.parse(bytes, it * LogRecord.LEN) }
    }

    fun append(records: List<LogRecord>) {
        if (records.isEmpty()) return
        file.appendBytes(records.fold(ByteArray(0)) { acc, r -> acc + r.encode() })
    }

    fun clear() {
        file.delete()
    }
}
