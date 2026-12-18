package com.areimel.receiptprinter.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import com.areimel.receiptprinter.printer.PrintState

/** One plain line for where the print job is, or null when there is nothing to say. */
internal fun describePrintState(state: PrintState): String? = when (state) {
    PrintState.Idle -> null
    PrintState.Connecting -> "Connecting…"
    is PrintState.Printing -> "Printing ${(state.progress * 100).toInt().coerceIn(0, 100)}%"
    PrintState.Done -> "Printed."
    PrintState.Cancelled -> "Cancelled."
    is PrintState.Failed -> state.message
}

/** The Print button, with the job's progress, Cancel, or its result. */
@Composable
internal fun PrintBar(
    canPrint: Boolean,
    state: PrintState,
    onPrint: () -> Unit,
    onCancel: () -> Unit,
    onDismiss: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Column(modifier.fillMaxWidth().padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        val status = describePrintState(state)
        if (status != null) {
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                Text(
                    text = status,
                    style = MaterialTheme.typography.labelLarge,
                    color = if (state is PrintState.Failed) MaterialTheme.colorScheme.error
                    else MaterialTheme.colorScheme.onSurface,
                    modifier = Modifier
                        .weight(1f)
                        .semantics { liveRegion = LiveRegionMode.Polite },
                )
                if (!state.isBusy) {
                    TextButton(onClick = onDismiss, modifier = Modifier.heightIn(min = 48.dp)) { Text("Dismiss") }
                }
            }
        }
        when (state) {
            PrintState.Connecting -> LinearProgressIndicator(Modifier.fillMaxWidth())
            is PrintState.Printing -> LinearProgressIndicator(
                progress = { state.progress.coerceIn(0f, 1f) },
                modifier = Modifier.fillMaxWidth(),
            )
            else -> Unit
        }
        if (state.isBusy) {
            OutlinedButton(onClick = onCancel, modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)) {
                Text("Cancel")
            }
        } else {
            Button(
                onClick = onPrint,
                enabled = canPrint,
                modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp),
            ) { Text("Print") }
        }
    }
}
