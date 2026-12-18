package com.areimel.receiptprinter.ui

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontFamily

// Warm thermal paper and near-black ink, with one teal accent. No dynamic colour.
private val Paper = Color(0xFFF6F1E4)
private val PaperRaised = Color(0xFFFBF8EF)
private val PaperDim = Color(0xFFEAE3D1)
private val Ink = Color(0xFF1C1A16)
private val InkSoft = Color(0xFF5B564B)
private val Rule = Color(0xFFC9C1AC)
private val Accent = Color(0xFF1F6F5C)

private val Charcoal = Color(0xFF1B1A18)
private val CharcoalRaised = Color(0xFF2A2825)
private val CharcoalHigh = Color(0xFF34312D)
private val Chalk = Color(0xFFEDE7D6)
private val ChalkSoft = Color(0xFFB4AE9F)
private val RuleDark = Color(0xFF5A564E)
private val AccentDark = Color(0xFF7DCBB0)

private val LightColors = lightColorScheme(
    primary = Accent,
    onPrimary = Color.White,
    primaryContainer = Color(0xFFCDE8DE),
    onPrimaryContainer = Color(0xFF0B3A2F),
    secondary = InkSoft,
    onSecondary = Color.White,
    secondaryContainer = PaperDim,
    onSecondaryContainer = Ink,
    tertiary = Accent,
    onTertiary = Color.White,
    background = Paper,
    onBackground = Ink,
    surface = Paper,
    onSurface = Ink,
    surfaceVariant = PaperDim,
    onSurfaceVariant = InkSoft,
    surfaceTint = Accent,
    outline = Color(0xFF8A8372),
    outlineVariant = Rule,
    error = Color(0xFFB3261E),
    onError = Color.White,
    errorContainer = Color(0xFFF9DEDA),
    onErrorContainer = Color(0xFF410E0B),
    surfaceContainerLowest = PaperRaised,
    surfaceContainerLow = PaperRaised,
    surfaceContainer = Color(0xFFF1EBDB),
    surfaceContainerHigh = PaperDim,
    surfaceContainerHighest = Color(0xFFE2DAC5),
)

private val DarkColors = darkColorScheme(
    primary = AccentDark,
    onPrimary = Color(0xFF05382B),
    primaryContainer = Color(0xFF1F4F42),
    onPrimaryContainer = Color(0xFFCDE8DE),
    secondary = ChalkSoft,
    onSecondary = Charcoal,
    secondaryContainer = CharcoalHigh,
    onSecondaryContainer = Chalk,
    tertiary = AccentDark,
    onTertiary = Color(0xFF05382B),
    background = Charcoal,
    onBackground = Chalk,
    surface = Charcoal,
    onSurface = Chalk,
    surfaceVariant = CharcoalHigh,
    onSurfaceVariant = ChalkSoft,
    surfaceTint = AccentDark,
    outline = Color(0xFF8D887B),
    outlineVariant = RuleDark,
    error = Color(0xFFF2B8B5),
    onError = Color(0xFF601410),
    errorContainer = Color(0xFF8C1D18),
    onErrorContainer = Color(0xFFF9DEDA),
    surfaceContainerLowest = Color(0xFF151412),
    surfaceContainerLow = Color(0xFF211F1D),
    surfaceContainer = CharcoalRaised,
    surfaceContainerHigh = CharcoalHigh,
    surfaceContainerHighest = Color(0xFF3F3B36),
)

private val Mono = FontFamily.Monospace

/** Receipt-style type: monospace for headings and labels, the default sans for reading text. */
private val ReceiptTypography: Typography = Typography().let { t ->
    t.copy(
        displayLarge = t.displayLarge.copy(fontFamily = Mono),
        displayMedium = t.displayMedium.copy(fontFamily = Mono),
        displaySmall = t.displaySmall.copy(fontFamily = Mono),
        headlineLarge = t.headlineLarge.copy(fontFamily = Mono),
        headlineMedium = t.headlineMedium.copy(fontFamily = Mono),
        headlineSmall = t.headlineSmall.copy(fontFamily = Mono),
        titleLarge = t.titleLarge.copy(fontFamily = Mono),
        titleMedium = t.titleMedium.copy(fontFamily = Mono),
        titleSmall = t.titleSmall.copy(fontFamily = Mono),
        labelLarge = t.labelLarge.copy(fontFamily = Mono),
        labelMedium = t.labelMedium.copy(fontFamily = Mono),
        labelSmall = t.labelSmall.copy(fontFamily = Mono),
    )
}

@Composable
fun ReceiptPrinterTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = if (isSystemInDarkTheme()) DarkColors else LightColors,
        typography = ReceiptTypography,
        content = content,
    )
}
