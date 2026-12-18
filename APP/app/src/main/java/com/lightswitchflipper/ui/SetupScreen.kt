package com.lightswitchflipper.ui

import android.content.Intent
import android.provider.Settings
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ListItem
import androidx.compose.material3.ListItemDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import com.lightswitchflipper.ble.bluetoothAdapter

@Composable
fun SetupScreen(ui: UiState, vm: AppViewModel) {
    val context = LocalContext.current
    DisposableEffect(Unit) {
        vm.startScan()
        onDispose { vm.stopScan() }
    }

    Column(Modifier.fillMaxSize().padding(24.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Spacer(Modifier.height(24.dp))
        Text("Set up your light switch", style = MaterialTheme.typography.headlineSmall)

        if (ui.setupStep != null) {
            CircularProgressIndicator()
            Text(ui.setupStep)
            return@Column
        }

        Text("Power the device and keep the phone close. Tap it below: the phone pairs with it " +
            "and gets its own controller key.")

        if (bluetoothAdapter(context)?.isEnabled != true) {
            Text("Bluetooth is off.", color = MaterialTheme.colorScheme.error)
            Button(onClick = { context.startActivity(Intent(Settings.ACTION_BLUETOOTH_SETTINGS)) }) {
                Text("Open Bluetooth settings")
            }
        }
        ui.setupError?.let { Text(it, color = MaterialTheme.colorScheme.error) }

        if (ui.scanning && ui.found.isEmpty()) {
            Text("Searching…", style = MaterialTheme.typography.bodySmall)
        }
        LazyColumn(Modifier.weight(1f)) {
            items(ui.found, key = { it.device.address }) { f ->
                ListItem(
                    onClick = { vm.setUp(f) },
                    colors = ListItemDefaults.colors(containerColor = Color.Transparent),
                    supportingContent = { Text("${f.device.address} · signal ${f.rssi} dBm") },
                ) { Text(f.name) }
            }
        }
        if (!ui.scanning) {
            OutlinedButton(onClick = { vm.startScan() }) { Text("Search again") }
        }
    }
}
