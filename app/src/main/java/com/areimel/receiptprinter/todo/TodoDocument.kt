package com.areimel.receiptprinter.todo

/** One task line. [line] is its index in the document's lines and is how edits find it. */
data class TodoTask(val line: Int, val text: String, val done: Boolean)

/**
 * A heading and the tasks under it. Tasks that come before any heading form a top-level section
 * with [headingLine] -1 and an empty [name].
 */
data class TodoSection(val name: String, val headingLine: Int, val tasks: List<TodoTask>) {
    val isTopLevel: Boolean get() = headingLine < 0
}

/**
 * An editable view of a to-do list's Markdown. It follows `python/receipt_todo/tasks.py`:
 * `#` to `######` headings start a section, `- [ ]` / `- [x]` lines (also `*` and `+` bullets and
 * `[X]`) are tasks. Every other line (notes, blank lines) is kept exactly as it was; edits only
 * change, insert or remove task lines, or append a new heading. Instances never change; each edit
 * returns a new document. Line endings are normalised to `\n` and a leading BOM is dropped.
 */
class TodoDocument private constructor(private val lines: List<String>) {

    val sections: List<TodoSection> by lazy { buildSections() }

    /** The Markdown text; parsing then writing an unedited document gives back the same text. */
    fun toText(): String = lines.joinToString("\n")

    /** Flip a task between open and done. */
    fun toggle(line: Int): TodoDocument {
        val match = taskMatch(line) ?: return this
        val mark = if (match.groupValues[2] == " ") "x" else " "
        return replace(line, match.groupValues[1] + mark + match.groupValues[3] + match.groupValues[4])
    }

    /** Change a task's text. Blank text is ignored. */
    fun editText(line: Int, text: String): TodoDocument {
        val match = taskMatch(line) ?: return this
        val clean = cleanText(text) ?: return this
        return replace(line, match.groupValues[1] + match.groupValues[2] + match.groupValues[3] + clean)
    }

    fun delete(line: Int): TodoDocument {
        if (taskMatch(line) == null) return this
        return TodoDocument(lines.toMutableList().also { it.removeAt(line) })
    }

    /**
     * Add an open task at the end of the section at [sectionIndex] (default: the last one), right
     * after that section's last task. With no sections the task goes at the top of the list.
     */
    fun addTask(text: String, sectionIndex: Int = sections.lastIndex): TodoDocument {
        val clean = cleanText(text) ?: return this
        val newLine = "- [ ] $clean"
        val all = sections
        if (all.isEmpty()) return insert(0, newLine)
        val section = all[sectionIndex.coerceIn(all.indices)]
        val at = if (section.tasks.isNotEmpty()) section.tasks.last().line + 1 else section.headingLine + 1
        return insert(at, newLine)
    }

    /** Add a `##` heading at the end of the document. Blank names are ignored. */
    fun addSection(name: String): TodoDocument {
        val clean = cleanText(name) ?: return this
        val body = if (lines.lastOrNull() == "") lines.dropLast(1) else lines
        val result = if (body.all { it.isBlank() }) listOf("## $clean", "") else body + listOf("", "## $clean", "")
        return TodoDocument(result)
    }

    private fun taskMatch(line: Int): MatchResult? =
        lines.getOrNull(line)?.let { TASK.matchEntire(it) }

    private fun replace(line: Int, newLine: String) =
        TodoDocument(lines.toMutableList().also { it[line] = newLine })

    private fun insert(at: Int, newLine: String) =
        TodoDocument(lines.toMutableList().also { it.add(at.coerceIn(0, it.size), newLine) })

    private fun buildSections(): List<TodoSection> {
        val result = mutableListOf<TodoSection>()
        var name = ""
        var headingLine = -1
        var tasks = mutableListOf<TodoTask>()
        var open = false

        fun close() {
            if (open) result.add(TodoSection(name, headingLine, tasks))
        }
        lines.forEachIndexed { index, text ->
            val heading = HEADING.matchEntire(text)
            if (heading != null) {
                close()
                name = heading.groupValues[1]
                headingLine = index
                tasks = mutableListOf()
                open = true
                return@forEachIndexed
            }
            val task = TASK.matchEntire(text) ?: return@forEachIndexed
            if (!open) {
                name = ""
                headingLine = -1
                tasks = mutableListOf()
                open = true
            }
            tasks.add(TodoTask(index, task.groupValues[4], task.groupValues[2] != " "))
        }
        close()
        return result
    }

    companion object {
        // Same patterns as tasks.py. Group 1 of TASK is everything before the mark (indent, bullet,
        // "["), 2 the mark, 3 the "]" and spaces, 4 the text.
        private val HEADING = Regex("""^\s{0,3}#{1,6}\s+(.*?)\s*#*\s*$""")
        private val TASK = Regex("""^(\s*[-*+]\s+\[)([ xX])(\]\s+)(\S.*?)\s*$""")

        fun parse(text: String): TodoDocument =
            TodoDocument(text.removePrefix("\uFEFF").replace("\r\n", "\n").split("\n"))

        /** Task and section text is one line: newlines become spaces. Null when nothing is left. */
        internal fun cleanText(text: String): String? =
            text.replace('\r', ' ').replace('\n', ' ').trim().ifEmpty { null }
    }
}
