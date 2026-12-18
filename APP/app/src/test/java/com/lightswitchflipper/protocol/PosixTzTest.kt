package com.lightswitchflipper.protocol

import org.junit.Assert.assertEquals
import org.junit.Test
import java.time.Instant
import java.time.ZoneId

/* Expected values: the POSIX footer of the system tzdata, rewritten with
 * placeholder names and explicit times (same meaning). */
class PosixTzTest {
    private val now = Instant.parse("2026-12-17T12:00:00Z")
    private fun tz(id: String) = PosixTz.of(ZoneId.of(id), now)

    @Test fun prague() = assertEquals("STD-1DST-2,M3.5.0/2,M10.5.0/3", tz("Europe/Prague"))
    @Test fun newYork() = assertEquals("STD5DST4,M3.2.0/2,M11.1.0/2", tz("America/New_York"))
    @Test fun sydney() = assertEquals("STD-10DST-11,M10.1.0/2,M4.1.0/3", tz("Australia/Sydney"))
    @Test fun london() = assertEquals("STD0DST-1,M3.5.0/1,M10.5.0/2", tz("Europe/London"))
    @Test fun dublin() = assertEquals("STD0DST-1,M3.5.0/1,M10.5.0/2", tz("Europe/Dublin"))
    @Test fun kolkata() = assertEquals("STD-5:30", tz("Asia/Kolkata"))
    @Test fun chatham() =
        assertEquals("STD-12:45DST-13:45,M9.5.0/2:45,M4.1.0/3:45", tz("Pacific/Chatham"))
    @Test fun santiago() = assertEquals("STD4DST3,M9.1.6/24,M4.1.6/24", tz("America/Santiago"))
    @Test fun utc() = assertEquals("STD0", tz("UTC"))
}
