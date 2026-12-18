package com.areimel.receiptprinter.ui

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Checklist
import androidx.compose.material.icons.filled.Image
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material.icons.filled.WbSunny
import androidx.compose.material3.AssistChip
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.NavigationRail
import androidx.compose.material3.NavigationRailItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.saveable.rememberSaveableStateHolder
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.areimel.receiptprinter.photo.PhotoScreen
import com.areimel.receiptprinter.printer.PrintState
import com.areimel.receiptprinter.settings.AppSettings
import com.areimel.receiptprinter.settings.SettingsScreen
import com.areimel.receiptprinter.todo.TodoScreen
import com.areimel.receiptprinter.weather.WeatherScreen

private enum class Tab(val label: String, val icon: ImageVector) {
    Weather("Weather", Icons.Filled.WbSunny),
    Todo("To-do", Icons.Filled.Checklist),
    Photo("Photo", Icons.Filled.Image),
}

/** Top bar, the three tabs (bottom bar, or a side rail from 600 dp), Settings and the printer sheet. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AppShell() {
    val container = LocalAppContainer.current
    var tab by rememberSaveable { mutableStateOf(Tab.Weather) }
    var settingsOpen by rememberSaveable { mutableStateOf(false) }
    val sheet = remember { PrinterSheetState() }
    val tabState = rememberSaveableStateHolder()
    val wide = LocalConfiguration.current.screenWidthDp >= 600

    // A picture shared from another app: show it in the Photo tab.
    LaunchedEffect(container) {
        container.incomingImage.collect { uri ->
            if (uri != null) {
                settingsOpen = false
                tab = Tab.Photo
            }
        }
    }

    CompositionLocalProvider(LocalPrinterSheet provides sheet) {
        if (settingsOpen) {
            BackHandler { settingsOpen = false }
            Surface(Modifier.fillMaxSize(), color = MaterialTheme.colorScheme.background) {
                SettingsScreen(onBack = { settingsOpen = false }, modifier = Modifier.fillMaxSize())
            }
        } else {
            Scaffold(
                topBar = {
                    TopAppBar(
                        title = { Text("Receipt Printer", maxLines = 1, overflow = TextOverflow.Ellipsis) },
                        actions = {
                            PrinterChip(onClick = sheet::show)
                            IconButton(onClick = { settingsOpen = true }) {
                                Icon(Icons.Filled.Settings, contentDescription = "Settings")
                            }
                        },
                    )
                },
                bottomBar = {
                    if (!wide) {
                        NavigationBar {
                            Tab.entries.forEach { t ->
                                NavigationBarItem(
                                    selected = t == tab,
                                    onClick = { tab = t },
                                    icon = { Icon(t.icon, contentDescription = null) },
                                    label = { Text(t.label) },
                                )
                            }
                        }
                    }
                },
            ) { padding ->
                Row(Modifier.fillMaxSize().padding(padding)) {
                    if (wide) {
                        NavigationRail(windowInsets = WindowInsets(0, 0, 0, 0)) {
                            Tab.entries.forEach { t ->
                                NavigationRailItem(
                                    selected = t == tab,
                                    onClick = { tab = t },
                                    icon = { Icon(t.icon, contentDescription = null) },
                                    label = { Text(t.label) },
                                )
                            }
                        }
                    }
                    Box(Modifier.weight(1f).fillMaxSize()) {
                        tabState.SaveableStateProvider(tab.name) {
                            when (tab) {
                                Tab.Weather -> WeatherScreen(Modifier.fillMaxSize())
                                Tab.Todo -> TodoScreen(Modifier.fillMaxSize())
                                Tab.Photo -> PhotoScreen(Modifier.fillMaxSize())
                            }
                        }
                    }
                }
            }
        }
        if (sheet.isOpen) PrinterSheet(onDismiss = sheet::hide)
    }
}

/** The chosen printer's name (or "No printer") with a status dot; opens the printer sheet. */
@Composable
private fun PrinterChip(onClick: () -> Unit) {
    val container = LocalAppContainer.current
    val settings by container.settings.settings.collectAsStateWithLifecycle(initialValue = AppSettings())
    val job by container.printController.state.collectAsStateWithLifecycle()
    val printer = settings.printer
    val dot = when {
        printer == null -> MaterialTheme.colorScheme.outline
        job is PrintState.Failed -> MaterialTheme.colorScheme.error
        else -> MaterialTheme.colorScheme.primary
    }
    val name = printer?.name ?: "No printer"
    AssistChip(
        onClick = onClick,
        label = { Text(name, maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.widthIn(max = 140.dp)) },
        leadingIcon = { StatusDot(dot) },
        modifier = Modifier.padding(end = 4.dp),
    )
}

@Composable
private fun StatusDot(color: Color) {
    Box(Modifier.size(10.dp).background(color, CircleShape))
}
