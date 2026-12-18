package com.areimel.receiptprinter.printer

import com.areimel.receiptprinter.engine.EngineException
import com.areimel.receiptprinter.engine.RenderedPrint
import java.util.concurrent.atomic.AtomicBoolean
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import kotlin.coroutines.cancellation.CancellationException

/**
 * Runs the one print job at a time and exposes where it is as [state].
 *
 * Cancelling only raises a flag the link checks between packets; the coroutine is never
 * cancelled, so a packet is never cut short.
 */
class PrintController(
    private val scope: CoroutineScope,
    private val linkFor: suspend (PrinterDevice) -> PrinterLink,
    private val dispatcher: CoroutineDispatcher = Dispatchers.IO,
) {
    private val _state = MutableStateFlow<PrintState>(PrintState.Idle)
    val state: StateFlow<PrintState> = _state.asStateFlow()

    private val cancelRequested = AtomicBoolean(false)
    private val lock = Any()

    fun print(print: RenderedPrint, device: PrinterDevice) {
        synchronized(lock) {
            if (_state.value.isBusy) return
            cancelRequested.set(false)
            _state.value = PrintState.Connecting
        }
        scope.launch(dispatcher) {
            _state.value = try {
                val link = linkFor(device)
                val finished = link.print(
                    packets = print.packets,
                    isCancelled = { cancelRequested.get() },
                    onStatus = { status ->
                        _state.value = when (status) {
                            LinkStatus.Connecting -> PrintState.Connecting
                            is LinkStatus.Sending -> PrintState.Printing(status.progress)
                        }
                    },
                )
                if (finished) PrintState.Done else PrintState.Cancelled
            } catch (e: CancellationException) {
                throw e
            } catch (e: PrinterException) {
                PrintState.Failed(e.message ?: GENERIC_FAILURE)
            } catch (e: EngineException) {
                PrintState.Failed(e.message ?: GENERIC_FAILURE)
            } catch (e: Exception) {
                PrintState.Failed(GENERIC_FAILURE)
            }
        }
    }

    /** Asks the running job to stop at the next packet boundary. */
    fun cancel() {
        cancelRequested.set(true)
    }

    /** Dismisses a finished result; no effect while a job is running. */
    fun acknowledge() {
        synchronized(lock) {
            val current = _state.value
            if (current is PrintState.Done || current is PrintState.Cancelled || current is PrintState.Failed) {
                _state.value = PrintState.Idle
            }
        }
    }

    private companion object {
        const val GENERIC_FAILURE = "Something went wrong while printing. Please try again."
    }
}
