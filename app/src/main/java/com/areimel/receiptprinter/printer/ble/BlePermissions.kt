package com.areimel.receiptprinter.printer.ble

import android.Manifest
import android.bluetooth.BluetoothAdapter
import android.bluetooth.BluetoothManager
import android.content.Context
import android.content.pm.PackageManager
import android.location.LocationManager
import android.os.Build
import androidx.core.content.ContextCompat
import androidx.core.location.LocationManagerCompat
import com.areimel.receiptprinter.printer.PrinterException

/** Bluetooth permissions and state. The UI asks for [required]; this code only checks. */
object BlePermissions {
    /** Runtime permissions for scanning and connecting on this Android version. */
    val required: Array<String> =
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            arrayOf(Manifest.permission.BLUETOOTH_SCAN, Manifest.permission.BLUETOOTH_CONNECT)
        } else {
            arrayOf(Manifest.permission.ACCESS_FINE_LOCATION)
        }

    fun granted(context: Context): Boolean = required.all {
        ContextCompat.checkSelfPermission(context, it) == PackageManager.PERMISSION_GRANTED
    }

    fun bluetoothEnabled(context: Context): Boolean = adapter(context)?.isEnabled == true

    internal fun adapter(context: Context): BluetoothAdapter? =
        context.getSystemService(BluetoothManager::class.java)?.adapter

    /**
     * The adapter, ready to use. Throws [PrinterException] with a plain message when Bluetooth LE
     * is missing, not permitted or off.
     */
    internal fun requireAdapter(context: Context): BluetoothAdapter {
        val adapter = adapter(context) ?: throw PrinterException(BleText.NO_BLUETOOTH)
        if (!context.packageManager.hasSystemFeature(PackageManager.FEATURE_BLUETOOTH_LE)) {
            throw PrinterException(BleText.NO_BLE)
        }
        if (!granted(context)) throw PrinterException(BleText.NO_PERMISSION)
        if (!adapter.isEnabled) throw PrinterException(BleText.BLUETOOTH_OFF)
        return adapter
    }

    /** Android 11 and older return no scan results while Location is off. */
    internal fun requireLocationForScan(context: Context) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) return
        val manager = context.getSystemService(LocationManager::class.java) ?: return
        if (!LocationManagerCompat.isLocationEnabled(manager)) {
            throw PrinterException(BleText.LOCATION_OFF)
        }
    }
}
