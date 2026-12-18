package com.areimel.receiptprinter.todo

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File

class TodoStoreTest {
    @get:Rule
    val temp = TemporaryFolder()

    private lateinit var dir: File
    private lateinit var store: TodoStore

    @Before
    fun setUp() {
        dir = File(temp.root, "todo")
        store = TodoStore(dir)
    }

    private fun assertRejected(expected: String, block: () -> Unit) {
        try {
            block()
            fail("expected a TodoStoreException")
        } catch (e: TodoStoreException) {
            assertTrue("message was: ${e.message}", e.message!!.contains(expected))
        }
    }

    @Test
    fun `first use makes the folder with a starter list`() {
        assertFalse(dir.exists())
        assertEquals(listOf("To-do"), store.lists())
        val tasks = TodoDocument.parse(store.read("To-do")).sections.flatMap { it.tasks }
        assertTrue(tasks.size in 2..3)
    }

    @Test
    fun `an existing empty folder gets no starter list`() {
        dir.mkdirs()
        assertEquals(emptyList<String>(), store.lists())
    }

    @Test
    fun `deleting every list does not bring the starter back`() {
        store.delete("To-do")
        assertEquals(emptyList<String>(), store.lists())
    }

    @Test
    fun `create read write round trip`() {
        assertEquals("Groceries", store.create("  Groceries "))
        assertEquals("", store.read("Groceries"))
        store.write("Groceries", "## A\n- [ ] milk\n")
        assertEquals("## A\n- [ ] milk\n", store.read("Groceries"))
        assertEquals(listOf("Groceries", "To-do"), store.lists())
    }

    @Test
    fun `lists are sorted ignoring case`() {
        store.create("zebra")
        store.create("Apple")
        assertEquals(listOf("Apple", "To-do", "zebra"), store.lists())
    }

    @Test
    fun `names are validated`() {
        assertRejected("name") { store.create("   ") }
        assertRejected("/") { store.create("a/b") }
        assertRejected("\\") { store.create("a\\b") }
        assertRejected("dot") { store.create(".hidden") }
        assertRejected("shorter") { store.create("x".repeat(200)) }
        assertRejected("already") { store.create("to-DO") }
        assertRejected("already") { store.create("To-do") }
        assertRejected("/") { store.read("../secret") }
    }

    @Test
    fun `rename moves the text`() {
        store.create("Old")
        store.write("Old", "- [ ] a\n")
        assertEquals("New", store.rename("Old", "New"))
        assertEquals("- [ ] a\n", store.read("New"))
        assertFalse(store.lists().contains("Old"))
    }

    @Test
    fun `rename rejects duplicates and empty names`() {
        store.create("Other")
        assertRejected("already") { store.rename("Other", "To-do") }
        assertRejected("name") { store.rename("Other", "") }
        assertRejected("exist") { store.rename("Missing", "Whatever") }
        assertEquals("Other", store.rename("Other", "Other"))
    }

    @Test
    fun `rename may change only the case`() {
        store.create("shop")
        assertEquals("Shop", store.rename("shop", "Shop"))
        assertTrue(store.lists().contains("Shop"))
    }

    @Test
    fun `delete removes the list`() {
        store.create("Gone")
        store.delete("Gone")
        assertEquals(listOf("To-do"), store.lists())
        assertRejected("exist") { store.delete("Gone") }
    }

    @Test
    fun `write to a missing list fails instead of recreating it`() {
        store.lists()
        assertRejected("exist") { store.write("Nope", "x") }
        assertFalse(store.lists().contains("Nope"))
    }

    @Test
    fun `write leaves no temp files`() {
        store.create("A")
        repeat(5) { store.write("A", "- [ ] $it\n") }
        store.rename("A", "B")
        val names = dir.listFiles()!!.map { it.name }.sorted()
        assertEquals(listOf("B.md", "To-do.md"), names)
    }

    @Test
    fun `unicode text survives`() {
        store.create("Café")
        store.write("Café", "- [ ] crème brûlée ☕\n")
        assertEquals("- [ ] crème brûlée ☕\n", store.read("Café"))
    }
}
