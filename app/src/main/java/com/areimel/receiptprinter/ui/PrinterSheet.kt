package com.areimel.receiptprinter.ui

import android.bluetooth.BluetoothAdapter
import android.content.Intent
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Check
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.areimel.receiptprinter.printer.PrintState
import com.areimel.receiptprinter.printer.PrinterDevice
import com.areimel.receiptprinter.printer.PrinterException
import com.areimel.receiptprinter.printer.ble.BlePermissions
import com.areimel.receiptprinter.settings.AppSettings
import kotlinx.coroutines.launch
import kotlinx.coroutines.withTimeoutOrNull

private const val SCAN_MS = 10_000L

/** Choose a printer: find nearby ones, or use the Demo printer. Picking one saves it and closes the sheet. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun PrinterSheet(onDismiss: () -> Unit) {
    val container = LocalAppContainer.current
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val settings by container.settings.settings.collectAsStateWithLifecycle(initialValue = AppSettings())
    val job by container.printController.state.collectAsStateWithLifecycle()

    var scanRequest by remember { mutableIntStateOf(0) }
    var scanning by remember { mutableStateOf(false) }
    var message by remember { mutableStateOf<String?>(null) }
    var bluetoothOff by remember { mutableStateOf(false) }
    val found = remember { mutableStateListOf<PrinterDevice>() }

    fun beginScan() {
        if (!BlePermissions.bluetoothEnabled(context)) {
            bluetoothOff = true
            message = "Bluetooth is off. Turn it on to find printers."
            return
        }
        bluetoothOff = false
        message = null
        scanRequest++
    }

    val enableBluetooth = rememberLauncherForActivityResult(ActivityResultContracts.StartActivityForResult()) {
        if (BlePermissions.bluetoothEnabled(context)) beginScan()
    }
    val askPermissions = rememberLauncherForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) {
        if (BlePermissions.granted(context)) {
            beginScan()
        } else {
            message = "To find printers, allow \"Nearby devices\" for this app in your phone's settings. " +
                "You can still use the Demo printer."
        }
    }

    LaunchedEffect(scanRequest) {
        if (scanRequest == 0) return@LaunchedEffect
        scanning = true
        found.clear()
        try {
            withTimeoutOrNull(SCAN_MS) {
                container.scanner.scan().collect { device ->
                    if (!device.isDemo && found.none { it.address == device.address }) found.add(device)
                }
            }
        } catch (e: PrinterException) {
            message = e.message ?: "Could not look for printers."
        } finally {
            scanning = false
        }
    }

    fun pick(device: PrinterDevice) {
        scope.launch {
            container.settings.update { it.copy(printer = device) }
            onDismiss()
        }
    }

    val chosen = settings.printer
    val noneFound = scanRequest > 0 && !scanning && found.isEmpty() && message == null

    ModalBottomSheet(onDismissRequest = onDismiss, sheetState = rememberModalBottomSheetState()) {
        Column(
            Modifier.fillMaxWidth().verticalScroll(rememberScrollState()).padding(horizontal = 24.dp).padding(bottom = 24.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Text("Printer", style = MaterialTheme.typography.titleLarge)
            Text(
                text = if (chosen == null) "No printer chosen yet." else "Printing on ${chosen.name}.",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            describePrintState(job)?.let {
                Text(
                    "Print job: $it",
                    style = MaterialTheme.typography.bodyMedium,
                    color = if (job is PrintState.Failed)
                        MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.onSurface,
                )
            }

            OutlinedButton(
                onClick = {
                    if (BlePermissions.granted(context)) beginScan() else askPermissions.launch(BlePermissions.required)
                },
                enabled = !scanning,
                modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp),
            ) {
                if (scanning) {
                    CircularProgressIndicator(Modifier.size(18.dp), strokeWidth = 2.dp)
                    Text("  Looking for printers…")
                } else {
                    Text("Find printers")
                }
            }

            message?.let {
                Text(it, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.error)
            }
            if (bluetoothOff) {
                TextButton(
                    onClick = { enableBluetooth.launch(Intent(BluetoothAdapter.ACTION_REQUEST_ENABLE)) },
                    modifier = Modifier.heightIn(min = 48.dp),
                ) { Text("Turn on Bluetooth") }
            }
            if (noneFound) {
                Text(
                    "No printers found. Check that the printer is on and close to the phone, then try again.",
                    style = MaterialTheme.typography.bodyMedium,
                )
            }

            HorizontalDivider()
            found.forEach { device ->
                DeviceRow(device.name, device.address, chosen?.address == device.address) { pick(device) }
            }
            DeviceRow(
                name = PrinterDevice.DEMO.name,
                detail = "Simulated, for trying the app without a printer",
                selected = chosen?.isDemo == true,
            ) { pick(PrinterDevice.DEMO) }
        }
    }
}

@Composable
private fun DeviceRow(name: String, detail: String, selected: Boolean, onClick: () -> Unit) {
    Row(
        Modifier
            .fillMaxWidth()
            .heightIn(min = 56.dp)
            .clickable(onClick = onClick),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Column(Modifier.weight(1f)) {
            Text(name, style = MaterialTheme.typography.titleMedium)
            Text(detail, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        if (selected) {
            Icon(Icons.Filled.Check, contentDescription = "Chosen", tint = MaterialTheme.colorScheme.primary)
        }
    }
}
