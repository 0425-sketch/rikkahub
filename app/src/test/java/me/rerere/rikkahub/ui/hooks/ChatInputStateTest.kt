package me.rerere.rikkahub.ui.hooks

import androidx.compose.foundation.text.input.setTextAndPlaceCursorAtEnd
import androidx.compose.ui.text.TextRange
import kotlinx.coroutines.test.runTest
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonObject
import me.rerere.ai.ui.UIMessagePart
import me.rerere.rikkahub.data.model.ChatDraft
import me.rerere.rikkahub.utils.JsonInstant
import me.rerere.rikkahub.ui.components.ai.PromptEnhancementDraft
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import kotlin.uuid.Uuid

class ChatInputStateTest {
    private fun editing(parts: List<UIMessagePart>) = ChatInputState().apply {
        editingMessage = Uuid.random()
        setContents(parts)
    }

    @Test
    fun `editing away and back changes the revision while moving the cursor does not`() {
        val state = ChatInputState()
        state.setMessageText("原文")
        val revision = state.editRevision
        val epoch = state.draftEpoch

        state.textContent.edit {
            selection = TextRange(0)
            with(state.trackTextEdits) { transformInput() }
        }
        assertEquals(revision, state.editRevision)
        state.textContent.edit {
            append("补充")
            with(state.trackTextEdits) { transformInput() }
        }
        val typedRevision = state.editRevision
        assertTrue(typedRevision > revision)
        state.setMessageText("原文")

        assertTrue(state.editRevision > typedRevision)
        assertEquals(epoch, state.draftEpoch)
    }

    @Test
    fun `clearing or replacing a draft retires its identity even for identical text`() {
        val state = ChatInputState()
        state.setMessageText("同一段文字")
        val originalEpoch = state.draftEpoch
        state.replaceDraftText("同一段文字")
        val replacementEpoch = state.draftEpoch
        state.setContents(listOf(UIMessagePart.Text("同一段文字")))
        val historyEpoch = state.draftEpoch
        state.clearInput()

        assertTrue(originalEpoch < replacementEpoch)
        assertTrue(replacementEpoch < historyEpoch)
        assertTrue(historyEpoch < state.draftEpoch)
    }

    @Test
    fun `enhancement and undo only change the text of the open draft`() = runTest {
        val original = "第一段\n\n第二段\n"
        val image = UIMessagePart.Image("file:///draft-image.png")
        val state = editing(listOf(UIMessagePart.Text(original), image))
        val messageId = state.editingMessage
        val enhancer = PromptEnhancementDraft(state.textContent, { state.draftEpoch }, { state.editRevision })

        enhancer.enhance { draft ->
            assertEquals(original, draft)
            "整理后的文字"
        }
        assertEquals(listOf(UIMessagePart.Text("整理后的文字"), image), state.getContents())
        enhancer.undo()
        assertEquals(listOf(UIMessagePart.Text(original), image), state.getContents())
        assertEquals(messageId, state.editingMessage)
    }

    @Test
    fun `reasoning and text message allows editing reasoning in place`() {
        val reasoning = UIMessagePart.Reasoning("old thought")
        val state = editing(listOf(reasoning, UIMessagePart.Text("answer")))

        assertNotNull(state.editingReasoning)
        assertEquals(emptyList<UIMessagePart>(), state.messageContent)

        state.editingReasoning!!.setTextAndPlaceCursorAtEnd("new thought")
        state.replaceDraftText("new answer")

        assertEquals(
            listOf(reasoning.copy(reasoning = "new thought"), UIMessagePart.Text("new answer")),
            state.getContents(),
        )
    }

    @Test
    fun `blank reasoning is dropped`() {
        val state = editing(listOf(UIMessagePart.Reasoning("old thought"), UIMessagePart.Text("answer")))

        state.editingReasoning!!.setTextAndPlaceCursorAtEnd("  ")

        assertEquals(listOf(UIMessagePart.Text("answer")), state.getContents())
    }

    @Test
    fun `signed reasoning is not editable and kept as is`() {
        val reasoning = UIMessagePart.Reasoning(
            reasoning = "thought",
            metadata = buildJsonObject { put("signature", JsonPrimitive("sig")) },
        )
        val state = editing(listOf(reasoning, UIMessagePart.Text("answer")))

        assertNull(state.editingReasoning)
        state.replaceDraftText("new answer")

        assertEquals(listOf(reasoning, UIMessagePart.Text("new answer")), state.getContents())
    }

    @Test
    fun `message with other parts is not editable`() {
        val state = editing(
            listOf(
                UIMessagePart.Reasoning("thought"),
                UIMessagePart.Text("answer"),
                UIMessagePart.Image("file:///image.png"),
            )
        )

        assertNull(state.editingReasoning)
    }

