@file:OptIn(ExperimentalCoroutinesApi::class)

package com.areimel.receiptprinter.printer.ble

import com.areimel.receiptprinter.printer.LinkStatus
import com.areimel.receiptprinter.printer.PrinterException
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.async
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class BlePrintJobTest {
    private suspend fun TestScope.print(
        connect: suspend (Int) -> GattPort,
        packets: List<ByteArray> = listOf(row(1), row(2), FEED),
        statuses: MutableList<LinkStatus> = mutableListOf(),
        isCancelled: () -> Boolean = { false },
    ) = runBlePrint(
        connect = connect,
        constants = testConstants(),
        timing = PacketTiming(),
        packets = packets,
        isCancelled = isCancelled,
        onStatus = { statuses += it },
    )

    @Test
    fun retriesConnectWithThreeAndSixSecondBackoff() = runTest {
        val port = FakeGattPort()
        val attemptTimes = mutableListOf<Long>()

        val ok = print(connect = { attempt ->
            attemptTimes += testScheduler.currentTime
            if (attempt < 2) throw PrinterException("no") else port
        })

        assertTrue(ok)
        assertEquals(listOf(0L, 3_000L, 9_000L), attemptTimes)
        assertEquals(1, port.closeCount)
    }

    @Test
    fun failsWithPlainMessageAfterThreeAttempts() = runTest {
        var attempts = 0

        val error = runCatching {
            print(connect = { attempts++; throw IllegalStateException("status 133") })
        }.exceptionOrNull()

        assertEquals(3, attempts)
        assertTrue(error is PrinterException)
        assertEquals(BleText.CONNECT_FAILED, error?.message)
        assertEquals(9_000L, testScheduler.currentTime)
    }

    @Test
    fun reportsSendingStatusFromZeroToOne() = runTest {
        val statuses = mutableListOf<LinkStatus>()

        print(connect = { FakeGattPort() }, statuses = statuses)

        assertEquals(
            listOf(LinkStatus.Sending(0f), LinkStatus.Sending(0.5f), LinkStatus.Sending(1f)),
            statuses,
        )
    }

    @Test
    fun closesThePortWhenSendingFails() = runTest {
        val port = FakeGattPort().apply { writeError = PrinterException(BleText.LOST) }

        val error = runCatching { print(connect = { port }) }.exceptionOrNull()

        assertEquals(BleText.LOST, error?.message)
        assertEquals(1, port.closeCount)
    }

    @Test
    fun closesThePortWhenTheCoroutineIsCancelled() = runTest {
        val port = FakeGattPort(clock = { testScheduler.currentTime })
        val packets = List(50) { row(it) }

        val job = async { print(connect = { port }, packets = packets) }
        advanceTimeBy(100)
        job.cancel()
        advanceUntilIdle()

        assertTrue(job.isCancelled)
        assertEquals(1, port.closeCount)
        // The cancel feed went out before closing.
        assertTrue(port.writes.isNotEmpty())
        assertTrue(port.bytes().takeLast(FEED.size).toByteArray().contentEquals(FEED))
    }

    @Test
    fun cancellingWhileWaitingToRetryDoesNotConnectAgain() = runTest {
        var attempts = 0

        val job = async { print(connect = { attempts++; throw PrinterException("no") }) }
        advanceTimeBy(1_000)
        job.cancel()
        advanceUntilIdle()

        assertEquals(1, attempts)
        assertTrue(job.isCancelled)
    }

    @Test
    fun cancelBeforeConnectingReturnsFalseWithoutOpeningAPort() = runTest {
        var attempts = 0

        val ok = print(connect = { attempts++; FakeGattPort() }, isCancelled = { true })

        assertFalse(ok)
        assertEquals(0, attempts)
        assertEquals(0L, testScheduler.currentTime)
    }

    @Test
    fun cancelDuringBackoffReturnsFalsePromptlyAndStopsRetrying() = runTest {
        var attempts = 0
        var cancelled = false

        val job = async {
            print(connect = { attempts++; throw PrinterException("no") }, isCancelled = { cancelled })
        }
        advanceTimeBy(1_000)
        cancelled = true
        advanceUntilIdle()

        assertFalse(job.await())
        assertEquals(1, attempts)
        assertTrue(testScheduler.currentTime <= 1_100L)
    }

    @Test
    fun cancelWhileAttemptFailsIsNotAnError() = runTest {
        var cancelled = false

        val ok = print(
            connect = { cancelled = true; throw IllegalStateException("status 133") },
            isCancelled = { cancelled },
        )

        assertFalse(ok)
    }

    @Test
    fun cancelRightAfterConnectSendsNothingAndClosesThePort() = runTest {
        val port = FakeGattPort()
        var cancelled = false

        val ok = print(connect = { cancelled = true; port }, isCancelled = { cancelled })

        assertFalse(ok)
        assertTrue(port.writes.isEmpty())
        assertEquals(1, port.closeCount)
    }
}
