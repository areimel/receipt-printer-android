package com.areimel.receiptprinter.printer

import com.areimel.receiptprinter.engine.EngineException
import com.areimel.receiptprinter.engine.RenderedPrint
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class PrintControllerTest {
    private val device = PrinterDevice("Test", "00:11")
    private val rendered = RenderedPrint(
        png = ByteArray(0),
        packets = List(4) { ByteArray(2) },
        width = 384,
        height = 4,
        scanlines = 4,
    )

    private class FakeLink(
        private val body: suspend (isCancelled: () -> Boolean, onStatus: (LinkStatus) -> Unit) -> Boolean,
    ) : PrinterLink {
        override suspend fun print(
            packets: List<ByteArray>,
            isCancelled: () -> Boolean,
            onStatus: (LinkStatus) -> Unit,
        ): Boolean = body(isCancelled, onStatus)
    }

    @Test
    fun printWalksConnectingPrintingDone() = runTest {
        val link = FakeLink { _, onStatus ->
            onStatus(LinkStatus.Connecting)
            onStatus(LinkStatus.Sending(0.5f))
            onStatus(LinkStatus.Sending(1f))
            true
        }
        val controller = PrintController(this, { link }, StandardTestDispatcher(testScheduler))
        val seen = mutableListOf<PrintState>()
        backgroundScope.launch(UnconfinedTestDispatcher(testScheduler)) { controller.state.collect { seen += it } }

        controller.print(rendered, device)
        advanceUntilIdle()

        assertEquals(
            listOf(
                PrintState.Idle,
                PrintState.Connecting,
                PrintState.Printing(0.5f),
                PrintState.Printing(1f),
                PrintState.Done,
            ),
            seen,
        )
    }

    @Test
    fun cancelEndsInCancelled() = runTest {
        val gate = CompletableDeferred<Unit>()
        val link = FakeLink { isCancelled, onStatus ->
            onStatus(LinkStatus.Sending(0.25f))
            gate.await()
            !isCancelled()
        }
        val controller = PrintController(this, { link }, StandardTestDispatcher(testScheduler))

        controller.print(rendered, device)
        runCurrent()
        assertEquals(PrintState.Printing(0.25f), controller.state.value)
        controller.cancel()
        gate.complete(Unit)
        advanceUntilIdle()

        assertEquals(PrintState.Cancelled, controller.state.value)
    }

    @Test
    fun printerExceptionBecomesFailedWithItsMessage() = runTest {
        val link = FakeLink { _, _ -> throw PrinterException("Printer is off") }
        val controller = PrintController(this, { link }, StandardTestDispatcher(testScheduler))

        controller.print(rendered, device)
        advanceUntilIdle()

        assertEquals(PrintState.Failed("Printer is off"), controller.state.value)
    }

    @Test
    fun engineExceptionFromLinkForBecomesFailed() = runTest {
        val controller = PrintController(
            this,
            { throw EngineException("Engine broke") },
            StandardTestDispatcher(testScheduler),
        )

        controller.print(rendered, device)
        advanceUntilIdle()

        assertEquals(PrintState.Failed("Engine broke"), controller.state.value)
    }

    @Test
    fun unexpectedExceptionGivesGenericMessage() = runTest {
        val link = FakeLink { _, _ -> throw IllegalStateException("secret internals") }
        val controller = PrintController(this, { link }, StandardTestDispatcher(testScheduler))

        controller.print(rendered, device)
        advanceUntilIdle()

        val state = controller.state.value
        assertTrue(state is PrintState.Failed)
        assertTrue(!(state as PrintState.Failed).message.contains("secret"))
    }

    @Test
    fun secondPrintWhileBusyIsIgnored() = runTest {
        val gate = CompletableDeferred<Unit>()
        var linkRequests = 0
        val link = FakeLink { _, _ ->
            gate.await()
            true
        }
        val controller = PrintController(this, { linkRequests++; link }, StandardTestDispatcher(testScheduler))

        controller.print(rendered, device)
        controller.print(rendered, device)
        runCurrent()
        controller.print(rendered, device)
        gate.complete(Unit)
        advanceUntilIdle()

        assertEquals(1, linkRequests)
        assertEquals(PrintState.Done, controller.state.value)
    }

    @Test
    fun acknowledgeReturnsToIdleOnlyWhenFinished() = runTest {
        val gate = CompletableDeferred<Unit>()
        val link = FakeLink { _, _ ->
            gate.await()
            true
        }
        val controller = PrintController(this, { link }, StandardTestDispatcher(testScheduler))

        controller.print(rendered, device)
        runCurrent()
        controller.acknowledge()
        assertEquals(PrintState.Connecting, controller.state.value)

        gate.complete(Unit)
        advanceUntilIdle()
        assertEquals(PrintState.Done, controller.state.value)
        controller.acknowledge()
        assertEquals(PrintState.Idle, controller.state.value)
    }

    @Test
    fun cancelFlagResetsForNextJob() = runTest {
        val gate = CompletableDeferred<Unit>()
        var first = true
        val link = FakeLink { isCancelled, _ ->
            if (first) {
                first = false
                gate.await()
            }
            !isCancelled()
        }
        val controller = PrintController(this, { link }, StandardTestDispatcher(testScheduler))

        controller.print(rendered, device)
        runCurrent()
        controller.cancel()
        gate.complete(Unit)
        advanceUntilIdle()
        assertEquals(PrintState.Cancelled, controller.state.value)
        controller.acknowledge()

        controller.print(rendered, device)
        advanceUntilIdle()
        assertEquals(PrintState.Done, controller.state.value)
    }
}
