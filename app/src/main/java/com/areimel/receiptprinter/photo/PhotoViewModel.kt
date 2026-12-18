package com.areimel.receiptprinter.photo

import android.app.Application
import android.net.Uri
import androidx.core.content.FileProvider
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.viewModelScope
import com.areimel.receiptprinter.ReceiptApp
import com.areimel.receiptprinter.engine.EngineException
import com.areimel.receiptprinter.engine.PhotoOptions
import com.areimel.receiptprinter.ui.PreviewState
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.getAndUpdate
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.File
import java.io.IOException

class PhotoViewModel(app: Application, private val savedState: SavedStateHandle) : AndroidViewModel(app) {
    private val container = getApplication<ReceiptApp>().container
    private val photosDir = File(app.cacheDir, "photos")

    /** A working picture; [id] changes for every new picture so a re-render can tell them apart. */
    private data class Picture(val file: File, val id: Long)

    private data class RenderJob(val picture: Picture, val options: PhotoOptions, val energy: Int?)

    private val _preview = MutableStateFlow<PreviewState>(PreviewState.Empty(EMPTY_MESSAGE))
    val preview: StateFlow<PreviewState> = _preview.asStateFlow()

    private val _options = MutableStateFlow(PhotoOptions())
    val options: StateFlow<PhotoOptions> = _options.asStateFlow()

    private val _ditherModes = MutableStateFlow(FALLBACK_DITHER_MODES)
    /** The engine's own dither values; show them with [ditherLabel]. */
    val ditherModes: StateFlow<List<String>> = _ditherModes.asStateFlow()

    private val picture = MutableStateFlow<Picture?>(null)
    private var loadJob: Job? = null
    private var shownId: Long? = null
    private var nextId = 0L

    init {
        viewModelScope.launch {
            try {
                _ditherModes.value = container.engine.ditherModes().ifEmpty { FALLBACK_DITHER_MODES }
            } catch (e: CancellationException) {
                throw e
            } catch (_: Exception) {
                // keep the built-in list
            }
        }
        viewModelScope.launch {
            container.incomingImage.collect {
                val uri = container.incomingImage.getAndUpdate { null }
                if (uri != null) loadPicture(uri)
            }
        }
        viewModelScope.launch {
            val energy = container.settings.settings.map { it.energy }.distinctUntilChanged()
            combine(picture, _options, energy) { p, o, e -> p?.let { RenderJob(it, o, e) } }
                .collectLatest { job -> if (job != null) render(job) }
        }
    }

    private suspend fun render(job: RenderJob) {
        if (shownId != job.picture.id) {
            _preview.value = PreviewState.Loading
        } else {
            delay(DEBOUNCE_MS) // sliders: wait for the finger to settle; a newer change cancels this
        }
        try {
            val print = container.engine.renderPhoto(job.picture.file, job.options, energy = job.energy)
            shownId = job.picture.id
            _preview.value = PreviewState.Ready(print)
        } catch (e: CancellationException) {
            throw e
        } catch (e: EngineException) {
            _preview.value = PreviewState.Failed(e.message ?: CANT_OPEN)
        } catch (e: Exception) {
            _preview.value = PreviewState.Failed(CANT_OPEN)
        }
    }

    /** Takes a picture from the photo picker, the camera or another app. */
    fun loadPicture(uri: Uri) {
        loadJob?.cancel()
        loadJob = viewModelScope.launch {
            _preview.value = PreviewState.Loading
            try {
                val file = withContext(Dispatchers.IO) { copyToWorkingFile(uri) }
                val old = picture.value
                _options.update { it.copy(rotate = 0) }
                picture.value = Picture(file, nextId++)
                old?.file?.delete()
            } catch (e: CancellationException) {
                throw e
            } catch (e: PictureException) {
                _preview.value = PreviewState.Failed(e.message ?: CANT_OPEN)
            } catch (e: Exception) {
                _preview.value = PreviewState.Failed(CANT_OPEN)
            }
        }
    }

    private class PictureException(message: String) : Exception(message)

    private fun copyToWorkingFile(uri: Uri): File {
        photosDir.mkdirs()
        val target = File(photosDir, "working-${System.nanoTime()}.img")
        try {
            val input = getApplication<ReceiptApp>().contentResolver.openInputStream(uri)
                ?: throw PictureException(CANT_OPEN)
            input.use { source ->
                target.outputStream().use { out ->
                    val buffer = ByteArray(64 * 1024)
                    var total = 0L
                    while (true) {
                        val n = source.read(buffer)
                        if (n < 0) break
                        total += n
                        if (isTooLarge(total)) throw PictureException("This picture is too large. Choose one under 40 MB.")
                        out.write(buffer, 0, n)
                    }
                }
            }
            if (target.length() == 0L) throw PictureException(CANT_OPEN)
            return target
        } catch (e: IOException) {
            target.delete()
            throw PictureException(CANT_OPEN)
        } catch (e: SecurityException) {
            target.delete()
            throw PictureException(CANT_OPEN)
        } catch (e: PictureException) {
            target.delete()
            throw e
        }
    }

    /** The camera file waiting for a result; its path survives process death in [savedState]. */
    /**
     * The file the camera was asked to fill. Saved state can be seeded from the extras of an intent
     * another app sent, so only a file name of our own making, inside our photos folder, is accepted.
     */
    private fun pendingCameraFile(): File? {
        val name = savedState.get<Any?>(CAMERA_FILE_KEY) as? String ?: return null
        return if (CAMERA_FILE_NAME.matches(name)) File(photosDir, name) else null
    }

    /** A new empty file for the camera app to write into, as a content Uri. */
    fun newCameraUri(): Uri {
        photosDir.mkdirs()
        pendingCameraFile()?.delete()
        val file = File(photosDir, "camera-${System.nanoTime()}.jpg")
        savedState[CAMERA_FILE_KEY] = file.name
        val app = getApplication<ReceiptApp>()
        return FileProvider.getUriForFile(app, "${app.packageName}.files", file)
    }

    /** Call with the camera's result: loads the photo, or tidies up when the user backed out. */
    fun cameraFinished(taken: Boolean) {
        val file = pendingCameraFile() ?: return
        savedState.remove<Any?>(CAMERA_FILE_KEY)
        if (!taken) {
            file.delete()
            return
        }
        loadPicture(Uri.fromFile(file))
        viewModelScope.launch {
            loadJob?.join()
            file.delete()
        }
    }

    fun reportProblem(message: String) {
        _preview.value = PreviewState.Failed(message)
    }

    fun rotate() = _options.update { it.copy(rotate = nextRotation(it.rotate)) }
    fun setBrightness(position: Float) = _options.update { it.copy(brightness = sliderToOption(position)) }
    fun setContrast(position: Float) = _options.update { it.copy(contrast = sliderToOption(position)) }
    fun resetTone() = _options.update { it.copy(brightness = 0f, contrast = 0f) }
    fun setDither(mode: String) = _options.update { it.copy(dither = mode) }

    private companion object {
        const val CAMERA_FILE_KEY = "cameraFile"
        val CAMERA_FILE_NAME = Regex("""camera-\d+\.jpg""")
        const val DEBOUNCE_MS = 150L
        const val EMPTY_MESSAGE = "Choose a picture or take a photo."
        const val CANT_OPEN = "This picture can't be opened."
    }
}
