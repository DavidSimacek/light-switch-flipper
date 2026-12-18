package com.lightswitchflipper.ui

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.lightswitchflipper.protocol.EventText
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter

private val STAMP = DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm:ss")

@Composable
fun LogScreen(ui: UiState, vm: AppViewModel) {
    LaunchedEffect(ui.link) { if (ui.link == Link.Connected) vm.refreshLog() }
    val newestFirst = remember(ui.log) { ui.log.reversed() }
    val times = remember(ui.log) { EventText.utcTimes(ui.log) }
    val zone = ZoneId.systemDefault()

    Column(Modifier.fillMaxSize()) {
        Row(Modifier.fillMaxWidth().padding(start = 16.dp), verticalAlignment = Alignment.CenterVertically) {
            Text("${ui.log.size} events", Modifier.weight(1f), style = MaterialTheme.typography.labelLarge)
            IconButton(onClick = { vm.refreshLog() }, enabled = ui.link == Link.Connected && !ui.logLoading) {
                Icon(Icons.Default.Refresh, "Fetch new events")
            }
        }
        if (ui.logLoading) LinearProgressIndicator(Modifier.fillMaxWidth())
        if (ui.log.isEmpty()) {
            Box(Modifier.weight(1f)) { Centered("No events yet. They're fetched when the phone connects.") }
            return
        }
        LazyColumn(Modifier.weight(1f)) {
            items(newestFirst, key = { it.seq }) { r ->
                val t = times[r.seq]
                val whenText = when {
                    t == null -> "${r.time} s after boot"
                    t.second -> "≈ " + STAMP.format(Instant.ofEpochSecond(t.first).atZone(zone))
                    else -> STAMP.format(Instant.ofEpochSecond(t.first).atZone(zone))
                }
                Column(Modifier.padding(horizontal = 16.dp, vertical = 8.dp)) {
                    Row {
                        Text(EventText.type(r), Modifier.weight(1f), fontWeight = FontWeight.Medium)
                        Text(whenText, style = MaterialTheme.typography.bodySmall)
                    }
                    Text(EventText.detail(r), style = MaterialTheme.typography.bodyMedium)
                    Text("#${r.seq} · boot ${r.boot} · ${EventText.source(r.src)}",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                HorizontalDivider()
            }
        }
    }
}
