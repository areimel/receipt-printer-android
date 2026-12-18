package com.areimel.receiptprinter.settings

import android.content.Context
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.doublePreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.emptyPreferences
import androidx.datastore.preferences.core.intPreferencesKey
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import com.areimel.receiptprinter.engine.Place
import com.areimel.receiptprinter.printer.PrinterDevice
import java.io.IOException
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.map

// Created once per process: the delegate must live at file top level.
private val Context.settingsDataStore: DataStore<Preferences> by preferencesDataStore(name = "settings")

private object Keys {
    val printerName = stringPreferencesKey("printer_name")
    val printerAddress = stringPreferencesKey("printer_address")
    val placeName = stringPreferencesKey("place_name")
    val placeLatitude = doublePreferencesKey("place_latitude")
    val placeLongitude = doublePreferencesKey("place_longitude")
    val energy = intPreferencesKey("energy")
}

/** Preferences → settings. A printer or place exists only when all of its parts are stored. */
internal fun Preferences.toAppSettings(): AppSettings {
    val printerName = this[Keys.printerName]
    val printerAddress = this[Keys.printerAddress]
    val placeName = this[Keys.placeName]
    val latitude = this[Keys.placeLatitude]
    val longitude = this[Keys.placeLongitude]
    return AppSettings(
        printer = if (printerName != null && printerAddress != null) PrinterDevice(printerName, printerAddress) else null,
        savedPlace = if (placeName != null && latitude != null && longitude != null) Place(placeName, latitude, longitude) else null,
        energy = this[Keys.energy],
    )
}

/** Writes every key from [settings], removing the keys of anything that is null. */
internal fun androidx.datastore.preferences.core.MutablePreferences.writeAppSettings(settings: AppSettings) {
    fun <T> put(key: Preferences.Key<T>, value: T?) {
        if (value == null) remove(key) else this[key] = value
    }
    put(Keys.printerName, settings.printer?.name)
    put(Keys.printerAddress, settings.printer?.address)
    put(Keys.placeName, settings.savedPlace?.name)
    put(Keys.placeLatitude, settings.savedPlace?.latitude)
    put(Keys.placeLongitude, settings.savedPlace?.longitude)
    put(Keys.energy, settings.energy)
}

class DataStoreSettingsStore(context: Context) : SettingsStore {
    private val dataStore = context.applicationContext.settingsDataStore

    override val settings: Flow<AppSettings> = dataStore.data
        .catch { error ->
            if (error is IOException) emit(emptyPreferences()) else throw error
        }
        .map { it.toAppSettings() }

    override suspend fun update(transform: (AppSettings) -> AppSettings) {
        dataStore.edit { prefs -> prefs.writeAppSettings(transform(prefs.toAppSettings())) }
    }
}
