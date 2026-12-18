package com.areimel.receiptprinter.printer.ble

import com.areimel.receiptprinter.engine.ProtocolConstants

fun hex(text: String): ByteArray = text.chunked(2).map { it.toInt(16).toByte() }.toByteArray()

val FULL = hex("5178ae0101001070ff")
val READY = hex("5178ae0101000000ff")
val FEED = hex("5178a1000200300030ff")

fun testConstants() = ProtocolConstants(
    bufferFull = FULL,
    bufferReady = READY,
    scanlineCommand = 0xA2,
    cancelFeedPacket = FEED,
    printWidth = 384,
)

/** A raster-row packet of [size] bytes, its body filled with [tag] so packets are told apart. */
fun row(tag: Int, size: Int = 10) = ByteArray(size) { i ->
    when (i) {
        0 -> 0x51
        1 -> 0x78
        2 -> 0xA2
        else -> tag
    }.toByte()
}

/** A non-raster packet (command 0xAF) of [size] bytes. */
fun other(tag: Int, size: Int = 6) = ByteArray(size) { i ->
    when (i) {
        0 -> 0x51
        1 -> 0x78
        2 -> 0xAF
        else -> tag
    }.toByte()
}

/** Records every chunk with the (virtual) time it was written. */
class FakeGattPort(
    override val maxWriteSize: Int = 4,
    private val clock: () -> Long = { 0L },
) : GattPort {
    val writes = mutableListOf<ByteArray>()
    val writeTimes = mutableListOf<Long>()
    var current: GattPort.Listener? = null
    var closeCount = 0

    /** Runs after each recorded write, e.g. to send a notification or flip a cancel flag. */
    var afterWrite: (chunk: ByteArray, index: Int) -> Unit = { _, _ -> }

    /** When set, every write throws it. */
    var writeError: Exception? = null

    override fun setListener(listener: GattPort.Listener?) {
        current = listener
    }

    override suspend fun write(chunk: ByteArray) {
        writeError?.let { throw it }
        require(chunk.size <= maxWriteSize) { "chunk of ${chunk.size} > $maxWriteSize" }
        writes += chunk
        writeTimes += clock()
        afterWrite(chunk, writes.size - 1)
    }

    override suspend fun close() {
        closeCount++
    }

    fun notify(value: ByteArray) = current!!.onNotification(value)

    fun drop() = current!!.onDisconnected()

    /** Everything written, joined. */
    fun bytes(): ByteArray = writes.fold(ByteArray(0)) { acc, chunk -> acc + chunk }
}

fun join(vararg packets: ByteArray): ByteArray = packets.fold(ByteArray(0)) { acc, p -> acc + p }
