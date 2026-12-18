package com.lightswitchflipper.protocol

/*
 * Event log records (docs/ble-protocol.md, "Event log"; firmware:
 * SW/src/evlog.h). 20 bytes each, read with GET_LOG three at a time.
 */

data class LogRecord(
    val seq: Long,
    val time: Long,   // UTC seconds, or seconds since boot when [uptime]
    val boot: Int,
    val type: Int,
    val flags: Int,
    val src: Int,
    val data: ByteArray,
) {
    val uptime: Boolean get() = flags and F_UPTIME != 0
    val x: Boolean get() = flags and F_X != 0

    fun encode(): ByteArray = le(LEN).apply {
        putInt(seq.toInt()); putInt(time.toInt()); putShort(boot.toShort())
        put(type.toByte()); put(flags.toByte()); put(src.toByte()); put(data.copyOf(7))
    }.array()

    override fun equals(other: Any?) = other is LogRecord && encode().contentEquals(other.encode())
    override fun hashCode() = encode().contentHashCode()

    companion object {
        const val LEN = 20
        const val F_UPTIME = 1
        const val F_X = 2

        fun parse(p: ByteArray, off: Int = 0): LogRecord {
            val b = p.copyOfRange(off, off + LEN).le()
            return LogRecord(
                seq = b.int.toLong() and 0xFFFFFFFFL,
                time = b.int.toLong() and 0xFFFFFFFFL,
                boot = b.short.toInt() and 0xFFFF,
                type = b.get().toInt() and 0xFF,
                flags = b.get().toInt() and 0xFF,
                src = b.get().toInt() and 0xFF,
                data = p.copyOfRange(off + 13, off + LEN),
            )
        }
    }
}

/** GET_LOG response: where to continue, and up to three records. */
data class LogPage(val resume: Long, val records: List<LogRecord>) {
    companion object {
        fun parse(p: ByteArray): LogPage {
            if (p.size < 5) throw ProtocolException("short GET_LOG response")
            val b = p.le()
            val resume = b.int.toLong() and 0xFFFFFFFFL
            val n = b.get().toInt()
            if (p.size < 5 + n * LogRecord.LEN) throw ProtocolException("truncated GET_LOG")
            return LogPage(resume, List(n) { LogRecord.parse(p, 5 + it * LogRecord.LEN) })
        }
    }
}

object EventText {
    private val types = mapOf(
        1 to "Boot", 2 to "Time sync", 3 to "Switch", 4 to "Servo released", 5 to "Firmware",
        6 to "Config", 7 to "Security", 8 to "Schedule skipped", 9 to "Log dropped", 10 to "Crash",
    )
    private val actions = mapOf(1 to "ON", 2 to "OFF", 3 to "idle", 4 to "release")
    private val results = mapOf(0 to "done", 1 to "busy", 2 to "not calibrated", 3 to "invalid")
    private val fwKinds = mapOf(
        1 to "upload refused (not newer)", 2 to "upload complete, test boot next", 3 to "test boot",
        4 to "confirmed", 5 to "test boot unhealthy, reverting", 6 to "rolled back from",
        7 to "confirm failed",
    )
    private val resetCauses = listOf(
        "pin", "software", "brownout", "power-on", "watchdog", "debug", "security",
        "low-power wake", "CPU lockup", "parity", "PLL", "clock", "hardware", "user", "temperature",
    )

    fun type(r: LogRecord): String = types[r.type] ?: "Type ${r.type}"

    fun source(src: Int): String = when {
        src == 0x00 -> "firmware"
        src == 0x01 -> "serial"
        src == 0x1F -> "phone (bonded link)"
        src and 0xF0 == 0x10 -> "key slot ${src and 0x0F}"
        src and 0xF0 == 0x20 -> "schedule #${src and 0x0F}"
        else -> "source $src"
    }

    private fun u16(d: ByteArray, o: Int) = (d[o].toInt() and 0xFF) or ((d[o + 1].toInt() and 0xFF) shl 8)
    private fun u32(d: ByteArray, o: Int) = d.copyOfRange(o, o + 4).le().int.toLong() and 0xFFFFFFFFL
    private fun i32(d: ByteArray, o: Int) = d.copyOfRange(o, o + 4).le().int
    private fun ver(d: ByteArray, o: Int) = "${d[o].toInt() and 0xFF}.${d[o + 1].toInt() and 0xFF}.${d[o + 2].toInt() and 0xFF}"

