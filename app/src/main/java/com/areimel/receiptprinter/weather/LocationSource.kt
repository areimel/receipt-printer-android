package com.areimel.receiptprinter.weather

import android.annotation.SuppressLint
import android.content.Context
import android.location.Location
import android.location.LocationListener
import android.location.LocationManager
import android.os.Build
import android.os.Bundle
import android.os.CancellationSignal
import android.os.Looper
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withTimeoutOrNull
import java.util.concurrent.Executor
import java.util.function.Consumer
import kotlin.coroutines.resume

/** The phone's position from the platform [LocationManager] (no Google Play Services). */
@SuppressLint("MissingPermission") // The caller checks ACCESS_COARSE_LOCATION; SecurityException is caught anyway.
class LocationSource(context: Context) : LocationFix {
    private val manager = context.applicationContext.getSystemService(Context.LOCATION_SERVICE) as? LocationManager

    override suspend fun current(): Coordinates? {
        val lm = manager ?: return null
        val provider = PROVIDERS.firstOrNull { safe { lm.isProviderEnabled(it) } == true }
        val fresh = if (provider == null) null else withTimeoutOrNull(TIMEOUT_MS) { fresh(lm, provider) }
        val location = fresh ?: lastKnown(lm)
        return location?.let { Coordinates(it.latitude, it.longitude) }
    }

    private suspend fun fresh(lm: LocationManager, provider: String): Location? =
        suspendCancellableCoroutine { cont ->
            try {
                if (Build.VERSION.SDK_INT >= 30) {
                    val signal = CancellationSignal()
                    cont.invokeOnCancellation { signal.cancel() }
                    lm.getCurrentLocation(provider, signal, Executor { it.run() }, Consumer<Location?> { cont.resume(it) })
                } else {
                    val listener = object : LocationListener {
                        override fun onLocationChanged(location: Location) {
                            cont.resume(location)
                        }

                        @Deprecated("Required on old API levels")
                        override fun onStatusChanged(provider: String?, status: Int, extras: Bundle?) {}
                        override fun onProviderEnabled(provider: String) {}
                        override fun onProviderDisabled(provider: String) {}
                    }
                    cont.invokeOnCancellation { lm.removeUpdates(listener) }
                    @Suppress("DEPRECATION")
                    lm.requestSingleUpdate(provider, listener, Looper.getMainLooper())
                }
            } catch (e: RuntimeException) { // SecurityException, IllegalArgumentException
                cont.resume(null)
            }
        }

    private fun lastKnown(lm: LocationManager): Location? =
        PROVIDERS.mapNotNull { p -> safe { lm.getLastKnownLocation(p) } }.maxByOrNull { it.time }

    private inline fun <T> safe(block: () -> T): T? =
        try {
            block()
        } catch (e: RuntimeException) {
            null
        }

    private companion object {
        const val TIMEOUT_MS = 10_000L

        /** Best first. "fused" exists on API 31+. GPS needs fine permission, so it is only a last try. */
        val PROVIDERS = listOf("fused", LocationManager.NETWORK_PROVIDER, LocationManager.GPS_PROVIDER)
    }
}
