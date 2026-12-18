package com.areimel.receiptprinter.printer

import kotlinx.coroutines.flow.Flow

/** A failure with a plain message that can be shown to the user as is. */
class PrinterException(message: String, cause: Throwable? = null) : Exception(message, cause)

data class PrinterDevice(val name: String, val address: String) {
    val isDemo: Boolean get() = address == DEMO.address

    companion object {
        /** The built-in simulated printer: the whole print flow, no hardware. */
        val DEMO = PrinterDevice(name = "Demo printer", address = "demo")
    }
}

sealed interface LinkStatus {
    data object Connecting : LinkStatus

    /** [progress] is the fraction of raster rows sent, 0 to 1. */
    data class Sending(val progress: Float) : LinkStatus
}

/** One way of getting packets to one printer. */
interface PrinterLink {
    /**
     * Connects, sends [packets] in order at a pace the printer can take, and always disconnects.
     *
     * [isCancelled] is checked only between packets, so a packet is never cut short. When it turns
     * true the paper is fed out, the link is closed and false is returned. Returns true when every
     * packet was sent. Throws [PrinterException] when the printer cannot be reached or stops
     * answering.
     */
    suspend fun print(
        packets: List<ByteArray>,
        isCancelled: () -> Boolean,
        onStatus: (LinkStatus) -> Unit,
    ): Boolean
}

/** Finds printers nearby. */
interface PrinterScanner {
    /**
     * Emits each printer once as it is found, until the collector stops. The flow fails with
     * [PrinterException] when Bluetooth is off, unsupported or not permitted.
     */
    fun scan(): Flow<PrinterDevice>
}

/** Where the one print job is. */
sealed interface PrintState {
    data object Idle : PrintState
    data object Connecting : PrintState

    /** [progress] is 0 to 1. */
    data class Printing(val progress: Float) : PrintState
    data object Done : PrintState
    data object Cancelled : PrintState
    data class Failed(val message: String) : PrintState

    val isBusy: Boolean get() = this is Connecting || this is Printing
}