    @Test
    fun `clear input resets reasoning editing`() {
        val state = editing(listOf(UIMessagePart.Reasoning("thought"), UIMessagePart.Text("answer")))

        state.clearInput()

        assertNull(state.editingReasoning)
    }

    @Test
    fun `editing draft round trips through json`() {
        val image = UIMessagePart.Image("file:///old.png")
        val added = UIMessagePart.Image("file:///new.png")
        val state = editing(listOf(UIMessagePart.Reasoning("thought"), UIMessagePart.Text("answer")))
        state.replaceDraftText("edited")
        state.editingReasoning!!.setTextAndPlaceCursorAtEnd("new thought")

        val json = JsonInstant.encodeToString(state.toDraft())
        val restored = ChatInputState().apply { restoreDraft(JsonInstant.decodeFromString<ChatDraft>(json)) }

        assertEquals(state.editingMessage, restored.editingMessage)
        assertEquals(state.getContents(), restored.getContents())

        val withAttachments = editing(listOf(UIMessagePart.Text("answer"), image))
        withAttachments.messageContent = withAttachments.messageContent + added
        val draft = withAttachments.toDraft()
        val restoredAttachments = ChatInputState().apply { restoreDraft(draft) }

        assertFalse(restoredAttachments.shouldDeleteFileOnRemove(image))
        assertTrue(restoredAttachments.shouldDeleteFileOnRemove(added))
        assertEquals(setOf(added.url), draft.ownedFileUrls())
    }

    @Test
    fun `draft of missing message keeps text and new attachments`() {
        val original = UIMessagePart.Image("file:///old.png")
        val added = UIMessagePart.Image("file:///new.png")
        val draft = ChatDraft(
            text = "edited",
            parts = listOf(original, added),
            editingMessageId = Uuid.random(),
            editingParts = listOf(UIMessagePart.Text("answer"), original),
        )

        assertEquals(ChatDraft(text = "edited", parts = listOf(added)), draft.withoutEditing())
    }

    @Test
    fun `cleared input is an empty draft`() {
        val state = ChatInputState()
        state.setMessageText("hello")
        state.clearInput()

        assertTrue(state.toDraft().isEmpty())
    }

    @Test
    fun `exit editing keeps text and new attachments only`() {
        val original = UIMessagePart.Image("file:///old.png")
        val added = UIMessagePart.Image("file:///new.png")
        val state = editing(listOf(UIMessagePart.Text("answer"), original))
        state.messageContent = state.messageContent + added

        state.exitEditing()
        state.setMessageText("suggestion")

        assertFalse(state.isEditing())
        assertEquals(listOf(UIMessagePart.Text("suggestion"), added), state.getContents())
        assertEquals(setOf(added.url), state.toDraft().ownedFileUrls())
    }

    @Test
    fun `quote is sent as a markdown quote before the text`() {
        val image = UIMessagePart.Image("file:///a.png")
        val state = ChatInputState().apply {
            quoteText(" first line\n\nsecond line\n")
            setMessageText("why?")
            messageContent = listOf(image)
        }

        assertEquals(
            listOf(UIMessagePart.Text("> first line\n>\n> second line\n\nwhy?"), image),
            state.getContents(),
        )

        state.clearInput()
        assertNull(state.quote)
    }

    @Test
    fun `a quote alone is not a message`() {
        val state = ChatInputState().apply { quoteText("quoted") }

        assertTrue(state.isEmpty())
        assertEquals(emptyList<UIMessagePart>(), state.getContents())
    }

    @Test
    fun `quoting while editing goes into the edited text`() {
        val image = UIMessagePart.Image("file:///a.png")
        val state = editing(listOf(UIMessagePart.Text("old"), image))
        state.quoteText("quoted")
        state.setMessageText("new")

        assertEquals(listOf(UIMessagePart.Text("> quoted\n\nnew"), image), state.getContents())
    }

    @Test
    fun `starting to edit drops the quote and drafts keep it`() {
        val state = ChatInputState().apply { quoteText("quoted") }
        val draft = state.toDraft()
        assertFalse(draft.isEmpty())
        val decoded = JsonInstant.decodeFromString<ChatDraft>(JsonInstant.encodeToString(draft))
        assertEquals("quoted", ChatInputState().apply { restoreDraft(decoded) }.quote)
        assertEquals("quoted", draft.copy(editingMessageId = Uuid.random()).withoutEditing().quote)

        state.editingMessage = Uuid.random()
        state.setContents(listOf(UIMessagePart.Text("sent before")))
        assertNull(state.quote)
    }
}
