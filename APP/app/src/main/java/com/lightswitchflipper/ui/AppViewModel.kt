package com.lightswitchflipper.ui

import android.annotation.SuppressLint
import android.app.Application
import android.bluetooth.BluetoothDevice
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.lightswitchflipper.ble.Found
import com.lightswitchflipper.ble.LsfClient
import com.lightswitchflipper.ble.LsfGatt
import com.lightswitchflipper.ble.bluetoothAdapter
import com.lightswitchflipper.ble.scanFlippers
import com.lightswitchflipper.data.DeviceStore
import com.lightswitchflipper.data.LogStore
import com.lightswitchflipper.data.SavedDevice
import com.lightswitchflipper.protocol.Action
import com.lightswitchflipper.protocol.DeviceState
import com.lightswitchflipper.protocol.LogRecord
import com.lightswitchflipper.protocol.Lsf
import com.lightswitchflipper.protocol.Motion
import com.lightswitchflipper.protocol.PosixTz
import com.lightswitchflipper.protocol.SchedEntry
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.cancelChildren
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch

sealed interface Link {
    data object Idle : Link
    data object Connecting : Link
    data object Connected : Link
    data class Failed(val reason: String) : Link
}

data class UiState(
    val saved: SavedDevice? = null,
    val link: Link = Link.Idle,
    val device: DeviceState? = null,
    val motion: Motion? = null,
    val schedule: List<SchedEntry> = emptyList(),
    val log: List<LogRecord> = emptyList(),
    val logLoading: Boolean = false,
    val working: Boolean = false,
    val message: String? = null,
    // setup
    val scanning: Boolean = false,
    val found: List<Found> = emptyList(),
    val setupStep: String? = null,
    val setupError: String? = null,
)

/** Events fetched the first time, so a full log doesn't take minutes. */
private const val FIRST_LOG_FETCH = 300

@SuppressLint("MissingPermission")
class AppViewModel(private val app: Application) : AndroidViewModel(app) {
    private val store = DeviceStore(app)
    private val logStore = LogStore(app)
    private val _ui = MutableStateFlow(UiState(saved = store.load(), log = logStore.load()))
    val ui: StateFlow<UiState> = _ui

    private var linkJob: Job? = null
    private var scanJob: Job? = null
    private var client: LsfClient? = null

    // ---- connection ---------------------------------------------------------

    /** The app is visible: keep a connection up (and the clock synced). */
    fun onForeground() {
        if (_ui.value.saved == null || linkJob?.isActive == true) return
        linkJob = viewModelScope.launch { linkLoop() }
    }

    fun onBackground() {
        linkJob?.cancel()
        linkJob = null
        stopScan()
    }

    private suspend fun linkLoop() {
        var backoffMs = 2_000L
        while (viewModelScope.isActive) {
            val saved = _ui.value.saved ?: return
            val adapter = bluetoothAdapter(app)
            if (adapter == null || !adapter.isEnabled) {
                _ui.update { it.copy(link = Link.Failed("Bluetooth is off")) }
                delay(3_000)
                continue
            }
            // Say "random" explicitly: without a bond Android may assume a public
            // address and never find the device (it uses a static random one).
            val gatt = LsfGatt(app, adapter.getRemoteLeDevice(saved.address, BluetoothDevice.ADDRESS_TYPE_RANDOM))
            try {
                _ui.update { it.copy(link = Link.Connecting) }
                gatt.connect()
                coroutineScope {
                    val c = LsfClient(gatt, saved.key, saved.slot)
                    c.start(this)
                    // The device's schedule only runs on a synced clock: sync first.
                    c.setTime(System.currentTimeMillis() / 1000, PosixTz.of())
                    val state = c.getState()
                    val motion = c.getMotion()
                    val schedule = c.getSchedule()
                    client = c
                    _ui.update {
                        it.copy(link = Link.Connected, device = state, motion = motion, schedule = schedule)
                    }
                    backoffMs = 2_000L
                    launch { c.events.collect { s -> _ui.update { it.copy(device = s) } } }
                    launch {
                        // Older firmware has no log: that mustn't drop the connection.
                        try {
                            fetchLog(c)
                        } catch (e: CancellationException) {
                            throw e
                        } catch (e: Exception) {
                            _ui.update { it.copy(message = "Log: ${e.message}") }
                        }
                    }
                    gatt.isConnected.first { !it }
                    c.stop()
                    coroutineContext.cancelChildren()
                }
                _ui.update { it.copy(link = Link.Failed("Connection lost")) }
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                _ui.update { it.copy(link = Link.Failed(explain(e))) }
            } finally {
                client = null
                gatt.close()
            }
            delay(backoffMs)
            backoffMs = (backoffMs * 2).coerceAtMost(30_000)
        }
    }

    private fun explain(e: Exception): String = when {
        e.message?.contains("disconnected") == true ->
            "The device dropped the connection. If it was factory reset, forget it and set it up again."
        e is kotlinx.coroutines.TimeoutCancellationException -> "No answer from the device (out of range?)"
        else -> e.message ?: e.javaClass.simpleName
    }

