package com.areimel.receiptprinter.settings

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class DarknessPresetTest {
    @Test
    fun normalIsTheEngineDefault() {
        assertNull(DarknessPreset.Normal.energy)
        assertEquals(DarknessPreset.Normal, DarknessPreset.forEnergy(null))
    }

    @Test
    fun everyPresetRoundTrips() {
        for (preset in DarknessPreset.entries) {
            assertEquals(preset, DarknessPreset.forEnergy(preset.energy))
        }
    }

    @Test
    fun presetsStayInsideTheParserRangeAndAreOrdered() {
        val values = DarknessPreset.entries.map { it.energy ?: DarknessPreset.ENGINE_DEFAULT_ENERGY }
        assertTrue(values.all { it in 0..0xFFFF })
        assertEquals(values.sorted(), values)
    }

    @Test
    fun unknownEnergyPicksTheNearestPreset() {
        assertEquals(DarknessPreset.Light, DarknessPreset.forEnergy(10000))
        assertEquals(DarknessPreset.Normal, DarknessPreset.forEnergy(24000))
        assertEquals(DarknessPreset.Dark, DarknessPreset.forEnergy(31000))
        assertEquals(DarknessPreset.Darkest, DarknessPreset.forEnergy(65535))
    }
}