    fun days(mask: Int): String {
        val names = listOf("Mo", "Tu", "We", "Th", "Fr", "Sa", "Su")
        return when (mask) {
            0x7F -> "every day"
            0x1F -> "weekdays"
            0x60 -> "weekends"
            else -> names.filterIndexed { i, _ -> mask and (1 shl i) != 0 }.joinToString(" ")
        }
    }

    fun detail(r: LogRecord): String {
        val d = r.data
        return when (r.type) {
            1 -> {
                val cause = u32(d, 0)
                val names = resetCauses.filterIndexed { i, _ -> cause and (1L shl i) != 0L }
                    .ifEmpty { listOf("power-on") }
                "reset: ${names.joinToString("+")}, firmware ${ver(d, 4)}" + if (r.x) ", new image on test" else ""
            }
            2 -> if (r.x) "first sync, ${u32(d, 0)} s after boot"
            else "clock corrected by ${"%+d".format(i32(d, 0))} s"
            3 -> {
                val sw = when (d[2].toInt()) { 1 -> "ON"; 2 -> "OFF"; else -> "unknown" }
                "${actions[d[0].toInt()] ?: d[0]}: ${results[d[1].toInt()] ?: d[1]}, switch $sw"
            }
            4 -> "hold cut off after 3 s at ${u16(d, 0)} µs"
            5 -> "${fwKinds[d[0].toInt()] ?: "kind ${d[0]}"} ${ver(d, 1)}"
            6 -> when (d[0].toInt()) {
                1 -> "calibration: ON ${u16(d, 1)}, OFF ${u16(d, 3)}, idle ${u16(d, 5)} µs"
                2 -> if (d[2].toInt() == 0 && d[3].toInt() == 0) "schedule #${d[1]} cleared"
                else "schedule #${d[1]}: ${actions[d[6].toInt()]} at %02d:%02d, ${days(d[3].toInt())}%s"
                    .format(d[4], d[5], if (d[2].toInt() == 0) " (disabled)" else "")
                3 -> {
                    val min = d.copyOfRange(1, 3).le().short.toInt()
                    "time zone UTC%+d:%02d%s".format(min / 60, kotlin.math.abs(min % 60),
                        if (d[3].toInt() != 0) " with DST" else "")
                }
                else -> "kind ${d[0]}"
            }
            7 -> when (d[0].toInt()) {
                1 -> "phone paired: " + (6 downTo 1).joinToString(":") { "%02X".format(d[it]) }
                2 -> "${u16(d, 1)} rejected connection(s)"
                3 -> "controller key added, slot ${d[1]}"
                4 -> "controller key removed, slot ${d[1]}"
                5 -> "factory reset"
                6 -> "passkey set"
                7 -> "passkey cleared"
                else -> "kind ${d[0]}"
            }
            8 -> "${u16(d, 0)} entries didn't run (clock not set), last: #${d[2]} ${actions[d[3].toInt()]}"
            9 -> "${u16(d, 0)} events lost"
            10 -> "crashed before this boot: reason ${d[0]}, pc 0x%08x, thread %s"
                .format(u32(d, 1), d.copyOfRange(5, 7).filter { it != 0.toByte() }
                    .toByteArray().decodeToString().ifEmpty { "?" } + "…")
            else -> d.joinToString("") { "%02x".format(it) }
        }
    }

    /**
     * UTC seconds for each record, or null when it can't be known. Records
     * logged before the first sync of their boot carry seconds since boot;
     * that sync carries its own uptime, which dates them (approximate: the
     * clock source is the phone).
     */
    fun utcTimes(records: List<LogRecord>): Map<Long, Pair<Long, Boolean>> {
        val bootUtc = HashMap<Int, Long>()
        for (r in records) {
            if (r.type == 2 && r.x && !r.uptime && r.boot !in bootUtc) {
                bootUtc[r.boot] = r.time - u32(r.data, 0)
            }
        }
        return records.mapNotNull { r ->
            when {
                !r.uptime -> r.seq to (r.time to false)
                r.boot in bootUtc -> r.seq to (bootUtc.getValue(r.boot) + r.time to true)
                else -> null
            }
        }.toMap()
    }
}
