package com.areimel.receiptprinter.settings

import android.content.Context
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Arrangement.spacedBy
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun SettingsScreen(onBack: () -> Unit, modifier: Modifier = Modifier) {
    val viewModel: SettingsViewModel = viewModel()
    val state by viewModel.state.collectAsStateWithLifecycle()
    Scaffold(
        modifier = modifier,
        topBar = {
            TopAppBar(
                title = { Text("Settings") },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back")
                    }
                },
            )
        },
    ) { padding ->
        Column(
            Modifier.padding(padding).padding(horizontal = 16.dp).verticalScroll(rememberScrollState()),
            verticalArrangement = spacedBy(24.dp),
        ) {
            CitySection(state, viewModel::findCity, viewModel::removeCity)
            DarknessSection(DarknessPreset.forEnergy(state.settings.energy), viewModel::setDarkness)
            PrinterSection(state.settings.printer?.name, viewModel::forgetPrinter)
            AboutSection()
        }
    }
}

@Composable
private fun Section(title: String, content: @Composable () -> Unit) {
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Text(title, style = MaterialTheme.typography.titleMedium)
        content()
    }
}

@Composable
private fun Hint(text: String) =
    Text(text, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)

@Composable
private fun CitySection(state: SettingsUiState, onFind: (String) -> Unit, onRemove: () -> Unit) {
    var query by rememberSaveable { mutableStateOf("") }
    val city = state.settings.savedPlace
    Section("Weather city") {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Text(city?.name ?: "Not set", Modifier.weight(1f), style = MaterialTheme.typography.bodyLarge)
            if (city != null) TextButton(onClick = onRemove) { Text("Remove") }
        }
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = spacedBy(8.dp)) {
            OutlinedTextField(
                value = query,
                onValueChange = { query = it },
                modifier = Modifier.weight(1f),
                label = { Text("City name") },
                singleLine = true,
                isError = state.cityError != null,
                keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
                keyboardActions = KeyboardActions(onSearch = { onFind(query) }),
            )
            if (state.lookingUpCity) {
                CircularProgressIndicator(Modifier.size(32.dp))
            } else {
                Button(onClick = { onFind(query) }, enabled = query.isNotBlank()) { Text("Find") }
            }
        }
        state.cityError?.let { Text(it, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall) }
        Hint("Used when the phone's location is not available.")
    }
}

@Composable
private fun DarknessSection(selected: DarknessPreset, onSelect: (DarknessPreset) -> Unit) {
    Section("Print darkness") {
        SingleChoiceSegmentedButtonRow(Modifier.fillMaxWidth()) {
            DarknessPreset.entries.forEachIndexed { index, preset ->
                SegmentedButton(
                    selected = preset == selected,
                    onClick = { onSelect(preset) },
                    shape = SegmentedButtonDefaults.itemShape(index, DarknessPreset.entries.size),
                ) { Text(preset.label, maxLines = 1) }
            }
        }
        Hint("Darker prints use more battery and can smudge fine detail.")
    }
}

@Composable
private fun PrinterSection(name: String?, onForget: () -> Unit) {
    Section("Printer") {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Text(name ?: "None chosen", Modifier.weight(1f), style = MaterialTheme.typography.bodyLarge)
            if (name != null) TextButton(onClick = onForget) { Text("Forget printer") }
        }
        Hint("Choose a printer from the printer button at the top of the main screen.")
    }
}

@Composable
private fun AboutSection() {
    val context = LocalContext.current
    val version = remember { appVersion(context) }
    Section("About") {
        Text("Receipt printer $version", style = MaterialTheme.typography.bodyLarge)
        Hint(
            "Printing uses the open-source Python receipt engine. Fonts are DejaVu and Tiny5. " +
                "Weather data by Open-Meteo.",
        )
    }
}

private fun appVersion(context: Context): String = try {
    context.packageManager.getPackageInfo(context.packageName, 0).versionName.orEmpty()
} catch (e: Exception) {
    ""
}
