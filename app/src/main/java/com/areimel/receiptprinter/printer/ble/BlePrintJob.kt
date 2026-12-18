package com.areimel.receiptprinter.printer.ble

import com.areimel.receiptprinter.engine.ProtocolConstants
import com.areimel.receiptprinter.printer.LinkStatus
import com.areimel.receiptprinter.printer.PrinterException
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.NonCancellable
import kotlinx.coroutines.delay
import kotlinx.coroutines.withContext

/** Connect attempts and the waits between them, as on desktop. */
internal val CONNECT_BACKOFF_MS = listOf(3_000L, 6_000L)

/** How often a wait re-checks the cancel flag. */
internal const val CANCEL_POLL_MS = 100L

/** Waits [ms] in small steps. Returns false as soon as [isCancelled] turns true. */
internal suspend fun waitUnlessCancelled(ms: Long, isCancelled: () -> Boolean): Boolean {
    var left = ms
    while (left > 0) {
        if (isCancelled()) return false
        val step = minOf(CANCEL_POLL_MS, left)
        delay(step)
        left -= step
    }
    return !isCancelled()
}

/**
 * Calls [connect] up to `backoffMs.size + 1` times, waiting `backoffMs[i]` after failure i.
 * Returns null when [isCancelled] turns true before an attempt, during a wait, or while attempts
 * are failing (never an exception then). A port returned after a cancel is the caller's to close.
 * Coroutine cancellation is never retried. Throws [PrinterException] after the last failure.
 */
internal suspend fun connectWithRetries(
    backoffMs: List<Long> = CONNECT_BACKOFF_MS,
    isCancelled: () -> Boolean = { false },
    connect: suspend (attempt: Int) -> GattPort,
): GattPort? {
    var last: Exception? = null
    for (attempt in 0..backoffMs.size) {
        if (isCancelled()) return null
        try {
            return connect(attempt)
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            last = e
        }
        if (isCancelled()) return null
        if (attempt < backoffMs.size && !waitUnlessCancelled(backoffMs[attempt], isCancelled)) return null
    }
    val reason = (last as? PrinterException)?.takeIf { it.message == BleText.NOT_X6H }
    throw reason ?: PrinterException(BleText.CONNECT_FAILED, last)
}

/**
 * The Android-free part of a print: connect with retries, send with [PacketSender], and always
 * close the port, even when the coroutine is cancelled (an open connection stops the printer
 * advertising, so it could not be found again). A cancel before or during the connect, or right
 * after it, returns false without sending anything (not even the feed: nothing was printed).
 */
internal suspend fun runBlePrint(
    connect: suspend (attempt: Int) -> GattPort,
    constants: ProtocolConstants,
    timing: PacketTiming,
    packets: List<ByteArray>,
    isCancelled: () -> Boolean,
    onStatus: (LinkStatus) -> Unit,
    backoffMs: List<Long> = CONNECT_BACKOFF_MS,
): Boolean {
    val port = connectWithRetries(backoffMs, isCancelled, connect) ?: return false
    try {
        if (isCancelled()) return false
        onStatus(LinkStatus.Sending(0f))
        return PacketSender(port, constants, timing).send(packets, isCancelled) {
            onStatus(LinkStatus.Sending(it))
        }
    } finally {
        withContext(NonCancellable) {
            try {
                port.close()
            } catch (ignored: Exception) {
                // close() is documented not to throw; never let it hide the real result.
            }
        }
    }
}
