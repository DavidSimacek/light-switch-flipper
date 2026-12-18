package com.lightswitchflipper.protocol

import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

/* Vectors from SW/tools/ble_client.py (the reference client). */
class ProtocolTest {
    private val key = ByteArray(16) { it.toByte() }
    private val nonce = ByteArray(16) { (0x10 + it).toByte() }

    private fun hex(s: String) = s.chunked(2).map { it.toInt(16).toByte() }.toByteArray()
    private fun ByteArray.hex() = joinToString("") { "%02x".format(it) }

    @Test
    fun setTimeRequestMatchesReferenceClient() {
        val codec = FrameCodec(key, 0, nonce)
        val (counter, frame) = codec.request(Op.SET_TIME,
            setTimePayload(1797000000, "STD-1DST,M3.5.0/2,M10.5.0/3"))
        assertEquals(1, counter)
        assertEquals(
            "01000100000004400b1c6b00000000015354442d314453542c4d332e352e302f322c4d31302e352e302f33bb2321cdc56f17a0",
            frame.hex())
    }

    @Test
    fun responseMacIsChecked() {
        val codec = FrameCodec(key, 0, nonce)
        val ok = hex("010100000084005882b299b74796e0")
        val r = codec.parse(ok) as Incoming.Response
        assertEquals(1, r.counter)
        assertEquals(0x84, r.op)
        assertEquals(0, r.status)

        val bad = ok.copyOf().also { it[it.size - 1] = (it[it.size - 1] + 1).toByte() }
        assertThrows(ProtocolException::class.java) { codec.parse(bad) }
    }

    @Test
    fun linkSlotHasZeroMacAndCountsUp() {
        val codec = FrameCodec(null, 3, nonce)
        val (c1, f1) = codec.request(Op.LIST_KEYS)
        val (c2, _) = codec.request(Op.ADD_KEY, byteArrayOf(1))
        assertEquals(1, c1)
        assertEquals(2, c2)
        assertEquals("01ff01000000090000000000000000", f1.hex())
    }

    @Test
    fun motionRoundTrips() {
        val m = Motion(1900, 1100, 1500, 150, 120, 200, 600, 400, EndMode.STAY_RELEASE)
        assertEquals(m, Motion.parse(m.encode()))
        assertEquals(null, m.problem())
        assertTrue(m.copy(offUs = 1700).problem() != null)
    }

    @Test
    fun stateParses() {
        val p = le(18).apply {
            put(1); put(2); put(0); put(0b0011); putLong(1797000000); putShort(1500)
            put(0b0101); put(2); putShort(0x0001)
        }.array()
        val s = DeviceState.parse(p)
        assertEquals(SwitchState.OFF, s.switch)
        assertTrue(s.timeValid && s.calibrated && !s.passkeySet)
        assertEquals(1500, s.pulseUs)
        assertEquals(0b0101, s.keyMask)
        assertEquals(0, s.fwMajor)
        assertEquals(1, s.fwMinor)
    }

    @Test
    fun logPageAndBackDating() {
        val boot = LogRecord(0, 3, 7, 1, LogRecord.F_UPTIME, 0, byteArrayOf(0, 0, 0, 0, 0, 1, 1))
        val sync = LogRecord(1, 1797000000, 7, 2, LogRecord.F_X, 0x10,
            le(7).putInt(120).array())
        val page = le(5).putInt(2).put(2).array() + boot.encode() + sync.encode()
        val parsed = LogPage.parse(page)
        assertEquals(2, parsed.resume)
        assertEquals(listOf(boot, sync), parsed.records)

        val times = EventText.utcTimes(parsed.records)
        assertEquals(1797000000L - 120 + 3 to true, times[0])
        assertEquals(1797000000L to false, times[1])
        assertEquals("reset: power-on, firmware 0.1.1", EventText.detail(boot))
        assertEquals("first sync, 120 s after boot", EventText.detail(sync))
    }

    @Test
    fun schedEntryEncodes() {
        val e = SchedEntry(1, true, 0x7F, 22, 30, Action.OFF)
        assertArrayEquals(byteArrayOf(1, 1, 0x7F, 22, 30, 2), e.encode())
        assertEquals(e, SchedEntry.parse(e.encode()))
    }
}
