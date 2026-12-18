package com.areimel.receiptprinter

import android.graphics.BitmapFactory
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.chaquo.python.Python
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

/** Proof that the Python engine (Pillow, pyfiglet, pyStrich, fonts) runs on Android itself. */
@RunWith(AndroidJUnit4::class)
class PythonEngineSmokeTest {
    private val design = """
        # HELLO

        Body text with **bold** and *italic* runs.

        - [ ] a task
        - [x] a finished task

        !icon(day-sunny, size=48): Sunny

        !qr(https://example.com)

        !barcode(code128, RECEIPT-0001)
    """.trimIndent()

    @Test
    fun rendersADesignOnTheDevice() {
        val rendered = Python.getInstance().getModule("receipt_bridge").callAttr("render_markdown", design)
        val png = rendered["png"]!!.toJava(ByteArray::class.java)
        val bitmap = BitmapFactory.decodeByteArray(png, 0, png.size)
        assertEquals(384, bitmap.width)
        assertEquals(rendered["height"]!!.toInt(), bitmap.height)
        assertTrue("a real design is taller than 300 rows", bitmap.height > 300)
        assertTrue(rendered["packets"]!!.toJava(ByteArray::class.java).size > bitmap.height * 48)
    }
}
