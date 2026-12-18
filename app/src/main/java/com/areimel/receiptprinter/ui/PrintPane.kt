package com.areimel.receiptprinter.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.areimel.receiptprinter.printer.PrintState
import com.areimel.receiptprinter.settings.AppSettings
import kotlinx.coroutines.delay

private const val DONE_SHOWN_MS = 2500L

/**
 * The one preview-and-print component every feature uses: the exact print, the feature's
 * [controls], then the Print bar. Side by side from 600 dp wide.
 *
 * [controls] sit in a column that scrolls when it is tall, so do not use weights inside it.
 */
@Composable
fun PrintPane(
    preview: PreviewState,
    modifier: Modifier = Modifier,
    controls: @Composable ColumnScope.() -> Unit = {},
) {
    val container = LocalAppContainer.current
    val sheet = LocalPrinterSheet.current
    val settings by container.settings.settings.collectAsStateWithLifecycle(initialValue = AppSettings())
    val job by container.printController.state.collectAsStateWithLifecycle()

    KeepScreenOn(job.isBusy)
    LaunchedEffect(job) {
        if (job == PrintState.Done) {
            delay(DONE_SHOWN_MS)
            container.printController.acknowledge()
        }
    }

    val ready = preview as? PreviewState.Ready
    val bar: @Composable () -> Unit = {
        PrintBar(
            canPrint = ready != null,
            state = job,
            onPrint = {
                val device = settings.printer
                if (ready != null) {
                    if (device == null) sheet.show() else container.printController.print(ready.print, device)
                }
            },
            onCancel = container.printController::cancel,
            onDismiss = container.printController::acknowledge,
        )
    }

    BoxWithConstraints(modifier.fillMaxSize()) {
        if (maxWidth >= 600.dp) {
            Row(Modifier.fillMaxSize()) {
                PreviewArea(preview, Modifier.weight(1f))
                Column(Modifier.weight(1f).fillMaxSize()) {
                    Column(
                        Modifier
                            .weight(1f, fill = false)
                            .verticalScroll(rememberScrollState())
                            .padding(horizontal = 16.dp, vertical = 16.dp),
                        verticalArrangement = Arrangement.spacedBy(12.dp),
                        content = controls,
                    )
                    bar()
                }
            }
        } else {
            Column(Modifier.fillMaxSize()) {
                PreviewArea(preview, Modifier.weight(1f))
                Column(
                    Modifier
                        .fillMaxWidth()
                        .heightIn(max = 300.dp)
                        .verticalScroll(rememberScrollState())
                        .padding(horizontal = 16.dp),
                    verticalArrangement = Arrangement.spacedBy(12.dp),
                    content = controls,
                )
                bar()
            }
        }
    }
}

/** Keeps the screen on while a print is running; printing stops if the phone sleeps. */
@Composable
private fun KeepScreenOn(on: Boolean) {
    val view = LocalView.current
    DisposableEffect(view, on) {
        view.keepScreenOn = on
        onDispose { view.keepScreenOn = false }
    }
}
