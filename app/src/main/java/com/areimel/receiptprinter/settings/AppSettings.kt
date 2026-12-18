package com.areimel.receiptprinter.settings

import com.areimel.receiptprinter.engine.Place
import com.areimel.receiptprinter.printer.PrinterDevice
import kotlinx.coroutines.flow.Flow

data class AppSettings(
    /** The printer to print on; null until one is picked. */
    val printer: PrinterDevice? = null,
    /** Weather falls back to this city when the phone's location is not available. */
    val savedPlace: Place? = null,
    /** Printhead energy (print darkness); null means the engine default. */
    val energy: Int? = null,
)

interface SettingsStore {
    val settings: Flow<AppSettings>

    suspend fun update(transform: (AppSettings) -> AppSettings)
}
