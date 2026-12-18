package com.areimel.receiptprinter.engine

import java.io.File

/** A failure with a plain message that can be shown to the user as is. */
class EngineException(message: String, cause: Throwable? = null) : Exception(message, cause)

/** One rendered print: the exact bitmap (as PNG) and the packets that print it. */
class RenderedPrint(
    val png: ByteArray,
    /** Protocol packets in send order. Built by the Python engine; never edited in Kotlin. */
    val packets: List<ByteArray>,
    val width: Int,
    val height: Int,
    /** How many of [packets] are raster rows; progress is counted in these. */
    val scanlines: Int,
)

data class PhotoOptions(
    /** Clockwise turn: 0, 90, 180 or 270. */
    val rotate: Int = 0,
    /** -1.0 to 1.0. */
    val brightness: Float = 0f,
    /** -1.0 to 1.0. */
    val contrast: Float = 0f,
    /** One of [ReceiptEngine.ditherModes]. */
    val dither: String = "atkinson",
)

data class Place(val name: String, val latitude: Double, val longitude: Double)

/** The few protocol facts the Bluetooth code needs. Kotlin only compares these bytes. */
class ProtocolConstants(
    /** Notification the printer sends when its buffer is full: stop sending. */
    val bufferFull: ByteArray,
    /** Notification the printer sends when it can take data again. */
    val bufferReady: ByteArray,
    /** A packet is a raster row when its third byte (index 2) equals this. */
    val scanlineCommand: Int,
    /** Sent after a cancel so the paper clears the tear bar. */
    val cancelFeedPacket: ByteArray,
    val printWidth: Int,
)

/**
 * The print engine. It is the project's Python code (python/receipt_bridge.py), and this is the
 * only way Kotlin reaches it. Every function is safe to call from any coroutine and throws
 * [EngineException] on failure.
 */
interface ReceiptEngine {
    /** [energy] is the default printhead energy, used when the design does not set its own. */
    suspend fun renderMarkdown(text: String, baseDir: File? = null, energy: Int? = null): RenderedPrint

    suspend fun renderPhoto(file: File, options: PhotoOptions = PhotoOptions(), energy: Int? = null): RenderedPrint

    /** Fetches the forecast (needs network) and returns the weather slip as Markdown. */
    suspend fun weatherMarkdown(place: Place): String

    /** The to-do slip as Markdown, or null when there is nothing to print. */
    suspend fun todoMarkdown(text: String, includeDone: Boolean = false): String?

    /** Looks a city up by name (needs network). */
    suspend fun findPlace(name: String): Place

    suspend fun protocolConstants(): ProtocolConstants

    suspend fun ditherModes(): List<String>
}
