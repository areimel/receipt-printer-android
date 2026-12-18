package com.areimel.receiptprinter.printer.ble

/**
 * One connected GATT session with the printer, reduced to what the sender needs. No Android types,
 * so the pacing and flow-control logic in [PacketSender] runs in plain JVM tests.
 */
interface GattPort {
    /** The largest chunk [write] takes in one go. */
    val maxWriteSize: Int

    /**
     * Sets (or with null, clears) who hears printer notifications and a dropped connection. If the
     * connection is already gone, [Listener.onDisconnected] is called at once.
     */
    fun setListener(listener: Listener?)

    /**
     * Writes one chunk (at most [maxWriteSize] bytes) without response, and returns once the stack
     * has taken it. Throws [com.areimel.receiptprinter.printer.PrinterException] when the connection
     * is lost or the write does not go through in time. Never hangs.
     */
    suspend fun write(chunk: ByteArray)

    /** Disconnects and releases the session. Safe to call more than once. Never throws. */
    suspend fun close()

    interface Listener {
        /** A notification from the printer. May be called from any thread. */
        fun onNotification(value: ByteArray)

        /** The connection dropped. May be called from any thread. */
        fun onDisconnected()
    }
}

/** The X6h's GATT layout and name. */
internal object X6hGatt {
    const val NAME_PREFIX = "X6h"
    const val SERVICE = "0000ae30-0000-1000-8000-00805f9b34fb"
    const val WRITE = "0000ae01-0000-1000-8000-00805f9b34fb"
    const val NOTIFY = "0000ae02-0000-1000-8000-00805f9b34fb"
    const val CCCD = "00002902-0000-1000-8000-00805f9b34fb"
}

/** Messages shown to the user as is. */
internal object BleText {
    const val NO_BLUETOOTH = "This device doesn't support Bluetooth."
    const val NO_BLE = "This device doesn't support Bluetooth Low Energy, which the printer needs."
    const val NO_PERMISSION = "Receipt Printer needs permission to use Bluetooth to reach the printer."
    const val BLUETOOTH_OFF = "Bluetooth is off."
    const val LOCATION_OFF = "Turn on Location to find the printer. Android 11 and older need it for Bluetooth scans."
    const val SCAN_BUSY = "Couldn't search for printers. Wait a few seconds and try again."
    const val CONNECT_FAILED = "Couldn't connect to the printer. Make sure it's on and nearby."
    const val NOT_X6H = "That device doesn't look like an X6h printer."
    const val LOST = "Lost the printer. Make sure it's on and nearby, then try again."
    const val STOPPED = "The printer stopped responding."
    const val BUFFER_FULL = "The printer stopped responding. Check the paper and try again."
    const val BAD_ADDRESS = "That printer's address isn't valid. Choose the printer again."

    fun scanFailed(code: Int) = "Couldn't search for printers (error $code). Try again."
}
