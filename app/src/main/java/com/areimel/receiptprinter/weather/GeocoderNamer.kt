package com.areimel.receiptprinter.weather

import android.content.Context
import android.location.Address
import android.location.Geocoder
import android.os.Build
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeoutOrNull
import java.util.Locale
import kotlin.coroutines.resume

/** Names a position as "City, Region" with the platform [Geocoder]; null when it is absent or fails. */
class GeocoderNamer(context: Context) : PlaceNamer {
    private val appContext = context.applicationContext

    override suspend fun nameFor(position: Coordinates): String? {
        if (!Geocoder.isPresent()) return null
        val geocoder = Geocoder(appContext, Locale.getDefault())
        val address = withTimeoutOrNull(TIMEOUT_MS) {
            try {
                if (Build.VERSION.SDK_INT >= 33) {
                    lookupAsync(geocoder, position)
                } else {
                    withContext(Dispatchers.IO) {
                        @Suppress("DEPRECATION")
                        geocoder.getFromLocation(position.latitude, position.longitude, 1)?.firstOrNull()
                    }
                }
            } catch (e: Exception) {
                if (e is kotlin.coroutines.cancellation.CancellationException) throw e
                null
            }
        }
        return address?.let(::describe)
    }

    private suspend fun lookupAsync(geocoder: Geocoder, p: Coordinates): Address? =
        suspendCancellableCoroutine { cont ->
            geocoder.getFromLocation(
                p.latitude,
                p.longitude,
                1,
                object : Geocoder.GeocodeListener {
                    override fun onGeocode(addresses: MutableList<Address>) {
                        cont.resume(addresses.firstOrNull())
                    }

                    override fun onError(errorMessage: String?) {
                        cont.resume(null)
                    }
                },
            )
        }

    private fun describe(a: Address): String? {
        val city = a.locality ?: a.subAdminArea
        val region = a.adminArea
        return when {
            city != null && region != null && city != region -> "$city, $region"
            else -> city ?: region
        }
    }

    private companion object {
        const val TIMEOUT_MS = 8_000L
    }
}
