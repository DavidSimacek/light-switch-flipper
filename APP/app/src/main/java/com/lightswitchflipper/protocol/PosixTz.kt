package com.lightswitchflipper.protocol

import java.time.Instant
import java.time.Year
import java.time.ZoneId
import java.time.zone.ZoneOffsetTransitionRule
import java.time.zone.ZoneOffsetTransitionRule.TimeDefinition

/*
 * The phone's time zone as the POSIX TZ string the firmware parses
 * (SW/src/tz.h): "STD-1DST-2,M3.5.0/2,M10.5.0/3". Names are placeholders,
 * the firmware only uses the offsets and rules. Rules come from the zone's
 * current yearly transitions; zones without DST give a fixed offset.
 */
object PosixTz {
    fun of(zone: ZoneId = ZoneId.systemDefault(), now: Instant = Instant.now()): String {
        val rules = zone.rules
        val tr = rules.transitionRules
        val fixed = "STD" + offset(rules.getStandardOffset(now).totalSeconds)
        if (tr.size != 2) return fixed

        val start = tr.firstOrNull { it.offsetAfter.totalSeconds > it.offsetBefore.totalSeconds }
        val end = tr.firstOrNull { it.offsetAfter.totalSeconds < it.offsetBefore.totalSeconds }
        if (start == null || end == null) return fixed

        val std = start.offsetBefore.totalSeconds
        val dst = start.offsetAfter.totalSeconds
        val a = rule(start) ?: return fixed
        val b = rule(end) ?: return fixed
        return "STD${offset(std)}DST${offset(dst)},$a,$b"
    }

    /** POSIX offsets are west-positive: UTC+1 is "-1". */
    private fun offset(eastSeconds: Int): String = hms(-eastSeconds)

    private fun hms(seconds: Int): String {
        val sign = if (seconds < 0) "-" else ""
        val s = kotlin.math.abs(seconds)
        val h = s / 3600
        val m = s % 3600 / 60
        val sec = s % 60
        return sign + h + (if (m != 0 || sec != 0) ":%02d".format(m) else "") +
            (if (sec != 0) ":%02d".format(sec) else "")
    }

    /** Mm.w.d/time: the w-th (5 = last) weekday d of month m, local time before the change. */
    private fun rule(r: ZoneOffsetTransitionRule): String? {
        val dow = r.dayOfWeek ?: return null // fixed dates: not used by real zones today
        var time = r.localTime.toSecondOfDay() + if (r.isMidnightEndOfDay) 86400 else 0
        time += when (r.timeDefinition) {
            TimeDefinition.UTC -> r.offsetBefore.totalSeconds
            TimeDefinition.STANDARD -> r.offsetBefore.totalSeconds - r.standardOffset.totalSeconds
            else -> 0
        }
        var posixDow = dow.value % 7 // java: Mon = 1 .. Sun = 7; POSIX: Sun = 0
        val indicator = r.dayOfMonthIndicator
        val monthLen = r.month.length(Year.isLeap(Year.now().value.toLong()))
        val week: Int
        if (indicator < 0 || indicator == monthLen - 6) {
            week = 5 // last weekday d of the month
        } else {
            // "First d on or after day n": POSIX weeks start on days 1, 8, 15, 22.
            // Shift the rule back k days (earlier weekday, 24 h later) to land on one.
            val k = (indicator - 1) % 7
            week = (indicator - k - 1) / 7 + 1
            posixDow = (posixDow - k + 7) % 7
            time += k * 86400
        }
        if (kotlin.math.abs(time) > 167 * 3600) return null
        return "M${r.month.value}.$week.$posixDow/${hms(time)}"
    }
}
