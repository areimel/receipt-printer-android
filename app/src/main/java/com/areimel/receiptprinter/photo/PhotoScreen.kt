package com.areimel.receiptprinter.photo

import android.content.pm.PackageManager
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material3.Button
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Slider
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.areimel.receiptprinter.ui.PrintPane

@Composable
fun PhotoScreen(modifier: Modifier = Modifier) {
    val vm: PhotoViewModel = viewModel()
    val preview by vm.preview.collectAsStateWithLifecycle()
    val options by vm.options.collectAsStateWithLifecycle()
    val modes by vm.ditherModes.collectAsStateWithLifecycle()
    val context = LocalContext.current
    val hasCamera = remember(context) {
        context.packageManager.hasSystemFeature(PackageManager.FEATURE_CAMERA_ANY)
    }

    val picker = rememberLauncherForActivityResult(ActivityResultContracts.PickVisualMedia()) { uri ->
        if (uri != null) vm.loadPicture(uri)
    }
    val camera = rememberLauncherForActivityResult(ActivityResultContracts.TakePicture()) { taken ->
        vm.cameraFinished(taken)
    }

    PrintPane(preview = preview, modifier = modifier) {
        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.fillMaxWidth()) {
            Button(onClick = {
                picker.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly))
            }) { Text("Choose picture") }
            if (hasCamera) {
                OutlinedButton(onClick = {
                    try {
                        camera.launch(vm.newCameraUri())
                    } catch (e: Exception) {
                        vm.cameraFinished(false)
                        vm.reportProblem("The camera can't be opened.")
                    }
                }) { Text("Take photo") }
            }
            OutlinedButton(onClick = vm::rotate) { Text("Rotate") }
        }
        ToneSlider("Brightness", options.brightness, vm::setBrightness)
        ToneSlider("Contrast", options.contrast, vm::setContrast)
        TextButton(onClick = vm::resetTone, enabled = hasToneChanges(options)) { Text("Reset brightness and contrast") }
        DitherChips(modes, options.dither, vm::setDither)
    }
}

@Composable
private fun ColumnScope.ToneSlider(label: String, value: Float, onChange: (Float) -> Unit) {
    Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.fillMaxWidth()) {
        Text(label, style = MaterialTheme.typography.labelLarge, modifier = Modifier.weight(1f))
        Text(optionLabel(value), style = MaterialTheme.typography.labelLarge)
    }
    Slider(value = value, onValueChange = onChange, valueRange = -1f..1f)
}

@Composable
private fun ColumnScope.DitherChips(modes: List<String>, selected: String, onSelect: (String) -> Unit) {
    Text("Dither style", style = MaterialTheme.typography.labelLarge)
    Row(
        horizontalArrangement = Arrangement.spacedBy(8.dp),
        modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
    ) {
        for (mode in modes) {
            FilterChip(
                selected = mode == selected,
                onClick = { onSelect(mode) },
                label = { Text(ditherLabel(mode)) },
            )
        }
    }
}
