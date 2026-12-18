package com.lightswitchflipper.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.lightswitchflipper.protocol.Action
import com.lightswitchflipper.protocol.SwitchState
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter

private val TIME = DateTimeFormatter.ofPattern("EEE d MMM HH:mm:ss")

@Composable
fun ControlScreen(ui: UiState, enabled: Boolean, vm: AppViewModel) {
    val s = ui.device
    Column(
        Modifier.verticalScroll(rememberScrollState()).padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp),
    ) {
        Card(Modifier.fillMaxWidth()) {
            Column(Modifier.padding(20.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text("Switch", style = MaterialTheme.typography.labelLarge)
                Text(
                    when (s?.switch) {
                        SwitchState.ON -> "ON"
                        SwitchState.OFF -> "OFF"
                        else -> "Unknown"
                    },
                    style = MaterialTheme.typography.displayMedium, fontWeight = FontWeight.Bold,
                )
                Text(
                    "Last commanded position (there's no sensor)." +
                        if (s?.busy == true) " Moving…" else "",
                    style = MaterialTheme.typography.bodySmall,
                )
            }
        }

        Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            Button(onClick = { vm.action(Action.ON) }, enabled = enabled && s?.busy != true,
                modifier = Modifier.weight(1f).height(72.dp)) { Text("ON", style = MaterialTheme.typography.titleLarge) }
            Button(onClick = { vm.action(Action.OFF) }, enabled = enabled && s?.busy != true,
                modifier = Modifier.weight(1f).height(72.dp)) { Text("OFF", style = MaterialTheme.typography.titleLarge) }
        }
        Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            OutlinedButton(onClick = { vm.action(Action.IDLE) }, enabled = enabled,
                modifier = Modifier.weight(1f)) { Text("Idle") }
            OutlinedButton(onClick = { vm.action(Action.RELEASE) }, enabled = enabled,
                modifier = Modifier.weight(1f)) { Text("Release servo") }
        }

        if (s != null) {
            if (!s.calibrated) Warning("Not calibrated: set the ON and OFF positions on the Calibrate tab first.")
            if (!s.timeValid) Warning("The device clock isn't set, so the schedule is paused.")
            Card(Modifier.fillMaxWidth()) {
                Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Info("Device time", if (s.utc > 0)
                        TIME.format(Instant.ofEpochSecond(s.utc).atZone(ZoneId.systemDefault())) else "not set")
                    Info("Servo", if (s.pulseUs == 0) "released" else "${s.pulseUs} µs")
                    Info("Firmware", "${s.fwMajor}.${s.fwMinor}")
                    Info("Paired phones", "${s.bonds}")
                    Info("Controller keys", (0 until 4).filter { s.keyMask and (1 shl it) != 0 }
                        .joinToString { if (it == ui.saved?.slot) "$it (this phone)" else "$it" })
                }
            }
        }
    }
}

@Composable
fun Warning(text: String) {
    Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.errorContainer)) {
        Text(text, Modifier.padding(16.dp), color = MaterialTheme.colorScheme.onErrorContainer)
    }
}

@Composable
private fun Info(label: String, value: String) {
    Row(Modifier.fillMaxWidth()) {
        Text(label, Modifier.weight(1f), style = MaterialTheme.typography.bodyMedium)
        Text(value, style = MaterialTheme.typography.bodyMedium, fontWeight = FontWeight.Medium)
    }
}
