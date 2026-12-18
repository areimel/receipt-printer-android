package com.areimel.receiptprinter.printer

import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class DemoLinkTest {
    private val packets = List(100) { ByteArray(2) }

    @Test
    fun completesAndReportsProgress() = runTest {
        val statuses = mutableListOf<LinkStatus>()

        val result = DemoLink(rowDelayMillis = 4).print(packets, { false }, { statuses += it })

        assertTrue(result)
        assertEquals(LinkStatus.Connecting, statuses.first())
        assertEquals(LinkStatus.Sending(1f), statuses.last())
        // 600 ms connect + 100 packets x 4 ms, all in virtual time.
        assertEquals(1000L, testScheduler.currentTime)
    }

    @Test
    fun stopsWhenCancelled() = runTest {
        var sent = 0
        val result = DemoLink(rowDelayMillis = 4).print(
            packets,
            isCancelled = { sent >= 10 },
            onStatus = { if (it is LinkStatus.Sending && it.progress > 0f) sent++ },
        )

        assertFalse(result)
        assertEquals(10, sent)
    }
}
