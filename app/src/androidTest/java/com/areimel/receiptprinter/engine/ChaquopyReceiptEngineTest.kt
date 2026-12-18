package com.areimel.receiptprinter.engine

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Color
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File

@RunWith(AndroidJUnit4::class)
class ChaquopyReceiptEngineTest {
    private val engine = ChaquopyReceiptEngine()

    private val design = """
        # HELLO

        Body text with **bold** and *italic* runs.

        - [ ] a task
        - [x] a finished task

        !icon(day-sunny, size=48): Sunny

        !qr(https://example.com)

        !barcode(code128, RECEIPT-0001)
    """.trimIndent()

    private fun assertDecodes(r: RenderedPrint) {
        val bitmap = BitmapFactory.decodeByteArray(r.png, 0, r.png.size)
        assertNotNull(bitmap)
        assertEquals(384, bitmap.width)
        assertEquals(r.height, bitmap.height)
        assertEquals(384, r.width)
        assertTrue(r.packets.size > r.height)
        assertEquals(r.height + 1, r.scanlines)
    }

    @Test
    fun rendersADesign(): Unit = runBlocking {
        val r = engine.renderMarkdown(design)
        assertDecodes(r)
        assertTrue(r.height > 300)
    }

    @Test
    fun badDesignGivesReadableError(): Unit = runBlocking {
        try {
            engine.renderMarkdown("hi\n\n!text(size=999): x\n")
            fail("expected EngineException")
        } catch (e: EngineException) {
            assertTrue(e.message!!, e.message!!.startsWith("Line "))
            assertTrue(e.message!!, !e.message!!.contains("BridgeError"))
        }
    }

    @Test
    fun rendersAPhotoWithEveryDitherMode(): Unit = runBlocking {
        val dir = InstrumentationRegistry.getInstrumentation().targetContext.cacheDir
        val file = File(dir, "engine-test-photo.png")
        val bmp = Bitmap.createBitmap(100, 60, Bitmap.Config.ARGB_8888)
        for (x in 0 until 100) for (y in 0 until 60) {
            val v = x * 255 / 99
            bmp.setPixel(x, y, Color.rgb(v, v, v))
        }
        file.outputStream().use { bmp.compress(Bitmap.CompressFormat.PNG, 100, it) }
        val modes = engine.ditherModes()
        assertTrue(modes.isNotEmpty())
        for (mode in modes) {
            assertDecodes(engine.renderPhoto(file, PhotoOptions(rotate = 90, dither = mode)))
        }
        file.delete()
    }

    @Test
    fun todoMarkdown(): Unit = runBlocking {
        assertNotNull(engine.todoMarkdown("- [ ] milk"))
        assertNull(engine.todoMarkdown(""))
    }

    @Test
    fun protocolConstants(): Unit = runBlocking {
        val c = engine.protocolConstants()
        assertEquals(9, c.bufferFull.size)
        assertEquals(9, c.bufferReady.size)
        assertEquals(0xA2, c.scanlineCommand)
        assertEquals(384, c.printWidth)
        assertTrue(c.cancelFeedPacket.isNotEmpty())
    }
}
