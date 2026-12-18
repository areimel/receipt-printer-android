package com.areimel.receiptprinter.todo

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class TodoDocumentTest {
    private val sample = """
        Notes at the top

        ## Home
        Remember the good bags
        - [ ] Buy milk
        * [X] Pay rent
        + [ ] Call mum

        ## Work
        - [x] Send report
        trailing note
    """.trimIndent() + "\n"

    @Test
    fun `parses sections and tasks`() {
        val sections = TodoDocument.parse(sample).sections
        assertEquals(listOf("Home", "Work"), sections.map { it.name })
        assertEquals(listOf("Buy milk", "Pay rent", "Call mum"), sections[0].tasks.map { it.text })
        assertEquals(listOf(false, true, false), sections[0].tasks.map { it.done })
        assertEquals(listOf(true), sections[1].tasks.map { it.done })
    }

    @Test
    fun `unedited text round trips exactly`() {
        assertEquals(sample, TodoDocument.parse(sample).toText())
        assertEquals("", TodoDocument.parse("").toText())
        assertEquals("no newline", TodoDocument.parse("no newline").toText())
    }

    @Test
    fun `tasks before any heading form a top level section`() {
        val doc = TodoDocument.parse("- [ ] first\n- [x] second\n## Later\n- [ ] third\n")
        assertEquals(2, doc.sections.size)
        assertTrue(doc.sections[0].isTopLevel)
        assertEquals("", doc.sections[0].name)
        assertEquals(2, doc.sections[0].tasks.size)
        assertEquals("Later", doc.sections[1].name)
    }

    @Test
    fun `heading forms and closing hashes`() {
        val doc = TodoDocument.parse("###### Deep ##\n#nope\n- [ ] a\n")
        assertEquals(listOf("Deep"), doc.sections.map { it.name })
        assertEquals(1, doc.sections[0].tasks.size)
    }

    @Test
    fun `empty task text is not a task`() {
        assertTrue(TodoDocument.parse("- [ ]\n- [ ]   \n").sections.isEmpty())
    }

    @Test
    fun `toggle keeps bullet and notes`() {
        val doc = TodoDocument.parse(sample)
        val rent = doc.sections[0].tasks[1]
        val toggled = doc.toggle(rent.line)
        assertEquals(sample.replace("* [X] Pay rent", "* [ ] Pay rent"), toggled.toText())
        val milk = doc.sections[0].tasks[0]
        assertEquals(sample.replace("- [ ] Buy milk", "- [x] Buy milk"), doc.toggle(milk.line).toText())
    }

    @Test
    fun `toggling a non task line changes nothing`() {
        assertEquals(sample, TodoDocument.parse(sample).toggle(0).toText())
        assertEquals(sample, TodoDocument.parse(sample).toggle(999).toText())
    }

    @Test
    fun `edit text keeps indentation and bullet and strips newlines`() {
        val doc = TodoDocument.parse("  * [x] old\n")
        val edited = doc.editText(0, "  new\nline  ")
        assertEquals("  * [x] new line\n", edited.toText())
        assertEquals("  * [x] old\n", doc.editText(0, "   ").toText())
    }

    @Test
    fun `delete removes only the task line`() {
        val doc = TodoDocument.parse(sample)
        val milk = doc.sections[0].tasks[0]
        assertEquals(sample.replace("- [ ] Buy milk\n", ""), doc.delete(milk.line).toText())
    }

    @Test
    fun `add task goes after the sections last task and before notes that follow`() {
        val doc = TodoDocument.parse(sample)
        val added = doc.addTask("Walk dog", sectionIndex = 1)
        assertEquals(sample.replace("- [x] Send report\n", "- [x] Send report\n- [ ] Walk dog\n"), added.toText())
        val home = doc.addTask("Eggs", sectionIndex = 0)
        assertEquals(sample.replace("+ [ ] Call mum\n", "+ [ ] Call mum\n- [ ] Eggs\n"), home.toText())
    }

    @Test
    fun `add task defaults to the last section`() {
        val added = TodoDocument.parse(sample).addTask("X")
        assertEquals("Send report", added.sections[1].tasks[0].text)
        assertEquals("X", added.sections[1].tasks[1].text)
    }

    @Test
    fun `add task to a section without tasks goes under its heading`() {
        val doc = TodoDocument.parse("## Empty\n\n## Next\n- [ ] a\n")
        val added = doc.addTask("one", sectionIndex = 0)
        assertEquals("## Empty\n- [ ] one\n\n## Next\n- [ ] a\n", added.toText())
    }

    @Test
    fun `add task to an empty list`() {
        val added = TodoDocument.parse("").addTask("first")
        assertEquals("- [ ] first\n", added.toText())
        assertEquals(1, added.sections.size)
        assertTrue(added.sections[0].isTopLevel)
        assertEquals("- [ ] first\n- [ ] second\n", added.addTask("second").toText())
    }

    @Test
    fun `blank task text is ignored`() {
        assertEquals(sample, TodoDocument.parse(sample).addTask("  \n ").toText())
    }

    @Test
    fun `add section appends a heading`() {
        assertEquals("## New\n", TodoDocument.parse("").addSection("New").toText())
        assertEquals(sample + "\n## Later\n", TodoDocument.parse(sample).addSection("Later").toText())
        assertEquals("- [ ] a\n\n## Later\n", TodoDocument.parse("- [ ] a").addSection("Later").toText())
    }

    @Test
    fun `new section accepts tasks`() {
        val doc = TodoDocument.parse("").addSection("Errands").addTask("Post letter")
        assertEquals("## Errands\n- [ ] Post letter\n", doc.toText())
    }

    @Test
    fun `windows line endings and a BOM are normalised`() {
        val doc = TodoDocument.parse("\uFEFF## A\r\n- [ ] one\r\n")
        assertEquals("## A\n- [ ] one\n", doc.toText())
        assertEquals("A", doc.sections[0].name)
    }
}
