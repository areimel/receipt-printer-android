package com.areimel.receiptprinter.todo

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TextField
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/** The editing half of the To-do tab: the checklist, or the raw Markdown when "Edit as text" is on. */
@Composable
internal fun TodoEditor(vm: TodoViewModel, modifier: Modifier = Modifier) {
    Column(modifier) {
        Row(
            Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 4.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text("Edit as text", Modifier.weight(1f), style = MaterialTheme.typography.bodyLarge)
            Switch(checked = vm.rawMode, onCheckedChange = { vm.onRawModeChange(it) })
        }
        when {
            !vm.ready -> Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                if (vm.notice == null) CircularProgressIndicator()
            }
            vm.rawMode -> RawEditor(vm)
            else -> Checklist(vm)
        }
    }
}

@Composable
private fun RawEditor(vm: TodoViewModel) {
    TextField(
        value = vm.document.toText(),
        onValueChange = { vm.onRawTextChange(it) },
        modifier = Modifier.fillMaxSize().padding(horizontal = 16.dp, vertical = 8.dp),
        textStyle = TextStyle(fontFamily = FontFamily.Monospace, fontSize = 14.sp),
    )
}

@Composable
private fun Checklist(vm: TodoViewModel) {
    val sections = vm.document.sections
    var editing by remember { mutableStateOf<TodoTask?>(null) }
    var addingSection by remember { mutableStateOf(false) }

    LazyColumn(
        Modifier.fillMaxSize(),
        contentPadding = PaddingValues(horizontal = 16.dp, vertical = 8.dp),
    ) {
        if (sections.isEmpty()) {
            item(key = "add-top") { AddTaskField(onAdd = { vm.addTask(it) }) }
        }
        sections.forEachIndexed { index, section ->
            item(key = "section-$index") {
                Text(
                    text = section.name.ifEmpty { "Tasks" },
                    style = MaterialTheme.typography.titleMedium,
                    modifier = Modifier.padding(top = 16.dp, bottom = 4.dp),
                )
            }
            items(section.tasks, key = { "task-${it.line}" }) { task ->
                TaskRow(
                    task = task,
                    onToggle = { vm.toggle(task.line) },
                    onEdit = { editing = task },
                    onDelete = { vm.deleteTask(task.line) },
                )
            }
            item(key = "add-$index") { AddTaskField(onAdd = { vm.addTask(it, index) }) }
        }
        item(key = "add-section") {
            TextButton(onClick = { addingSection = true }, modifier = Modifier.padding(top = 8.dp)) {
                Icon(Icons.Filled.Add, contentDescription = null)
                Text("Add section", Modifier.padding(start = 8.dp))
            }
        }
    }

    editing?.let { task ->
        TextEntryDialog(
            title = "Edit task",
            label = "Task",
            initial = task.text,
            confirmLabel = "Save",
            onConfirm = { text, done ->
                vm.editTask(task.line, text)
                done(null)
            },
            onDismiss = { editing = null },
        )
    }
    if (addingSection) {
        TextEntryDialog(
            title = "Add section",
            label = "Section name",
            initial = "",
            confirmLabel = "Add",
            onConfirm = { text, done ->
                vm.addSection(text)
                done(null)
            },
            onDismiss = { addingSection = false },
        )
    }
}

@Composable
private fun TaskRow(task: TodoTask, onToggle: () -> Unit, onEdit: () -> Unit, onDelete: () -> Unit) {
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        Checkbox(checked = task.done, onCheckedChange = { onToggle() })
        Text(
            text = task.text,
            style = MaterialTheme.typography.bodyLarge,
            color = if (task.done) MaterialTheme.colorScheme.onSurfaceVariant else MaterialTheme.colorScheme.onSurface,
            textDecoration = if (task.done) TextDecoration.LineThrough else null,
            modifier = Modifier.weight(1f).clickable(onClick = onEdit).padding(vertical = 12.dp),
        )
        IconButton(onClick = onDelete) {
            Icon(Icons.Filled.Delete, contentDescription = "Delete task")
        }
    }
}

@Composable
private fun AddTaskField(onAdd: (String) -> Unit) {
    var text by remember { mutableStateOf("") }
    fun submit() {
        if (text.isNotBlank()) {
            onAdd(text)
            text = ""
        }
    }
    OutlinedTextField(
        value = text,
        onValueChange = { text = it },
        placeholder = { Text("Add task") },
        singleLine = true,
        keyboardOptions = KeyboardOptions(imeAction = ImeAction.Done),
        keyboardActions = KeyboardActions(onDone = { submit() }),
        trailingIcon = {
            IconButton(onClick = { submit() }, enabled = text.isNotBlank()) {
                Icon(Icons.Filled.Add, contentDescription = "Add task")
            }
        },
        modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp),
    )
}
