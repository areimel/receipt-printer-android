package com.areimel.receiptprinter.ui

import com.areimel.receiptprinter.engine.RenderedPrint

/** What a feature has to show in the shared [PrintPane]. */
sealed interface PreviewState {
    /** Nothing to print yet; [message] says what to do. */
    data class Empty(val message: String) : PreviewState
    data object Loading : PreviewState
    data class Ready(val print: RenderedPrint) : PreviewState
    data class Failed(val message: String) : PreviewState
}
