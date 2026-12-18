package com.areimel.receiptprinter.printer.ble

import android.annotation.SuppressLint
import android.bluetooth.le.ScanCallback
import android.bluetooth.le.ScanResult
import android.bluetooth.le.ScanSettings
import android.content.Context
import com.areimel.receiptprinter.printer.PrinterDevice
import com.areimel.receiptprinter.printer.PrinterException
import com.areimel.receiptprinter.printer.PrinterScanner
import java.util.concurrent.ConcurrentHashMap
import kotlinx.coroutines.channels.awaitClose
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.callbackFlow

/** Finds X6h printers by their advertised name. */
class BleScanner(context: Context) : PrinterScanner {
    private val appContext = context.applicationContext

    // Permissions are checked by BlePermissions.requireAdapter before any Bluetooth call.
    @SuppressLint("MissingPermission")
    override fun scan(): Flow<PrinterDevice> = callbackFlow {
        val adapter = BlePermissions.requireAdapter(appContext)
        BlePermissions.requireLocationForScan(appContext)
        val scanner = adapter.bluetoothLeScanner ?: throw PrinterException(BleText.BLUETOOTH_OFF)
        val seen = ConcurrentHashMap.newKeySet<String>()

        val callback = object : ScanCallback() {
            override fun onScanResult(callbackType: Int, result: ScanResult) = found(result)

            override fun onBatchScanResults(results: MutableList<ScanResult>) = results.forEach(::found)

            override fun onScanFailed(errorCode: Int) {
                val message = if (errorCode == ScanCallback.SCAN_FAILED_APPLICATION_REGISTRATION_FAILED) {
                    BleText.SCAN_BUSY
                } else {
                    BleText.scanFailed(errorCode)
                }
                close(PrinterException(message))
            }

            private fun found(result: ScanResult) {
                val name = result.scanRecord?.deviceName
                    ?: runCatching { result.device.name }.getOrNull()
                    ?: return
                if (!name.startsWith(X6hGatt.NAME_PREFIX, ignoreCase = true)) return
                val address = result.device.address
                if (seen.add(address)) trySend(PrinterDevice(name = name, address = address))
            }
        }

        val settings = ScanSettings.Builder()
            .setScanMode(ScanSettings.SCAN_MODE_LOW_LATENCY)
            .build()
        try {
            // No ScanFilter: filters match whole names only, and the prefix check is done above.
            scanner.startScan(null, settings, callback)
        } catch (e: SecurityException) {
            throw PrinterException(BleText.NO_PERMISSION, e)
        } catch (e: IllegalStateException) {
            throw PrinterException(BleText.BLUETOOTH_OFF, e) // adapter turned off meanwhile
        }
        awaitClose {
            // stopScan throws if Bluetooth was turned off meanwhile; the scan is gone then anyway.
            try {
                scanner.stopScan(callback)
            } catch (ignored: Exception) {
            }
        }
    }
}
