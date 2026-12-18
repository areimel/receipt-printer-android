package com.areimel.receiptprinter.settings

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.areimel.receiptprinter.ReceiptApp
import com.areimel.receiptprinter.engine.EngineException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class SettingsUiState(
    val settings: AppSettings = AppSettings(),
    val lookingUpCity: Boolean = false,
    val cityError: String? = null,
)

class SettingsViewModel(app: Application) : AndroidViewModel(app) {
    private val container = getApplication<ReceiptApp>().container
    private val engine = container.engine
    private val store = container.settings

    private val lookup = MutableStateFlow(false to (null as String?))

    val state: StateFlow<SettingsUiState> = combine(store.settings, lookup) { settings, (busy, error) ->
        SettingsUiState(settings, busy, error)
    }.stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), SettingsUiState())

    fun findCity(name: String) {
        val query = name.trim()
        if (query.isEmpty() || lookup.value.first) return
        lookup.value = true to null
        viewModelScope.launch {
            try {
                val place = engine.findPlace(query)
                store.update { it.copy(savedPlace = place) }
                lookup.value = false to null
            } catch (e: EngineException) {
                lookup.value = false to (e.message ?: "Could not find that city.")
            }
        }
    }

    fun removeCity() {
        lookup.update { false to null }
        viewModelScope.launch { store.update { it.copy(savedPlace = null) } }
    }

    fun setDarkness(preset: DarknessPreset) {
        viewModelScope.launch { store.update { it.copy(energy = preset.energy) } }
    }

    fun forgetPrinter() {
        viewModelScope.launch { store.update { it.copy(printer = null) } }
    }
}