    /** Runs a command on the live connection and reports errors. */
    private fun command(block: suspend LsfClient.() -> Unit) {
        val c = client ?: run {
            _ui.update { it.copy(message = "Not connected") }
            return
        }
        viewModelScope.launch {
            _ui.update { it.copy(working = true) }
            try {
                c.block()
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                _ui.update { it.copy(message = e.message ?: e.javaClass.simpleName) }
            } finally {
                _ui.update { it.copy(working = false) }
            }
        }
    }

    fun consumeMessage() = _ui.update { it.copy(message = null) }

    // ---- control & calibration --------------------------------------------

    fun action(a: Action) = command { action(a) }

    fun jog(us: Int) = command { jog(us.coerceIn(Motion.CLAMP_MIN_US, Motion.CLAMP_MAX_US)) }

    fun saveMotion(m: Motion) = command {
        setMotion(m)
        _ui.update { it.copy(motion = m, message = "Calibration saved") }
    }

    fun refreshState() = command {
        val s = getState()
        _ui.update { it.copy(device = s) }
    }

    // ---- schedule -----------------------------------------------------------

    fun saveSched(e: SchedEntry) = command {
        setSched(e)
        _ui.update { s -> s.copy(schedule = s.schedule.map { if (it.index == e.index) e else it }) }
    }

    fun deleteSched(index: Int) = saveSched(SchedEntry.cleared(index))

    // ---- log ----------------------------------------------------------------

    fun refreshLog() {
        val c = client ?: return
        viewModelScope.launch {
            try {
                fetchLog(c)
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                _ui.update { it.copy(message = "Log: ${e.message}") }
            }
        }
    }

    private suspend fun fetchLog(c: LsfClient) {
        if (_ui.value.logLoading) return
        _ui.update { it.copy(logLoading = true) }
        try {
            var cursor = store.logCursor
            if (cursor == 0L) {
                // A cursor past the end answers with the device's next event number.
                val next = c.getLog(0xFFFFFFFFL).resume
                cursor = (next - FIRST_LOG_FETCH).coerceAtLeast(0)
            }
            val fresh = mutableListOf<LogRecord>()
            while (true) {
                val page = c.getLog(cursor)
                if (page.resume < cursor) {
                    // The device log was erased: start over.
                    logStore.clear()
                    fresh.clear()
                    cursor = 0
                    continue
                }
                fresh += page.records
                cursor = page.resume
                if (page.records.isEmpty()) break
                if (fresh.size >= 30) { // save as we go, a long fetch can be interrupted
                    logStore.append(fresh)
                    store.logCursor = cursor
                    fresh.clear()
                    _ui.update { it.copy(log = logStore.load()) }
                }
            }
            logStore.append(fresh)
            store.logCursor = cursor
            _ui.update { it.copy(log = logStore.load()) }
        } finally {
            _ui.update { it.copy(logLoading = false) }
        }
    }

    // ---- setup --------------------------------------------------------------

    fun startScan() {
        if (scanJob?.isActive == true) return
        _ui.update { it.copy(scanning = true, found = emptyList(), setupError = null) }
        scanJob = viewModelScope.launch {
            try {
                scanFlippers(app).collect { f ->
                    _ui.update { s ->
                        s.copy(found = (s.found.filter { it.device.address != f.device.address } + f)
                            .sortedByDescending { it.rssi })
                    }
                }
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                _ui.update { it.copy(setupError = e.message) }
            } finally {
                _ui.update { it.copy(scanning = false) }
            }
        }
    }

    fun stopScan() {
        scanJob?.cancel()
        scanJob = null
    }

    /** Pairs with the device and asks it for a controller key of our own. */
    fun setUp(found: Found) {
        stopScan()
        viewModelScope.launch {
            val dev = found.device
            val gatt = LsfGatt(app, dev)
            _ui.update { it.copy(setupStep = "Connecting to ${found.name}…", setupError = null) }
            try {
                gatt.connect()
                val wasBonded = dev.bondState == BluetoothDevice.BOND_BONDED
                _ui.update { it.copy(setupStep = "Pairing: accept the Android prompt…") }
                gatt.bond()
                // The bonded link must be encrypted before the device accepts key
                // commands: on reconnect the device starts that itself.
                delay(if (wasBonded) 2_000 else 500)
                _ui.update { it.copy(setupStep = "Getting a controller key…") }
                coroutineScope {
                    val c = LsfClient(gatt, null, Lsf.SLOT_LINK)
                    c.start(this)
                    val slot = c.listKeys().freeSlot()
                        ?: error("All ${Lsf.KEY_SLOTS} controller key slots are in use")
                    val key = c.addKey(slot)
                    c.stop()
                    store.save(SavedDevice(dev.address, found.name, slot, key))
                    store.logCursor = 0
                    logStore.clear()
                }
                _ui.update {
                    it.copy(saved = store.load(), setupStep = null, log = emptyList(), link = Link.Idle)
                }
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                val hint = if (e.message?.contains("disconnected") == true)
                    " If this phone was paired before the device was reset, remove ${found.name} " +
                        "in Android's Bluetooth settings and try again."
                else ""
                _ui.update { it.copy(setupStep = null, setupError = (e.message ?: "Setup failed") + hint) }
            } finally {
                gatt.close()
            }
            onForeground()
        }
    }

    /** Forgets the device on this phone (the key stays on the device). */
    fun forget() {
        onBackground()
        store.clear()
        logStore.clear()
        _ui.value = UiState()
    }
}
