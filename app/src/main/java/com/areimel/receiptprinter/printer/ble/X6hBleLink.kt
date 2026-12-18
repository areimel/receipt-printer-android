package com.areimel.receiptprinter.printer.ble

import android.bluetooth.BluetoothAdapter
import android.bluetooth.BluetoothDevice
import android.content.Context
import com.areimel.receiptprinter.engine.ProtocolConstants
import com.areimel.receiptprinter.printer.LinkStatus
import com.areimel.receiptprinter.printer.PrinterDevice
import com.areimel.receiptprinter.printer.PrinterException
import com.areimel.receiptprinter.printer.PrinterLink
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.withTimeoutOrNull

/**
 * The real X6h printer over Bluetooth LE: a port of the desktop `transport/ble.py` behaviour.
 * Scans for the printer first (connecting to an LE address the phone has not just seen is
 * unreliable), connects with up to 3 attempts, sends with [PacketSender] and always disconnects.
 */
class X6hBleLink(
    context: Context,
    private val device: PrinterDevice,
    private val constants: ProtocolConstants,
    private val timing: PacketTiming = PacketTiming(),
) : PrinterLink {
    private val appContext = context.applicationContext

    override suspend fun print(
        packets: List<ByteArray>,
        isCancelled: () -> Boolean,
        onStatus: (LinkStatus) -> Unit,
    ): Boolean {
        onStatus(LinkStatus.Connecting)
        val adapter = BlePermissions.requireAdapter(appContext)
        val target = findDevice(adapter)
        return runBlePrint(
            connect = { AndroidGattPort.open(appContext, target) },
            constants = constants,
            timing = timing,
            packets = packets,
            isCancelled = isCancelled,
            onStatus = onStatus,
        )
    }

    /**
     * Scans up to [FIND_TIMEOUT_MS] for the chosen address. If the scan does not see it (scans
     * can be throttled by Android), the connect is still tried: its retries give the final word.
     */
    private suspend fun findDevice(adapter: BluetoothAdapter): BluetoothDevice {
        val address = device.address.uppercase()
        if (!BluetoothAdapter.checkBluetoothAddress(address)) throw PrinterException(BleText.BAD_ADDRESS)
        try {
            withTimeoutOrNull(FIND_TIMEOUT_MS) {
                BleScanner(appContext).scan().first { it.address.equals(address, ignoreCase = true) }
            }
        } catch (e: PrinterException) {
            // A failed scan (throttled, Location off on old Android) is not fatal: try connecting.
        }
        return adapter.getRemoteDevice(address)
    }

    private companion object {
        const val FIND_TIMEOUT_MS = 8_000L
    }
}
