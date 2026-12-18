package com.areimel.receiptprinter

import android.content.Context
import android.net.Uri
import com.areimel.receiptprinter.engine.ChaquopyReceiptEngine
import com.areimel.receiptprinter.engine.ReceiptEngine
import com.areimel.receiptprinter.printer.DemoLink
import com.areimel.receiptprinter.printer.PrintController
import com.areimel.receiptprinter.printer.PrinterDevice
import com.areimel.receiptprinter.printer.PrinterLink
import com.areimel.receiptprinter.printer.PrinterScanner
import com.areimel.receiptprinter.printer.ble.BleScanner
import com.areimel.receiptprinter.printer.ble.X6hBleLink
import com.areimel.receiptprinter.settings.DataStoreSettingsStore
import com.areimel.receiptprinter.settings.SettingsStore
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.MutableStateFlow

/** The app's long-lived objects, built once in [ReceiptApp]. */
class AppContainer(context: Context) {
    private val appContext = context.applicationContext
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)

    val engine: ReceiptEngine = ChaquopyReceiptEngine()
    val settings: SettingsStore = DataStoreSettingsStore(appContext)
    val scanner: PrinterScanner = BleScanner(appContext)
    val printController = PrintController(scope, ::linkFor)

    /** A picture another app shared to this one; the Photo tab takes it and sets this back to null. */
    val incomingImage = MutableStateFlow<Uri?>(null)

    private suspend fun linkFor(device: PrinterDevice): PrinterLink =
        if (device.isDemo) DemoLink() else X6hBleLink(appContext, device, engine.protocolConstants())
}
