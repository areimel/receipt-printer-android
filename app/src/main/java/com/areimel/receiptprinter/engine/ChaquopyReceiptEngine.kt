package com.areimel.receiptprinter.engine

import com.chaquo.python.Kwarg
import com.chaquo.python.PyException
import com.chaquo.python.PyObject
import com.chaquo.python.Python
import kotlinx.coroutines.asCoroutineDispatcher
import kotlinx.coroutines.withContext
import java.io.File
import java.util.concurrent.Executors

/** The [ReceiptEngine] backed by python/receipt_bridge.py. All calls run on one background thread. */
class ChaquopyReceiptEngine : ReceiptEngine {
    private val dispatcher = Executors.newSingleThreadExecutor { task ->
        Thread(task, "receipt-engine").apply { isDaemon = true }
    }.asCoroutineDispatcher()

    // Only touched from the engine thread.
    private var bridgeModule: PyObject? = null
    private var cachedConstants: ProtocolConstants? = null
    private var cachedDitherModes: List<String>? = null

    private val bridge: PyObject
        get() = bridgeModule ?: Python.getInstance().getModule("receipt_bridge").also { bridgeModule = it }

    /** The one place where Python failures become [EngineException]. */
    private suspend fun <T> onEngine(block: () -> T): T = withContext(dispatcher) {
        try {
            block()
        } catch (e: EngineException) {
            throw e
        } catch (e: PyException) {
            throw EngineException(userMessage(e), e)
        }
    }

    override suspend fun renderMarkdown(text: String, baseDir: File?, energy: Int?): RenderedPrint = onEngine {
        val args = mutableListOf<Any>(text)
        baseDir?.let { args.add(Kwarg("base_dir", it.absolutePath)) }
        energy?.let { args.add(Kwarg("energy", it)) }
        toRendered(bridge.callAttr("render_markdown", *args.toTypedArray()))
    }

    override suspend fun renderPhoto(file: File, options: PhotoOptions, energy: Int?): RenderedPrint = onEngine {
        val args = mutableListOf<Any>(
            file.absolutePath,
            Kwarg("rotate", options.rotate),
            Kwarg("brightness", options.brightness.toDouble()),
            Kwarg("contrast", options.contrast.toDouble()),
            Kwarg("dither", options.dither),
        )
        energy?.let { args.add(Kwarg("energy", it)) }
        toRendered(bridge.callAttr("render_photo", *args.toTypedArray()))
    }

    override suspend fun weatherMarkdown(place: Place): String = onEngine {
        bridge.callAttr("weather_markdown", place.latitude, place.longitude, place.name).toString()
    }

    override suspend fun todoMarkdown(text: String, includeDone: Boolean): String? = onEngine {
        bridge.callAttr("todo_markdown", text, Kwarg("include_done", includeDone))?.toString()
    }

    override suspend fun findPlace(name: String): Place = onEngine {
        val found = bridge.callAttr("find_place", name)
        Place(
            name = item(found, "name").toString(),
            latitude = item(found, "latitude").toDouble(),
            longitude = item(found, "longitude").toDouble(),
        )
    }

    override suspend fun protocolConstants(): ProtocolConstants = onEngine {
        cachedConstants ?: bridge.callAttr("protocol_constants").let { d ->
            ProtocolConstants(
                bufferFull = bytesOf(item(d, "buffer_full")),
                bufferReady = bytesOf(item(d, "buffer_ready")),
                scanlineCommand = item(d, "scanline_command").toInt(),
                cancelFeedPacket = bytesOf(item(d, "cancel_feed_packet")),
                printWidth = item(d, "print_width").toInt(),
            )
        }.also { cachedConstants = it }
    }

    override suspend fun ditherModes(): List<String> = onEngine {
        cachedDitherModes ?: bridge.callAttr("dither_modes").asList().map { it.toString() }
            .also { cachedDitherModes = it }
    }

    private fun toRendered(r: PyObject): RenderedPrint = RenderedPrint(
        png = bytesOf(attr(r, "png")),
        packets = splitPackets(bytesOf(attr(r, "packets"))),
        width = attr(r, "width").toInt(),
        height = attr(r, "height").toInt(),
        scanlines = attr(r, "scanlines").toInt(),
    )

    private fun attr(obj: PyObject, name: String): PyObject = obj.callAttr("__getattribute__", name)

    private fun item(dict: PyObject, key: String): PyObject = dict.callAttr("__getitem__", key)

    private fun bytesOf(value: PyObject): ByteArray = value.toJava(ByteArray::class.java)

    private companion object {

        fun userMessage(e: PyException): String {
            val raw = e.message.orEmpty().trim()
            return if (raw.startsWith("BridgeError:")) {
                raw.removePrefix("BridgeError:").trim().ifEmpty { "Something went wrong." }
            } else {
                "Something went wrong in the print engine."
            }
        }
    }
}
