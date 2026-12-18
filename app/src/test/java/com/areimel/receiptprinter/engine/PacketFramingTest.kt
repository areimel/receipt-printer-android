package com.areimel.receiptprinter.engine

import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Test

class PacketFramingTest {
    @Test
    fun emptyBlobGivesNoPackets() {
        assertTrue(splitPackets(ByteArray(0)).isEmpty())
    }

    @Test
    fun splitsSeveralPackets() {
        val blob = byteArrayOf(0, 3, 1, 2, 3, 0, 0, 0, 1, 9)
        val packets = splitPackets(blob)
        assertEquals(3, packets.size)
        assertArrayEquals(byteArrayOf(1, 2, 3), packets[0])
        assertEquals(0, packets[1].size)
        assertArrayEquals(byteArrayOf(9), packets[2])
    }

    @Test
    fun readsLengthsAbove255AsUnsigned() {
        val body = ByteArray(300) { 7 }
        val packets = splitPackets(byteArrayOf(0x01, 0x2C) + body)
        assertEquals(1, packets.size)
        assertArrayEquals(body, packets[0])
    }

    @Test
    fun truncatedBlobsThrow() {
        for (blob in listOf(byteArrayOf(0), byteArrayOf(0, 3, 1, 2), byteArrayOf(0, 1, 5, 0))) {
            try {
                splitPackets(blob)
                fail("expected EngineException")
            } catch (_: EngineException) {
            }
        }
    }
}
