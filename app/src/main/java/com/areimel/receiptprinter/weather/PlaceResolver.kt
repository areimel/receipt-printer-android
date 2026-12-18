package com.areimel.receiptprinter.weather

import com.areimel.receiptprinter.engine.Place

data class Coordinates(val latitude: Double, val longitude: Double)

/** Where the phone is right now, or null when no fix could be had. Must not throw. */
fun interface LocationFix {
    suspend fun current(): Coordinates?
}

/** A readable name such as "Philadelphia, PA" for a position, or null when none is available. Must not throw. */
fun interface PlaceNamer {
    suspend fun nameFor(position: Coordinates): String?
}

enum class PlaceSource { Phone, Saved }

/** The outcome of choosing a place. [place] is null when neither the phone nor settings give one. */
data class Resolution(
    val place: Place?,
    val source: PlaceSource?,
    val permissionGranted: Boolean,
)

/** Decides which place the weather slip is for: the phone's location, else the saved city, else none. */
class PlaceResolver(
    private val permissionGranted: () -> Boolean,
    private val location: LocationFix,
    private val namer: PlaceNamer,
) {
    suspend fun resolve(saved: Place?): Resolution {
        val granted = permissionGranted()
        if (granted) {
            val fix = location.current()
            if (fix != null) {
                val name = namer.nameFor(fix)?.takeIf { it.isNotBlank() } ?: FALLBACK_NAME
                return Resolution(Place(name, fix.latitude, fix.longitude), PlaceSource.Phone, true)
            }
        }
        return if (saved != null) {
            Resolution(saved, PlaceSource.Saved, granted)
        } else {
            Resolution(null, null, granted)
        }
    }

    companion object {
        const val FALLBACK_NAME = "Current location"
    }
}
