package com.areimel.receiptprinter.todo

import java.io.File
import java.io.IOException
import java.nio.charset.StandardCharsets
import java.nio.file.AtomicMoveNotSupportedException
import java.nio.file.Files
import java.nio.file.StandardCopyOption

/** A problem with a list that [message] explains in plain words. */
class TodoStoreException(message: String, cause: Throwable? = null) : Exception(message, cause)

/**
 * The to-do lists: one `<name>.md` file per list in [directory]. List names are the file names
 * without `.md`. Blocking file access; call from an IO dispatcher.
 */
class TodoStore(private val directory: File) {

    /** List names, sorted without regard to case. Creates the starter list the first time. */
    @Synchronized
    fun lists(): List<String> {
        ensureDirectory()
        return directory.listFiles().orEmpty()
            .filter { it.isFile && it.name.endsWith(EXTENSION) && !it.name.startsWith(".") }
            .map { it.name.removeSuffix(EXTENSION) }
            .sortedWith(String.CASE_INSENSITIVE_ORDER)
    }

    @Synchronized
    fun read(name: String): String {
        ensureDirectory()
        val file = existingFile(name)
        try {
            return file.readText(StandardCharsets.UTF_8)
        } catch (e: IOException) {
            throw TodoStoreException("Couldn't read the list \"$name\".", e)
        }
    }

    /** Replace the text of an existing list. The old file stays whole until the new one is complete. */
    @Synchronized
    fun write(name: String, text: String) {
        ensureDirectory()
        writeFile(existingFile(name), text)
    }

    /** Make an empty list and return its (trimmed) name. */
    @Synchronized
    fun create(name: String): String {
        ensureDirectory()
        val clean = validName(name)
        checkFree(clean, except = null)
        writeFile(fileFor(clean), "")
        return clean
    }

    /** Rename a list and return its new name. */
    @Synchronized
    fun rename(old: String, new: String): String {
        ensureDirectory()
        val source = existingFile(old)
        val clean = validName(new)
        if (clean == old) return clean
        checkFree(clean, except = old)
        try {
            Files.move(source.toPath(), fileFor(clean).toPath())
        } catch (e: IOException) {
            throw TodoStoreException("Couldn't rename the list \"$old\".", e)
        }
        return clean
    }

    @Synchronized
    fun delete(name: String) {
        ensureDirectory()
        val file = existingFile(name)
        if (!file.delete()) throw TodoStoreException("Couldn't delete the list \"$name\".")
    }

    private fun ensureDirectory() {
        if (directory.isDirectory) return
        if (!directory.mkdirs() && !directory.isDirectory) {
            throw TodoStoreException("Couldn't open the folder that holds the lists.")
        }
        writeFile(fileFor(STARTER_NAME), STARTER_TEXT)
    }

    private fun validName(name: String): String {
        val clean = name.trim()
        return when {
            clean.isEmpty() -> throw TodoStoreException("Give the list a name.")
            clean.length > MAX_NAME -> throw TodoStoreException("Use a shorter name (up to $MAX_NAME characters).")
            clean.any { it == '/' || it == '\\' } -> throw TodoStoreException("A list name can't contain / or \\.")
            clean.any { it.isISOControl() } -> throw TodoStoreException("A list name can't contain control characters.")
            clean.startsWith(".") -> throw TodoStoreException("A list name can't start with a dot.")
            else -> clean
        }
    }

    private fun fileFor(name: String) = File(directory, name + EXTENSION)

    private fun existingFile(name: String): File {
        val file = fileFor(validName(name))
        if (!file.isFile) throw TodoStoreException("The list \"$name\" doesn't exist any more.")
        return file
    }

    private fun checkFree(name: String, except: String?) {
        val taken = directory.listFiles().orEmpty()
            .filter { it.isFile && it.name.endsWith(EXTENSION) }
            .map { it.name.removeSuffix(EXTENSION) }
            .any { it.equals(name, ignoreCase = true) && it != except }
        if (taken) throw TodoStoreException("There is already a list called \"$name\".")
    }

    private fun writeFile(target: File, text: String) {
        val temp = File(directory, target.name + TEMP_SUFFIX)
        try {
            temp.writeText(text, StandardCharsets.UTF_8)
            try {
                Files.move(
                    temp.toPath(), target.toPath(),
                    StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING,
                )
            } catch (e: AtomicMoveNotSupportedException) {
                Files.move(temp.toPath(), target.toPath(), StandardCopyOption.REPLACE_EXISTING)
            }
        } catch (e: IOException) {
            temp.delete()
            throw TodoStoreException("Couldn't save the list \"${target.name.removeSuffix(EXTENSION)}\".", e)
        }
    }

    companion object {
        const val STARTER_NAME = "To-do"
        const val STARTER_TEXT = "## Today\n\n- [ ] Tap a task to change it\n- [ ] Add your own task below\n- [x] Open the To-do tab\n"
        private const val EXTENSION = ".md"
        private const val TEMP_SUFFIX = ".tmp"
        private const val MAX_NAME = 80
    }
}
