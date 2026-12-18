package com.lightswitchflipper.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Slider
import androidx.compose.material3.rememberSliderState
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import com.lightswitchflipper.protocol.Action
import com.lightswitchflipper.protocol.EndMode
import com.lightswitchflipper.protocol.Motion

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun CalibrationScreen(ui: UiState, enabled: Boolean, vm: AppViewModel) {
    val saved = ui.motion ?: run {
        Centered("Connect to load the calibration.")
        return
    }
    var draft by remember(saved) { mutableStateOf(saved) }
    var target by remember { mutableFloatStateOf((ui.device?.pulseUs?.takeIf { it > 0 } ?: saved.idleUs).toFloat()) }
    val slider = rememberSliderState(target, 0, Motion.CLAMP_MIN_US.toFloat()..Motion.CLAMP_MAX_US.toFloat())
    val pulse = ui.device?.pulseUs ?: 0
    val problem = draft.problem()

    fun go(us: Int) {
        target = us.coerceIn(Motion.CLAMP_MIN_US, Motion.CLAMP_MAX_US).toFloat()
        vm.jog(target.toInt())
    }

    Column(
        Modifier.verticalScroll(rememberScrollState()).padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Card(Modifier.fillMaxWidth()) {
            Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("1. Find the positions", style = MaterialTheme.typography.titleMedium)
                Text("Move the servo, then store the position as ON, OFF or idle. The servo goes " +
                    "limp after 3 s at a position (stall protection), so move again if it sags.",
                    style = MaterialTheme.typography.bodySmall)
                Text("Target ${target.toInt()} µs · servo " + if (pulse == 0) "released" else "at $pulse µs",
                    fontWeight = FontWeight.Medium)
                LaunchedEffect(target) { slider.value = target }
                Slider(
                    state = slider, onValueChange = { target = it },
                    onValueChangeFinished = { go(target.toInt()) }, enabled = enabled,
                )
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    listOf(-50, -10, 10, 50).forEach { step ->
                        OutlinedButton(onClick = { go(target.toInt() + step) }, enabled = enabled,
                            modifier = Modifier.weight(1f)) { Text("%+d".format(step)) }
                    }
                }
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    FilledTonalButton(onClick = { draft = draft.copy(onUs = target.toInt()) },
                        modifier = Modifier.weight(1f)) { Text("Set ON") }
                    FilledTonalButton(onClick = { draft = draft.copy(offUs = target.toInt()) },
                        modifier = Modifier.weight(1f)) { Text("Set OFF") }
                    FilledTonalButton(onClick = { draft = draft.copy(idleUs = target.toInt()) },
                        modifier = Modifier.weight(1f)) { Text("Set idle") }
                }
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    OutlinedButton(onClick = { go(draft.onUs) }, enabled = enabled, modifier = Modifier.weight(1f)) { Text("Go ON") }
                    OutlinedButton(onClick = { go(draft.offUs) }, enabled = enabled, modifier = Modifier.weight(1f)) { Text("Go OFF") }
                    OutlinedButton(onClick = { go(draft.idleUs) }, enabled = enabled, modifier = Modifier.weight(1f)) { Text("Go idle") }
                }
                OutlinedButton(onClick = { vm.action(Action.RELEASE) }, enabled = enabled) { Text("Release servo") }
            }
        }

        Card(Modifier.fillMaxWidth()) {
            Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("2. Motion settings", style = MaterialTheme.typography.titleMedium)
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    NumberField("ON µs", draft.onUs, Modifier.weight(1f)) { draft = draft.copy(onUs = it) }
                    NumberField("OFF µs", draft.offUs, Modifier.weight(1f)) { draft = draft.copy(offUs = it) }
                    NumberField("Idle µs", draft.idleUs, Modifier.weight(1f)) { draft = draft.copy(idleUs = it) }
                }
                Text("Pre-swing: before ON, swing this far from idle towards the OFF side first " +
                    "(0 = off), and the other way before OFF.", style = MaterialTheme.typography.bodySmall)
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    NumberField("Kick ON µs", draft.kickOnUs, Modifier.weight(1f)) { draft = draft.copy(kickOnUs = it) }
                    NumberField("Kick OFF µs", draft.kickOffUs, Modifier.weight(1f)) { draft = draft.copy(kickOffUs = it) }
                }
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    NumberField("Kick ms", draft.kickMs, Modifier.weight(1f)) { draft = draft.copy(kickMs = it) }
                    NumberField("Travel ms", draft.travelMs, Modifier.weight(1f)) { draft = draft.copy(travelMs = it) }
                    NumberField("Return ms", draft.returnMs, Modifier.weight(1f)) { draft = draft.copy(returnMs = it) }
                }
                HorizontalDivider()
                Text("After the flip", style = MaterialTheme.typography.labelLarge)
                EndMode.entries.forEach { m ->
                    Row(
                        Modifier.fillMaxWidth().selectable(selected = draft.endMode == m,
                            onClick = { draft = draft.copy(endMode = m) }),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        RadioButton(selected = draft.endMode == m, onClick = { draft = draft.copy(endMode = m) })
                        Text(m.label)
                    }
                }
                if (draft.endMode == EndMode.STAY_HOLD) {
                    Warning("Holding at an end point pushes against the toggle, and blocks using it " +
                        "by hand while it holds.")
                }
            }
        }

        problem?.let { Warning(it) }
        Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            Button(onClick = { vm.saveMotion(draft) }, enabled = enabled && problem == null && draft != saved,
                modifier = Modifier.weight(1f)) { Text("Save") }
            OutlinedButton(onClick = { draft = saved }, enabled = draft != saved,
                modifier = Modifier.weight(1f)) { Text("Undo changes") }
        }
        Text("3. Test with the saved settings", style = MaterialTheme.typography.titleMedium)
        Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            Button(onClick = { vm.action(Action.ON) }, enabled = enabled && draft == saved,
                modifier = Modifier.weight(1f)) { Text("Flip ON") }
            Button(onClick = { vm.action(Action.OFF) }, enabled = enabled && draft == saved,
                modifier = Modifier.weight(1f)) { Text("Flip OFF") }
        }
    }
}

@Composable
private fun NumberField(label: String, value: Int, modifier: Modifier, onChange: (Int) -> Unit) {
    var text by remember(value) { mutableStateOf(value.toString()) }
    OutlinedTextField(
        value = text,
        onValueChange = { t ->
            text = t.filter { it.isDigit() }.take(5)
            text.toIntOrNull()?.let(onChange)
        },
        label = { Text(label, style = MaterialTheme.typography.bodySmall) },
        singleLine = true,
        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
        modifier = modifier,
    )
}
