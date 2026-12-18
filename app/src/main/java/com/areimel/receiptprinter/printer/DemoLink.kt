package com.areimel.receiptprinter.printer

import kotlinx.coroutines.delay

/** A simulated printer for demos and emulator testing: same behaviour as a real link, no hardware. */
class DemoLink(private val rowDelayMillis: Long = 4) : PrinterLink {
    override suspend fun print(
        packets: List<ByteArray>,
        isCancelled: () -> Boolean,
        onStatus: (LinkStatus) -> Unit,
    ): Boolean {
        onStatus(LinkStatus.Connecting)
        delay(CONNECT_MILLIS)
        val total = packets.size
        onStatus(LinkStatus.Sending(0f))
        for (index in packets.indices) {
            if (isCancelled()) return false
            delay(rowDelayMillis)
            onStatus(LinkStatus.Sending((index + 1).toFloat() / total))
        }
        return true
    }

    private companion object {
        const val CONNECT_MILLIS = 600L
    }
}
