package com.areimel.receiptprinter.photo

import com.areimel.receiptprinter.engine.PhotoOptions
import kotlin.math.abs
import kotlin.math.roundToInt

/** Pictures bigger than this are refused before the engine sees them. */
const val MAX_PICTURE_BYTES: Long = 40L * 1024 * 1024

/** Used only if the engine cannot list its dither styles. */
val FALLBACK_DITHER_MODES = listOf("atkinson", "floyd-steinberg", "ordered", "threshold")

/** The engine's dither value as a label for people. The engine's own value is what gets passed on. */
fun ditherLabel(mode: String): String = when (mode) {
    "atkinson" -> "Atkinson"
    "floyd-steinberg" -> "Floyd–Steinberg"
    "ordered" -> "Ordered"
    "threshold" -> "Threshold"
    else -> mode.replace('-', ' ').replace('_', ' ').replaceFirstChar { it.uppercase() }
}

/** A slider position as an option value: kept in -1..1, rounded to 0.01, with a small dead zone at 0. */
fun sliderToOption(position: Float): Float {
    val clamped = position.coerceIn(-1f, 1f)
    val percent = (clamped * 100f).roundToInt()
    return if (abs(percent) < 3) 0f else percent / 100f
}

/** An option value as a short label such as "+20" or "0". */
fun optionLabel(value: Float): String {
    val percent = (value * 100f).roundToInt()
    return if (percent > 0) "+$percent" else percent.toString()
}

/** Adds a quarter turn clockwise; always 0, 90, 180 or 270. */
fun nextRotation(current: Int): Int = (((current % 360) + 360) % 360 + 90) % 360

/** True when brightness or contrast was moved, so Reset has something to do. */
fun hasToneChanges(options: PhotoOptions): Boolean = options.brightness != 0f || options.contrast != 0f

fun isTooLarge(bytes: Long): Boolean = bytes > MAX_PICTURE_BYTES
