package com.areimel.receiptprinter.ui

import androidx.compose.runtime.ProvidableCompositionLocal
import androidx.compose.runtime.staticCompositionLocalOf
import com.areimel.receiptprinter.AppContainer

/** The app's long-lived objects; provided once in MainActivity. */
val LocalAppContainer: ProvidableCompositionLocal<AppContainer> =
    staticCompositionLocalOf { error("LocalAppContainer is not provided") }
