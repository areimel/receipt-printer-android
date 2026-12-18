package com.areimel.receiptprinter.printer.ble

import com.areimel.receiptprinter.engine.ProtocolConstants
import com.areimel.receiptprinter.printer.PrinterException
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.NonCancellable
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeoutOrNull

/** Pacing, ported from the desktop `transport/ble.py`. */
data class PacketTiming(
    /** Between chunks of one packet (not after the last chunk). */
    val chunkDelayMs: Long = 4,
    /** After each raster-row packet. */
    val scanlineDelayMs: Long = 15,
    /** How long the buffer may stay full before the print fails. */
    val readyTimeoutMs: Long = 10_000,
    /** After the last packet (or the cancel feed), so queued writes drain before disconnecting. */
    val settleDelayMs: Long = 500,
)

/**
 * Sends one job's packets over a [GattPort] at a pace the printer can take.
 *
 * Flow control: a notification exactly equal to [ProtocolConstants.bufferFull] pauses before the
 * next raster row; one exactly equal to [ProtocolConstants.bufferReady] resumes. Anything else is
 * ignored. A packet's chunks are never interrupted: cancel is checked only between packets, and
 * each packet is written in a non-cancellable block. Delays use coroutine time, so tests run on
 * virtual time. One sender per job.
 */
class PacketSender(
    private val port: GattPort,
    private val constants: ProtocolConstants,
    private val timing: PacketTiming = PacketTiming(),
) {
    private enum class Buffer { Ready, Full, Lost }

    private val buffer = MutableStateFlow(Buffer.Ready)

    private val listener = object : GattPort.Listener {
        override fun onNotification(value: ByteArray) {
            val next = when {
                value.contentEquals(constants.bufferFull) -> Buffer.Full
                value.contentEquals(constants.bufferReady) -> Buffer.Ready
                else -> return
            }
            buffer.update { if (it == Buffer.Lost) it else next }
        }

        override fun onDisconnected() {
            buffer.value = Buffer.Lost
        }
    }

    fun isScanline(packet: ByteArray): Boolean =
        packet.size > 2 && (packet[2].toInt() and 0xFF) == constants.scanlineCommand

    /**
     * Sends [packets] in order. Returns true when all were sent, false when [isCancelled] turned
     * true (the cancel feed packet is then sent, but only if a raster row already went out). [onProgress] gets the fraction of raster rows
     * sent, 0 to 1, after each one. Throws [PrinterException] when the printer is lost or its
     * buffer stays full. If the coroutine itself is cancelled, the current packet is finished and
     * the paper fed out (best effort) before the cancellation goes on.
     */
    suspend fun send(
        packets: List<ByteArray>,
        isCancelled: () -> Boolean,
        onProgress: (Float) -> Unit,
    ): Boolean {
        port.setListener(listener)
        try {
            val total = packets.count(::isScanline).coerceAtLeast(1)
            var sent = 0
            for (packet in packets) {
                if (isCancelled()) {
                    if (sent > 0) {
                        sendPacket(constants.cancelFeedPacket)
                        delay(timing.settleDelayMs)
                    }
                    return false
                }
                val scanline = isScanline(packet)
                if (scanline) awaitReady()
                checkConnected()
                sendPacket(packet)
                if (scanline) {
                    delay(timing.scanlineDelayMs)
                    sent++
                    onProgress(sent.toFloat() / total)
                }
            }
            delay(timing.settleDelayMs)
            return true
        } catch (e: CancellationException) {
            withContext(NonCancellable) { feedQuietly() }
            throw e
        } finally {
            port.setListener(null)
        }
    }

    private fun checkConnected() {
        if (buffer.value == Buffer.Lost) throw PrinterException(BleText.LOST)
    }

    /** Waits until the buffer is not full; fails after [PacketTiming.readyTimeoutMs]. */
    private suspend fun awaitReady() {
        val state = withTimeoutOrNull(timing.readyTimeoutMs) { buffer.first { it != Buffer.Full } }
        when (state) {
            null -> {
                feedQuietly()
                throw PrinterException(BleText.BUFFER_FULL)
            }
            Buffer.Lost -> throw PrinterException(BleText.LOST)
            Buffer.Ready, Buffer.Full -> Unit
        }
    }

    /** Writes the whole packet in chunks; never interrupted by coroutine cancellation. */
    private suspend fun sendPacket(packet: ByteArray) = withContext(NonCancellable) {
        val size = port.maxWriteSize.coerceAtLeast(1)
        var start = 0
        while (start < packet.size) {
            val end = minOf(start + size, packet.size)
            port.write(packet.copyOfRange(start, end))
            start = end
            if (start < packet.size) delay(timing.chunkDelayMs)
        }
    }

    /** Best effort: feed the paper out after a failure or a coroutine cancel. */
    private suspend fun feedQuietly() {
        if (buffer.value == Buffer.Lost) return
        try {
            sendPacket(constants.cancelFeedPacket)
            withContext(NonCancellable) { delay(timing.settleDelayMs) }
        } catch (ignored: Exception) {
            // The link is already failing; the original error is the one to report.
        }
    }
}
