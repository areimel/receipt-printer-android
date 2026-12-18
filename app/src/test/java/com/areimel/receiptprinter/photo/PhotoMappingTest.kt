package com.areimel.receiptprinter.photo

import com.areimel.receiptprinter.engine.PhotoOptions
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class PhotoMappingTest {
    @Test fun knownDitherModesGetFriendlyLabels() {
        assertEquals("Atkinson", ditherLabel("atkinson"))
        assertEquals("Floyd–Steinberg", ditherLabel("floyd-steinberg"))
        assertEquals("Ordered", ditherLabel("ordered"))
        assertEquals("Threshold", ditherLabel("threshold"))
    }

    @Test fun unknownDitherModeIsMadeReadable() {
        assertEquals("Blue noise", ditherLabel("blue-noise"))
    }

    @Test fun sliderIsClampedAndRounded() {
        assertEquals(1f, sliderToOption(3f), 0f)
        assertEquals(-1f, sliderToOption(-3f), 0f)
        assertEquals(0.37f, sliderToOption(0.3712f), 0.0001f)
    }

    @Test fun sliderSnapsToZeroNearTheMiddle() {
        assertEquals(0f, sliderToOption(0.02f), 0f)
        assertEquals(0f, sliderToOption(-0.024f), 0f)
        assertEquals(0.03f, sliderToOption(0.03f), 0.0001f)
    }

    @Test fun optionLabelShowsSign() {
        assertEquals("+20", optionLabel(0.2f))
        assertEquals("-50", optionLabel(-0.5f))
        assertEquals("0", optionLabel(0f))
    }

    @Test fun rotationCyclesClockwise() {
        assertEquals(90, nextRotation(0))
        assertEquals(180, nextRotation(90))
        assertEquals(270, nextRotation(180))
        assertEquals(0, nextRotation(270))
    }

    @Test fun toneChangesAreDetected() {
        assertFalse(hasToneChanges(PhotoOptions(rotate = 90)))
        assertTrue(hasToneChanges(PhotoOptions(contrast = 0.1f)))
    }

    @Test fun sizeLimitIsAboutFortyMegabytes() {
        assertFalse(isTooLarge(MAX_PICTURE_BYTES))
        assertTrue(isTooLarge(MAX_PICTURE_BYTES + 1))
    }
}
