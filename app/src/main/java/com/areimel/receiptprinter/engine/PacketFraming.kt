package com.areimel.receiptprinter.engine

/** Splits the bridge's blob (each packet prefixed by its length, 2 bytes big-endian) into packets. */
internal fun splitPackets(blob: ByteArray): List<ByteArray> {
    val packets = ArrayList<ByteArray>()
    var i = 0
    while (i < blob.size) {
        if (i + 2 > blob.size) throw EngineException("The print data is damaged (cut off at a length).")
        val length = ((blob[i].toInt() and 0xFF) shl 8) or (blob[i + 1].toInt() and 0xFF)
        val start = i + 2
        if (start + length > blob.size) throw EngineException("The print data is damaged (a packet is cut off).")
        packets.add(blob.copyOfRange(start, start + length))
        i = start + length
    }
    return packets
}
