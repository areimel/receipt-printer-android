package com.areimel.receiptprinter.ui

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.runtime.staticCompositionLocalOf

/** Whether the printer sheet is open. AppShell owns it; [PrintPane] opens it when no printer is chosen. */
class PrinterSheetState {
    var isOpen by mutableStateOf(false)
        private set

    fun show() {
        isOpen = true
    }

    fun hide() {
        isOpen = false
    }
}

val LocalPrinterSheet = staticCompositionLocalOf { PrinterSheetState() }
