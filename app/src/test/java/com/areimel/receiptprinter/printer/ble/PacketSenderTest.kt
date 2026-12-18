@file:OptIn(ExperimentalCoroutinesApi::class)

package com.areimel.receiptprinter.printer.ble

import com.areimel.receiptprinter.printer.PrinterException
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.async
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Test

class PacketSenderTest {
    private fun TestScope.port(maxWrite: Int = 4) = FakeGattPort(maxWrite) { testScheduler.currentTime }

    private fun sender(port: FakeGattPort) = PacketSender(port, testConstants())

    private suspend fun PacketSender.sendAll(
        packets: List<ByteArray>,
        isCancelled: () -> Boolean = { false },
        progress: MutableList<Float> = mutableListOf(),
    ) = send(packets, isCancelled) { progress += it }

    @Test
    fun chunksEachPacketToMaxWriteSizeInOrder() = runTest {
        val port = port(maxWrite = 4)
        val packet = row(7, size = 10)

        assertTrue(sender(port).sendAll(listOf(packet)))

        assertEquals(listOf(4, 4, 2), port.writes.map { it.size })
        assertArrayEquals(packet, port.bytes())
    }

    @Test
    fun sendsAllPacketsInOrder() = runTest {
        val port = port(maxWrite = 5)
        val packets = listOf(other(1), row(2), row(3, size = 7), other(4, size = 3))

        assertTrue(sender(port).sendAll(packets))

        assertArrayEquals(join(*packets.toTypedArray()), port.bytes())
        assertTrue(port.writes.all { it.size <= 5 })
    }

    @Test
    fun reportsProgressPerRasterRow() = runTest {
        val progress = mutableListOf<Float>()
        val packets = listOf(other(0), row(1), row(2), other(3), row(4), other(5))

        sender(port()).sendAll(packets, progress = progress)

        assertEquals(listOf(1f / 3, 2f / 3, 1f), progress)
    }

    @Test
    fun noRasterRowsMeansNoProgressAndNoDivideByZero() = runTest {
        val progress = mutableListOf<Float>()

        assertTrue(sender(port()).sendAll(listOf(other(1)), progress = progress))

        assertEquals(emptyList<Float>(), progress)
    }

    @Test
    fun pacesChunksRowsAndSettleOnVirtualTime() = runTest {
        val port = port(maxWrite = 4)

        // row: chunks at 0, 4, 8, then 15 ms; row: 23, 27, 31, then 15 ms; other: 46, 50 (no 15 ms).
        sender(port).sendAll(listOf(row(1), row(2), other(3)))

        assertEquals(listOf(0L, 4L, 8L, 23L, 27L, 31L, 46L, 50L), port.writeTimes)
        assertEquals(50L + 500L, testScheduler.currentTime) // settle delay before returning
    }

    @Test
    fun pausesOnBufferFullAndResumesOnReady() = runTest {
        val port = port(maxWrite = 4)
        port.afterWrite = { _, index -> if (index == 0) port.notify(FULL) }
        val packets = listOf(row(1), row(2), row(3))

        val job = async { sender(port).sendAll(packets) }
        advanceTimeBy(5_000)
        runCurrent()

        // The row in flight is finished; nothing after it while the buffer is full.
        assertEquals(3, port.writes.size)
        assertArrayEquals(row(1), port.bytes())
        assertFalse(job.isCompleted)

        port.notify(READY)
        advanceUntilIdle()

        assertTrue(job.await())
        assertArrayEquals(join(*packets.toTypedArray()), port.bytes())
        assertTrue(port.writeTimes[3] >= 5_000)
    }

    @Test
    fun ignoresUnrelatedNotifications() = runTest {
        val port = port(maxWrite = 4)
        port.afterWrite = { _, index ->
            if (index == 0) {
                port.notify(FULL + byteArrayOf(0)) // longer than "full"
                port.notify(FULL.copyOf(FULL.size - 1)) // shorter
                port.notify(hex("5178ae0101002070ff")) // other status byte
                port.notify(ByteArray(0))
            }
        }

        assertTrue(sender(port).sendAll(listOf(row(1), row(2))))

        assertEquals(listOf(0L, 4L, 8L, 23L, 27L, 31L), port.writeTimes)
    }

