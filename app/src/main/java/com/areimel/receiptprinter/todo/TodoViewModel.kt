package com.areimel.receiptprinter.todo

import android.app.Application
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.areimel.receiptprinter.ReceiptApp
import com.areimel.receiptprinter.engine.EngineException
import com.areimel.receiptprinter.ui.PreviewState
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.File

/**
 * State and actions of the To-do tab. Every change to the open list is written to its file and
 * the preview is rebuilt about 300 ms after the last change.
 */
class TodoViewModel(app: Application) : AndroidViewModel(app) {
    private val container = getApplication<ReceiptApp>().container
    private val store = TodoStore(File(app.filesDir, "todo"))

    var lists by mutableStateOf<List<String>>(emptyList())
        private set
    var selected by mutableStateOf<String?>(null)
        private set
    var document by mutableStateOf(TodoDocument.parse(""))
        private set
    var includeDone by mutableStateOf(false)
        private set
    var rawMode by mutableStateOf(false)
        private set
    var preview by mutableStateOf<PreviewState>(PreviewState.Loading)
        private set

    /** True once the open list's text is loaded; the editor stays hidden (and nothing is saved) until then. */
    var ready by mutableStateOf(false)
        private set

    /** A problem to show the user, such as a list that could not be read or saved. */
    var notice by mutableStateOf<String?>(null)
        private set

    private var energy: Int? = null
    private var openJob: Job? = null
    private var renderJob: Job? = null

    // Saves run in order on their own scope so a change made just before leaving the tab is still written.
    private val saveScope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private var saveTail: Job? = null

    init {
        viewModelScope.launch { reload(select = null) }
        viewModelScope.launch {
            container.settings.settings.map { it.energy }.distinctUntilChanged().collect {
                energy = it
                if (ready) scheduleRender()
            }
        }
    }

    fun selectList(name: String) {
        if (name == selected) return
        openJob?.cancel()
        openJob = viewModelScope.launch { openList(name) }
    }

    fun toggle(line: Int) = change(document.toggle(line))
    fun editTask(line: Int, text: String) = change(document.editText(line, text))
    fun deleteTask(line: Int) = change(document.delete(line))
    fun addTask(text: String, sectionIndex: Int = document.sections.lastIndex) = change(document.addTask(text, sectionIndex))
    fun addSection(name: String) = change(document.addSection(name))
    fun onRawTextChange(text: String) = change(TodoDocument.parse(text))

    fun onRawModeChange(value: Boolean) {
        rawMode = value
    }

    fun onIncludeDoneChange(value: Boolean) {
        includeDone = value
        scheduleRender()
    }

    fun dismissNotice() {
        notice = null
    }

    /** [onResult] gets null on success, or a message to show in the dialog. */
    fun createList(name: String, onResult: (String?) -> Unit) {
        viewModelScope.launch {
            val outcome = runStore { store.create(name) }
            finish(outcome, onResult) { reload(select = it) }
        }
    }

    fun renameSelected(newName: String, onResult: (String?) -> Unit) {
        val old = selected ?: return onResult("No list is open.")
        viewModelScope.launch {
            val outcome = runStore { store.rename(old, newName) }
            finish(outcome, onResult) { reload(select = it) }
        }
    }

    fun deleteSelected(onResult: (String?) -> Unit = {}) {
        val old = selected ?: return onResult("No list is open.")
        viewModelScope.launch {
            val outcome = runStore { store.delete(old) }
            finish(outcome, onResult) { reload(select = null) }
        }
    }

    override fun onCleared() {
        renderJob?.cancel()
        super.onCleared()
    }

    private suspend fun <T> finish(outcome: Result<T>, onResult: (String?) -> Unit, onSuccess: suspend (T) -> Unit) {
        val error = outcome.exceptionOrNull()
        if (error == null) onSuccess(outcome.getOrThrow())
        onResult(error?.message)
    }

    /** Runs a store call off the main thread, after any pending save. */
    private suspend fun <T> runStore(block: () -> T): Result<T> {
        saveTail?.join()
        return withContext(Dispatchers.IO) {
            try {
                Result.success(block())
            } catch (e: TodoStoreException) {
                Result.failure(e)
            }
        }
    }

    private suspend fun reload(select: String?) {
        val outcome = runStore { store.lists() }
        val names = outcome.getOrElse {
            notice = it.message
            ready = false
            preview = PreviewState.Failed(it.message ?: "Couldn't open your lists.")
            return
        }
        lists = names
        openList(select?.takeIf { it in names } ?: names.firstOrNull())
    }

    private suspend fun openList(name: String?) {
        renderJob?.cancel()
        selected = name
        ready = false
        if (name == null) {
            document = TodoDocument.parse("")
            scheduleRender()
            return
        }
        val text = runStore { store.read(name) }.getOrElse {
            notice = it.message
            preview = PreviewState.Failed(it.message ?: "Couldn't read the list.")
            return
        }
        notice = null
        document = TodoDocument.parse(text)
        ready = true
        scheduleRender()
    }

    private fun change(newDocument: TodoDocument) {
        val name = selected ?: return
        if (!ready) return
        document = newDocument
        save(name, newDocument.toText())
        scheduleRender()
    }

    private fun save(name: String, text: String) {
        val previous = saveTail
        saveTail = saveScope.launch {
            previous?.join()
            try {
                store.write(name, text)
            } catch (e: TodoStoreException) {
                notice = e.message
            }
        }
    }

    private fun scheduleRender() {
        renderJob?.cancel()
        if (selected == null) {
            preview = PreviewState.Empty("Make a list to see what it prints.")
            return
        }
        if (!ready) return
        val text = document.toText()
        val withDone = includeDone
        val printEnergy = energy
        preview = PreviewState.Loading
        renderJob = viewModelScope.launch {
            delay(RENDER_DELAY_MS)
            preview = try {
                val markdown = container.engine.todoMarkdown(text, withDone)
                if (markdown == null) {
                    PreviewState.Empty("Nothing to print. Add a task or include finished tasks.")
                } else {
                    PreviewState.Ready(container.engine.renderMarkdown(markdown, energy = printEnergy))
                }
            } catch (e: EngineException) {
                PreviewState.Failed(e.message ?: "Couldn't make the preview.")
            }
        }
    }

    private companion object {
        const val RENDER_DELAY_MS = 300L
    }
}
