package com.lightswitchflipper.ui

import android.Manifest
import android.content.pm.PackageManager
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.List
import androidx.compose.material.icons.filled.Build
import androidx.compose.material.icons.filled.DateRange
import androidx.compose.material.icons.filled.Home
import androidx.compose.material.icons.filled.MoreVert
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import androidx.lifecycle.compose.collectAsStateWithLifecycle

private val BT_PERMISSIONS = arrayOf(Manifest.permission.BLUETOOTH_SCAN, Manifest.permission.BLUETOOTH_CONNECT)

private enum class Tab(val label: String, val icon: ImageVector) {
    CONTROL("Control", Icons.Default.Home),
    SCHEDULE("Schedule", Icons.Default.DateRange),
    CALIBRATE("Calibrate", Icons.Default.Build),
    LOG("Log", Icons.AutoMirrored.Filled.List),
}

@Composable
fun App(vm: AppViewModel) {
    val dark = isSystemInDarkTheme()
    val colors = if (dark) darkColorScheme(primary = Color(0xFFFFC94D))
    else lightColorScheme(primary = Color(0xFF8A5A00))
    MaterialTheme(colorScheme = colors) {
        val context = LocalContext.current
        var granted by remember {
            mutableStateOf(BT_PERMISSIONS.all {
                ContextCompat.checkSelfPermission(context, it) == PackageManager.PERMISSION_GRANTED
            })
        }
        val ask = rememberLauncherForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) {
            granted = it.values.all { ok -> ok }
            if (granted) vm.onForeground()
        }
        LaunchedEffect(Unit) { if (!granted) ask.launch(BT_PERMISSIONS) }

        if (!granted) {
            Centered("The app needs the Nearby devices permission to find and control the switch.") {
                Button(onClick = { ask.launch(BT_PERMISSIONS) }) { Text("Allow") }
            }
            return@MaterialTheme
        }
        val ui by vm.ui.collectAsStateWithLifecycle()
        if (ui.saved == null) SetupScreen(ui, vm) else Main(ui, vm)
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun Main(ui: UiState, vm: AppViewModel) {
    var tab by rememberSaveable { mutableStateOf(Tab.CONTROL) }
    var menu by remember { mutableStateOf(false) }
    var confirmForget by remember { mutableStateOf(false) }
    val snackbar = remember { SnackbarHostState() }

    LaunchedEffect(ui.message) {
        ui.message?.let {
            snackbar.showSnackbar(it)
            vm.consumeMessage()
        }
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = {
                    Column {
                        Text(ui.saved?.name ?: "")
                        Text(linkText(ui.link), style = MaterialTheme.typography.bodySmall)
                    }
                },
                actions = {
                    IconButton(onClick = { menu = true }) { Icon(Icons.Default.MoreVert, "Menu") }
                    DropdownMenu(expanded = menu, onDismissRequest = { menu = false }) {
                        DropdownMenuItem(text = { Text("Forget this device") }, onClick = {
                            menu = false
                            confirmForget = true
                        })
                    }
                },
            )
        },
        bottomBar = {
            NavigationBar {
                Tab.entries.forEach {
                    NavigationBarItem(
                        selected = tab == it, onClick = { tab = it },
                        icon = { Icon(it.icon, null) }, label = { Text(it.label) },
                    )
                }
            }
        },
        snackbarHost = { SnackbarHost(snackbar) },
    ) { pad ->
        Column(Modifier.padding(pad).fillMaxSize()) {
            if (ui.link == Link.Connecting || ui.working) {
                LinearProgressIndicator(Modifier.fillMaxWidth())
            }
            val enabled = ui.link == Link.Connected && !ui.working
            when (tab) {
                Tab.CONTROL -> ControlScreen(ui, enabled, vm)
                Tab.SCHEDULE -> ScheduleScreen(ui, enabled, vm)
                Tab.CALIBRATE -> CalibrationScreen(ui, enabled, vm)
                Tab.LOG -> LogScreen(ui, vm)
            }
        }
    }

    if (confirmForget) {
        AlertDialog(
            onDismissRequest = { confirmForget = false },
            title = { Text("Forget ${ui.saved?.name}?") },
            text = {
                Text("This phone forgets the device and its key. The device keeps running its " +
                    "schedule. To use it again, set it up again (needs a free key slot).")
            },
            confirmButton = {
                TextButton(onClick = { confirmForget = false; vm.forget() }) { Text("Forget") }
            },
            dismissButton = { TextButton(onClick = { confirmForget = false }) { Text("Cancel") } },
        )
    }
}

private fun linkText(l: Link) = when (l) {
    Link.Idle -> "Not connected"
    Link.Connecting -> "Connecting…"
    Link.Connected -> "Connected"
    is Link.Failed -> l.reason
}

@Composable
fun Centered(text: String, content: @Composable () -> Unit = {}) {
    Box(Modifier.fillMaxSize().padding(32.dp), contentAlignment = Alignment.Center) {
        Column(horizontalAlignment = Alignment.CenterHorizontally) {
            Text(text, textAlign = TextAlign.Center, modifier = Modifier.padding(bottom = 16.dp))
            content()
        }
    }
}