    @Test
    fun failsWhenBufferStaysFullForTenSeconds() = runTest {
        val port = port(maxWrite = 4)
        port.afterWrite = { _, index -> if (index == 0) port.notify(FULL) }

        try {
            sender(port).sendAll(listOf(row(1), row(2)))
            fail("expected PrinterException")
        } catch (e: PrinterException) {
            assertEquals(BleText.BUFFER_FULL, e.message)
        }

        // Row 1 (8 ms of chunks + 15 ms), then the 10 s wait, then a best-effort feed and settle.
        assertEquals(23L + 10_000L, port.writeTimes[3])
        assertArrayEquals(join(row(1), FEED), port.bytes())
    }

    @Test
    fun readyJustBeforeTheTimeoutResumes() = runTest {
        val port = port(maxWrite = 4)
        port.afterWrite = { _, index -> if (index == 0) port.notify(FULL) }

        val job = async { sender(port).sendAll(listOf(row(1), row(2))) }
        advanceTimeBy(23 + 9_999)
        port.notify(READY)
        advanceUntilIdle()

        assertTrue(job.await())
        assertArrayEquals(join(row(1), row(2)), port.bytes())
    }

    @Test
    fun cancelBetweenPacketsFinishesThePacketThenFeeds() = runTest {
        val port = port(maxWrite = 4)
        var cancelled = false
        // Cancel is requested while row 2's first chunk is going out.
        port.afterWrite = { _, index -> if (index == 3) cancelled = true }

        val result = sender(port).sendAll(listOf(row(1), row(2), row(3)), isCancelled = { cancelled })

        assertFalse(result)
        assertArrayEquals(join(row(1), row(2), FEED), port.bytes())
        val feedEnd = port.writeTimes.last()
        assertEquals(feedEnd + 500L, testScheduler.currentTime)
    }

    @Test
    fun cancelBeforeTheFirstScanlineSendsNothingNotEvenTheFeed() = runTest {
        val port = port()

        assertFalse(sender(port).sendAll(listOf(other(1), row(1)), isCancelled = { true }))

        assertTrue(port.writes.isEmpty())
        assertEquals(0L, testScheduler.currentTime)
    }

    @Test
    fun cancelAfterOnlyNonRasterPacketsDoesNotFeed() = runTest {
        val port = port(maxWrite = 6)
        var cancelled = false
        port.afterWrite = { _, _ -> cancelled = true }

        assertFalse(sender(port).sendAll(listOf(other(1), row(1)), isCancelled = { cancelled }))

        assertArrayEquals(other(1), port.bytes())
    }

    @Test
    fun droppedConnectionWhileFullFailsAtOnce() = runTest {
        val port = port()
        port.afterWrite = { _, index -> if (index == 0) port.notify(FULL) }

        val job = async { runCatching { sender(port).sendAll(listOf(row(1), row(2))) } }
        advanceTimeBy(100)
        port.drop()
        advanceUntilIdle()

        val error = job.await().exceptionOrNull()
        assertEquals(BleText.LOST, error?.message)
        assertTrue(testScheduler.currentTime < 1_000)
        assertArrayEquals(row(1), port.bytes()) // no feed attempted on a lost link
    }

    @Test
    fun writeFailureFailsThePrint() = runTest {
        val port = port()
        port.writeError = PrinterException(BleText.LOST)

        val error = runCatching { sender(port).sendAll(listOf(row(1))) }.exceptionOrNull()

        assertTrue(error is PrinterException)
        assertEquals(BleText.LOST, error?.message)
    }

    @Test
    fun coroutineCancelFinishesThePacketAndFeeds() = runTest {
        val port = port(maxWrite = 4)

        val job = async { sender(port).sendAll(listOf(row(1), row(2))) }
        advanceTimeBy(5) // row 1: chunks at 0 and 4 sent, the one at 8 pending
        job.cancel()
        advanceUntilIdle()

        assertTrue(job.isCancelled)
        assertArrayEquals(join(row(1), FEED), port.bytes())
    }

    @Test
    fun listenerIsClearedAfterTheJob() = runTest {
        val port = port()

        sender(port).sendAll(listOf(row(1)))

        assertEquals(null, port.current)
    }

    @Test
    fun scanlineIsRecognisedByTheThirdByte() {
        val sender = PacketSender(FakeGattPort(), testConstants())
        assertTrue(sender.isScanline(row(0)))
        assertFalse(sender.isScanline(other(0)))
        assertFalse(sender.isScanline(byteArrayOf(0x51, 0x78)))
    }
}
