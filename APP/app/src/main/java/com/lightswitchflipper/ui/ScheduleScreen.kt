package com.lightswitchflipper.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FloatingActionButton
import androidx.compose.material3.Icon
import androidx.compose.material3.ListItem
import androidx.compose.material3.ListItemDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TimeInput
import androidx.compose.material3.rememberTimePickerState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import com.lightswitchflipper.protocol.Action
import com.lightswitchflipper.protocol.EventText
import com.lightswitchflipper.protocol.SchedEntry

private val DAY_LABELS = listOf("Mo", "Tu", "We", "Th", "Fr", "Sa", "Su")

@Composable
fun ScheduleScreen(ui: UiState, enabled: Boolean, vm: AppViewModel) {
    var editing by remember { mutableStateOf<SchedEntry?>(null) }
    val used = ui.schedule.filter { it.used }.sortedBy { it.hour * 60 + it.minute }

    Box(Modifier.fillMaxSize()) {
        if (used.isEmpty()) {
            Centered(if (ui.schedule.isEmpty()) "Connect to load the schedule."
            else "No schedule yet. Add an entry to switch the light at set times, every week.")
        }
        LazyColumn(Modifier.fillMaxSize()) {
            items(used, key = { it.index }) { e ->
                ListItem(
                    onClick = { editing = e },
                    colors = ListItemDefaults.colors(containerColor = Color.Transparent),
                    enabled = enabled,
                    supportingContent = { Text(EventText.days(e.days)) },
                    trailingContent = {
                        Switch(checked = e.enabled, enabled = enabled,
                            onCheckedChange = { vm.saveSched(e.copy(enabled = it)) })
                    },
                ) {
                    Text("%02d:%02d  %s".format(e.hour, e.minute, if (e.action == Action.ON) "ON" else "OFF"),
                        style = MaterialTheme.typography.titleLarge)
                }
            }
        }
        val free = ui.schedule.firstOrNull { !it.used }
        if (free != null) {
            FloatingActionButton(
                onClick = { if (enabled) editing = SchedEntry(free.index, true, 0x7F, 22, 0, Action.OFF) },
                modifier = Modifier.align(Alignment.BottomEnd).padding(16.dp),
            ) { Icon(Icons.Default.Add, "Add") }
        }
    }

    editing?.let { e ->
        SchedDialog(e, isNew = ui.schedule.getOrNull(e.index)?.used != true,
            onSave = { vm.saveSched(it); editing = null },
            onDelete = { vm.deleteSched(e.index); editing = null },
            onDismiss = { editing = null })
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun SchedDialog(
    e: SchedEntry, isNew: Boolean,
    onSave: (SchedEntry) -> Unit, onDelete: () -> Unit, onDismiss: () -> Unit,
) {
    val time = rememberTimePickerState(e.hour, e.minute, is24Hour = true)
    var action by remember { mutableStateOf(e.action) }
    var days by remember { mutableIntStateOf(e.days) }

    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(if (isNew) "New entry" else "Entry #${e.index}") },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                SingleChoiceSegmentedButtonRow {
                    listOf(Action.ON, Action.OFF).forEachIndexed { i, a ->
                        SegmentedButton(
                            selected = action == a, onClick = { action = a },
                            shape = SegmentedButtonDefaults.itemShape(i, 2),
                        ) { Text("Switch ${a.name}") }
                    }
                }
                TimeInput(time)
                FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    DAY_LABELS.forEachIndexed { i, d ->
                        FilterChip(selected = days and (1 shl i) != 0,
                            onClick = { days = days xor (1 shl i) }, label = { Text(d) })
                    }
                }
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    TextButton(onClick = { days = 0x7F }) { Text("Every day") }
                    TextButton(onClick = { days = 0x1F }) { Text("Weekdays") }
                    TextButton(onClick = { days = 0x60 }) { Text("Weekend") }
                }
                Text("Times are local; the device follows summer and winter time by itself.",
                    style = MaterialTheme.typography.bodySmall)
            }
        },
        confirmButton = {
            TextButton(enabled = days != 0, onClick = {
                onSave(e.copy(enabled = true, days = days, hour = time.hour, minute = time.minute, action = action))
            }) { Text("Save") }
        },
        dismissButton = {
            Row {
                if (!isNew) TextButton(onClick = onDelete) { Text("Delete") }
                TextButton(onClick = onDismiss) { Text("Cancel") }
            }
        },
    )
}

