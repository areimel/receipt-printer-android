package com.areimel.receiptprinter.weather

import android.Manifest
import android.app.Application
import android.content.pm.PackageManager
import androidx.core.content.ContextCompat
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.areimel.receiptprinter.ReceiptApp
import com.areimel.receiptprinter.engine.EngineException
import com.areimel.receiptprinter.engine.Place
import com.areimel.receiptprinter.ui.PreviewState
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class WeatherUiState(
    val preview: PreviewState = PreviewState.Loading,
    /** For example "Philadelphia, PA · phone location"; null until a place is known. */
    val placeLabel: String? = null,
    val source: PlaceSource? = null,
    /** True when the location permission has not been granted (so "Use my location" is offered). */
    val locationPermissionMissing: Boolean = false,
)

class WeatherViewModel(app: Application) : AndroidViewModel(app) {
    private val container = getApplication<ReceiptApp>().container
    private val resolver = PlaceResolver(
        permissionGranted = {
            ContextCompat.checkSelfPermission(app, Manifest.permission.ACCESS_COARSE_LOCATION) ==
                PackageManager.PERMISSION_GRANTED
        },
        location = LocationSource(app),
        namer = GeocoderNamer(app),
    )

    private val trigger = MutableStateFlow(0)
    private val _state = MutableStateFlow(WeatherUiState())
    val state: StateFlow<WeatherUiState> = _state.asStateFlow()

    init {
        // Runs once at start, then only when the saved city or energy changes, or [trigger] ticks.
        // collectLatest cancels the previous load when a new one starts.
        viewModelScope.launch {
            val settingsKey = container.settings.settings.map { it.savedPlace to it.energy }.distinctUntilChanged()
            combine(settingsKey, trigger) { key, _ -> key }
                .collectLatest { (saved, energy) -> load(saved, energy) }
        }
    }

    fun refresh() {
        trigger.update { it + 1 }
    }

    /** Call after the permission dialog closes; loads again with the new permission state. */
    fun onPermissionResult() = refresh()

    private suspend fun load(saved: Place?, energy: Int?) {
        _state.update { it.copy(preview = PreviewState.Loading) }
        val resolution = resolver.resolve(saved)
        val place = resolution.place
        _state.update {
            it.copy(
                placeLabel = place?.let { p -> "${p.name} · ${if (resolution.source == PlaceSource.Phone) "phone location" else "saved city"}" },
                source = resolution.source,
                locationPermissionMissing = !resolution.permissionGranted,
            )
        }
        if (place == null) {
            _state.update { it.copy(preview = PreviewState.Empty(if (resolution.permissionGranted) NO_FIX_MESSAGE else NO_PLACE_MESSAGE)) }
            return
        }
        val preview = try {
            val markdown = container.engine.weatherMarkdown(place)
            PreviewState.Ready(container.engine.renderMarkdown(markdown, energy = energy))
        } catch (e: EngineException) {
            PreviewState.Failed(e.message ?: "Could not get the weather. Try again.")
        }
        _state.update { it.copy(preview = preview) }
    }

    private companion object {
        const val NO_PLACE_MESSAGE = "Allow location or set a city in Settings to see the weather."
        const val NO_FIX_MESSAGE = "The phone has no location yet. Try again in a moment, or set a city in Settings."
    }
}
