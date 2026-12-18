package com.areimel.receiptprinter.todo

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.ArrowDropDown
import androidx.compose.material.icons.filled.MoreVert
import androidx.compose.material3.Button
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Switch
import androidx.compose.material3.Tab
import androidx.compose.material3.TabRow
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.viewmodel.compose.viewModel
import com.areimel.receiptprinter.ui.PreviewState
import com.areimel.receiptprinter.ui.PrintPane

private enum class ListDialog { New, Rename, Delete }

/**
 * The To-do tab. Phones get two sub-tabs, "Edit" and "Preview & print", so the editor and the
 * tall preview each get the whole height with no nested scrolling. At 840dp wide and up the
 * two sit side by side.
 */
@Composable
fun TodoScreen(modifier: Modifier = Modifier) {
    val vm: TodoViewModel = viewModel()
    var dialog by remember { mutableStateOf<ListDialog?>(null) }
    var tab by rememberSaveable { mutableIntStateOf(0) }

    BoxWithConstraints(modifier.fillMaxSize()) {
        val wide = maxWidth >= 840.dp
        Column(Modifier.fillMaxSize()) {
            if (vm.lists.isNotEmpty()) {
                ListPicker(vm, onNew = { dialog = ListDialog.New }, onRename = { dialog = ListDialog.Rename }, onDelete = { dialog = ListDialog.Delete })
            }
            vm.notice?.let { Notice(it, onDismiss = { vm.dismissNotice() }) }
            when {
                vm.lists.isEmpty() && vm.preview is PreviewState.Empty ->
                    NoLists(onNew = { dialog = ListDialog.New })
                vm.selected == null -> Unit
                wide -> Row(Modifier.fillMaxSize()) {
                    TodoEditor(vm, Modifier.weight(1f).fillMaxHeight())
                    PrintPane(vm.preview, Modifier.weight(1f).fillMaxHeight().padding(12.dp)) { IncludeDoneRow(vm) }
                }
                else -> {
                    TabRow(selectedTabIndex = tab) {
                        Tab(selected = tab == 0, onClick = { tab = 0 }, text = { Text("Edit") })
                        Tab(selected = tab == 1, onClick = { tab = 1 }, text = { Text("Preview & print") })
                    }
                    if (tab == 0) {
                        TodoEditor(vm, Modifier.fillMaxSize())
                    } else {
                        PrintPane(vm.preview, Modifier.fillMaxSize().padding(12.dp)) { IncludeDoneRow(vm) }
                    }
                }
            }
        }
    }

    when (dialog) {
        ListDialog.New -> TextEntryDialog(
            title = "New list", label = "List name", initial = "", confirmLabel = "Create",
            onConfirm = { name, done -> vm.createList(name, done) },
            onDismiss = { dialog = null },
        )
        ListDialog.Rename -> TextEntryDialog(
            title = "Rename list", label = "List name", initial = vm.selected.orEmpty(), confirmLabel = "Rename",
            onConfirm = { name, done -> vm.renameSelected(name, done) },
            onDismiss = { dialog = null },
        )
        ListDialog.Delete -> ConfirmDeleteDialog(
            listName = vm.selected.orEmpty(),
            onConfirm = {
                vm.deleteSelected()
                dialog = null
            },
            onDismiss = { dialog = null },
        )
        null -> Unit
    }
}

@Composable
private fun IncludeDoneRow(vm: TodoViewModel) {
    Row(Modifier.fillMaxWidth().padding(vertical = 4.dp), verticalAlignment = Alignment.CenterVertically) {
        Text("Include finished tasks", Modifier.weight(1f), style = MaterialTheme.typography.bodyLarge)
        Switch(checked = vm.includeDone, onCheckedChange = { vm.onIncludeDoneChange(it) })
    }
}

@Composable
private fun ListPicker(vm: TodoViewModel, onNew: () -> Unit, onRename: () -> Unit, onDelete: () -> Unit) {
    var pickerOpen by remember { mutableStateOf(false) }
    var moreOpen by remember { mutableStateOf(false) }
    Row(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 8.dp), verticalAlignment = Alignment.CenterVertically) {
        Column(Modifier.weight(1f)) {
            OutlinedButton(onClick = { pickerOpen = true }, modifier = Modifier.fillMaxWidth()) {
                Text(vm.selected ?: "Pick a list", Modifier.weight(1f))
                Icon(Icons.Filled.ArrowDropDown, contentDescription = "Choose a list")
            }
            DropdownMenu(expanded = pickerOpen, onDismissRequest = { pickerOpen = false }) {
                vm.lists.forEach { name ->
                    DropdownMenuItem(text = { Text(name) }, onClick = {
                        pickerOpen = false
                        vm.selectList(name)
                    })
                }
                HorizontalDivider()
                DropdownMenuItem(text = { Text("New list") }, onClick = {
                    pickerOpen = false
                    onNew()
                })
            }
        }
        Column {
            IconButton(onClick = { moreOpen = true }) {
                Icon(Icons.Filled.MoreVert, contentDescription = "List actions")
            }
            DropdownMenu(expanded = moreOpen, onDismissRequest = { moreOpen = false }) {
                DropdownMenuItem(text = { Text("Rename") }, enabled = vm.selected != null, onClick = {
                    moreOpen = false
                    onRename()
                })
                DropdownMenuItem(text = { Text("Delete") }, enabled = vm.selected != null, onClick = {
                    moreOpen = false
                    onDelete()
                })
            }
        }
    }
}

@Composable
private fun Notice(message: String, onDismiss: () -> Unit) {
    Row(Modifier.fillMaxWidth().padding(horizontal = 16.dp), verticalAlignment = Alignment.CenterVertically) {
        Text(message, Modifier.weight(1f), color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodyMedium)
        TextButton(onClick = onDismiss) { Text("Dismiss") }
    }
}

@Composable
private fun NoLists(onNew: () -> Unit) {
    Column(
        Modifier.fillMaxSize().padding(24.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) {
        Text("You have no lists yet. Make one to start.", style = MaterialTheme.typography.bodyLarge)
        Button(onClick = onNew, modifier = Modifier.padding(top = 16.dp)) { Text("New list") }
    }
}
