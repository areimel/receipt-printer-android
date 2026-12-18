package com.areimel.receiptprinter.weather

import com.areimel.receiptprinter.engine.Place
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class PlaceResolverTest {
    private val saved = Place("Boston, MA", 42.36, -71.06)
    private val fix = Coordinates(39.95, -75.16)

    private fun resolver(granted: Boolean, location: Coordinates?, name: String?, onLocate: () -> Unit = {}) =
        PlaceResolver({ granted }, { onLocate(); location }, { name })

    @Test
    fun phoneLocationWinsWhenGrantedAndFixed() = runBlocking {
        val r = resolver(true, fix, "Philadelphia, PA").resolve(saved)
        assertEquals(Place("Philadelphia, PA", 39.95, -75.16), r.place)
        assertEquals(PlaceSource.Phone, r.source)
        assertTrue(r.permissionGranted)
    }

    @Test
    fun unnamedFixIsCalledCurrentLocation() = runBlocking {
        assertEquals("Current location", resolver(true, fix, null).resolve(null).place?.name)
        assertEquals("Current location", resolver(true, fix, "  ").resolve(null).place?.name)
    }

    @Test
    fun noPermissionUsesSavedCityWithoutAskingForLocation() = runBlocking {
        var asked = false
        val r = resolver(false, fix, "x") { asked = true }.resolve(saved)
        assertEquals(saved, r.place)
        assertEquals(PlaceSource.Saved, r.source)
        assertFalse(r.permissionGranted)
        assertFalse(asked)
    }

    @Test
    fun noFixFallsBackToSaved() = runBlocking {
        val r = resolver(true, null, null).resolve(saved)
        assertEquals(saved, r.place)
        assertEquals(PlaceSource.Saved, r.source)
        assertTrue(r.permissionGranted)
    }

    @Test
    fun nothingAvailableGivesNoPlace() = runBlocking {
        val r = resolver(false, null, null).resolve(null)
        assertNull(r.place)
        assertNull(r.source)
        assertNull(resolver(true, null, null).resolve(null).place)
    }
}
