package com.areimel.receiptprinter.settings

import kotlin.math.abs

/**
 * Print darkness choices. [energy] is the printhead energy sent to the printer;
 * null means "leave it to the engine", whose default is 24000. The parser accepts 0..65535.
 */
enum class DarknessPreset(val label: String, val energy: Int?) {
    Light("Light", 16000),
    Normal("Normal", null),
    Dark("Dark", 32000),
    Darkest("Darkest", 40000),
    ;

    companion object {
        /** The engine's own default energy, used here only to place Normal between the others. */
        const val ENGINE_DEFAULT_ENERGY = 24000

        fun forEnergy(energy: Int?): DarknessPreset {
            if (energy == null) return Normal
            return entries.minBy { abs((it.energy ?: ENGINE_DEFAULT_ENERGY) - energy) }
        }
    }
}
