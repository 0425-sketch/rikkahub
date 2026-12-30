package me.rerere.rikkahub.data.datastore

import android.app.Application
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.PreferenceDataStoreFactory
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.edit
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancelAndJoin
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.emitAll
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.job
import kotlinx.coroutines.joinAll
import kotlinx.coroutines.launch
import kotlinx.coroutines.runBlocking
import me.rerere.rikkahub.data.ai.prompts.DEFAULT_CHAT_ENHANCEMENT_PROMPT
import me.rerere.rikkahub.data.ai.prompts.DEFAULT_IMAGE_ENHANCEMENT_PROMPT
import me.rerere.rikkahub.data.model.Lorebook
import me.rerere.ai.core.ReasoningLevel
import me.rerere.ai.provider.providers.chatgpt.CacheDiagnosticMode
import me.rerere.ai.provider.providers.chatgpt.ChatGPTCacheDiagnostics
import me.rerere.common.android.Logging
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertSame
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import org.junit.rules.Timeout
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import java.io.File
import java.util.concurrent.atomic.AtomicInteger
import kotlin.uuid.Uuid

// DataStore selects the file replacement API using SDK_INT. Exercise the supported Android path.
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35], application = Application::class)
class SettingsStoreTest {
    @get:Rule
    val temp = TemporaryFolder()

    // 这些测试靠卡住读写来排时序，出问题时表现为一直挂着
    @get:Rule
    val timeout: Timeout = Timeout.seconds(30)

    private var opened: OpenedStore? = null

    @After
    fun tearDown() {
        runBlocking { opened?.close() }
    }

    // 同一个文件同一时间只能有一个 DataStore，重新打开前先关掉上一个
    private suspend fun open(loadGate: CompletableDeferred<Unit>? = null): OpenedStore {
        opened?.close()
        return OpenedStore(File(temp.root, "settings.preferences_pb"), loadGate).also { opened = it }
    }

    private suspend fun reopened(): Settings = open().store.awaitLoaded()

    @Test
    fun `backup rejects corruption replacement through launches until a new configuration is saved`() = runBlocking {
        // Marker written by the DataStore corruption handler in the same transaction as the reset.
        open().disk.edit { prefs -> prefs[SETTINGS_UNAVAILABLE] = true }
        open().store.apply {
            incrementLaunchCount()
            update { it }
        }
        val restarted = open().store
        assertThrows(SettingsUnavailableForBackupException::class.java) {
            runBlocking { restarted.readForBackup() }
        }

        restarted.update { it.copy(titlePrompt = "newly configured") }
        val (settings, count) = open().store.readForBackup()
        assertEquals("newly configured", settings.titlePrompt)
        assertEquals(1, count)
    }

    @Test
    fun `backup uses committed settings and fails if their fields cannot be decoded`() = runBlocking {
        val opened = open()
        val store = opened.store
        val disk = opened.disk
        store.update { it.copy(titlePrompt = "committed") }
        val gate = CompletableDeferred<Unit>()
        disk.writeGate = gate
        val saving = launch(start = CoroutineStart.UNDISPATCHED) { store.update { it.copy(titlePrompt = "pending") } }
        try {
            assertEquals("pending", store.settingsFlow.value.titlePrompt)
            assertEquals("committed", store.readForBackup().first.titlePrompt)
        } finally {
            gate.complete(Unit)
            saving.join()
        }
        disk.edit { it[SettingsStore.PROVIDERS] = "{invalid sample-secret" }
        val failure = assertThrows(SettingsUnavailableForBackupException::class.java) {
            runBlocking { store.readForBackup() }
        }
        assertFalse(failure.message.orEmpty().contains("sample-secret"))
    }

    @Test
    fun `diagnostic settings default off apply immediately and survive process reopening`() = runBlocking {
        val store = open().store
        val initial = store.awaitLoaded()
        assertFalse(initial.requestLoggingEnabled)
        assertEquals(CacheDiagnosticMode.OFF, initial.cacheDiagnosticMode)
        assertFalse(Logging.isRequestLoggingEnabled())
        assertEquals(CacheDiagnosticMode.OFF, ChatGPTCacheDiagnostics.mode)

        for (mode in listOf(CacheDiagnosticMode.LIGHT, CacheDiagnosticMode.FULL)) {
            store.update { it.copy(requestLoggingEnabled = true, cacheDiagnosticMode = mode) }
            assertTrue(Logging.isRequestLoggingEnabled())
            assertEquals(mode, ChatGPTCacheDiagnostics.mode)
        }
        // Simulate process globals being reset before reading the same on-disk store.
        Logging.setRequestLoggingEnabled(false)
        ChatGPTCacheDiagnostics.setMode(CacheDiagnosticMode.OFF)
        val restarted = open().store
        val restored = restarted.awaitLoaded()
        assertTrue(restored.requestLoggingEnabled)
        assertTrue(Logging.isRequestLoggingEnabled())
        assertEquals(CacheDiagnosticMode.FULL, ChatGPTCacheDiagnostics.mode)

        restarted.update { it.copy(requestLoggingEnabled = false, cacheDiagnosticMode = CacheDiagnosticMode.OFF) }
        assertFalse(Logging.isRequestLoggingEnabled())
        assertEquals(CacheDiagnosticMode.OFF, ChatGPTCacheDiagnostics.mode)
        val disabled = reopened()
        assertFalse(disabled.requestLoggingEnabled)
        assertEquals(CacheDiagnosticMode.OFF, disabled.cacheDiagnosticMode)
    }

    @Test
    fun `enhancement model and independent rule edits survive reopening`() = runBlocking {
        val store = open().store
        val modelId = store.awaitLoaded().chatModelId
        val chat = "chat\nrule"
        val image = "image\nrule"
        store.update { it.copy(promptEnhancementModelId = modelId) }
        store.update { it.copy(chatEnhancementPrompt = chat) }
        store.update { it.copy(imageEnhancementPrompt = image) }

        val restarted = open().store
        val restored = restarted.awaitLoaded()
        assertEquals(modelId, restored.promptEnhancementModelId)
        assertEquals(chat, restored.chatEnhancementPrompt)
        assertEquals(image, restored.imageEnhancementPrompt)

        restarted.update { it.copy(chatEnhancementPrompt = DEFAULT_CHAT_ENHANCEMENT_PROMPT) }
        val resetChat = reopened()
        assertEquals(DEFAULT_CHAT_ENHANCEMENT_PROMPT, resetChat.chatEnhancementPrompt)
        assertEquals(image, resetChat.imageEnhancementPrompt)
        assertEquals(modelId, resetChat.promptEnhancementModelId)

        val latest = open().store
        latest.update { it.copy(chatEnhancementPrompt = chat) }
        latest.update { it.copy(imageEnhancementPrompt = DEFAULT_IMAGE_ENHANCEMENT_PROMPT, promptEnhancementModelId = null) }
        val resetImage = reopened()
        assertEquals(chat, resetImage.chatEnhancementPrompt)
        assertEquals(DEFAULT_IMAGE_ENHANCEMENT_PROMPT, resetImage.imageEnhancementPrompt)
        assertEquals(null, resetImage.promptEnhancementModelId)
    }

    @Test
    fun `enhancement budgets load independently and distinguish unset from off and auto`() = runBlocking {
        val store = open().store
        assertEquals(null, store.awaitLoaded().chatEnhancementThinkingBudget)
        assertEquals(null, store.awaitLoaded().imageEnhancementThinkingBudget)
        store.update { it.copy(chatEnhancementThinkingBudget = ReasoningLevel.OFF.budgetTokens) }

        val restarted = open().store
        val restored = restarted.awaitLoaded()
        assertEquals(0, restored.chatEnhancementThinkingBudget)
        assertEquals(null, restored.imageEnhancementThinkingBudget)
        restarted.update { it.copy(imageEnhancementThinkingBudget = ReasoningLevel.AUTO.budgetTokens) }

        val updated = open().store
        val both = updated.awaitLoaded()
        assertEquals(0, both.chatEnhancementThinkingBudget)
        assertEquals(-1, both.imageEnhancementThinkingBudget)
        updated.update { it.copy(chatEnhancementThinkingBudget = null) }

        val cleared = reopened()
        assertEquals(null, cleared.chatEnhancementThinkingBudget)
        assertEquals(-1, cleared.imageEnhancementThinkingBudget)
    }

    @Test
    fun `typing faster than the disk can write loses no keystroke`() = runBlocking {
        val opened = open()
        val store = opened.store
        store.update { it.copy(titlePrompt = "") }
        opened.disk.writeDelayMillis = 20

        val typing = "hello world".map { char ->
            // 和输入框一样：在当前显示的值后面追加，不等上一次写盘
            val shown = store.settingsFlow.value.titlePrompt
            launch(start = CoroutineStart.UNDISPATCHED) {
                store.update { it.copy(titlePrompt = shown + char) }
            }.also { delay(5) }
        }
        typing.joinAll()

        assertEquals("hello world", store.settingsFlow.value.titlePrompt)
        assertEquals("hello world", reopened().titlePrompt)
    }

    @Test
    fun `resetting an oversized stored field shrinks it on disk and keeps the rest`() = runBlocking {
        val store = open().store
        val big = Lorebook(name = "big", description = "x".repeat(200_000))
        store.update { it.copy(lorebooks = listOf(big), titlePrompt = "kept") }
        val (key, chars) = store.largeStoredFieldsFlow(minChars = 100_000).first().single()
        assertEquals(SettingsStore.LOREBOOKS.name, key)
        assertTrue(chars >= 200_000)

        // 和安全模式一样：重启后的第一次写入就是清理
        val restarted = open().store
        restarted.resetStoredField(key)

        assertEquals(emptyList<Lorebook>(), restarted.settingsFlow.value.lorebooks)
        assertEquals(emptyList<Pair<String, Int>>(), restarted.largeStoredFieldsFlow(minChars = 100_000).first())
        val reloaded = reopened()
        assertEquals(emptyList<Lorebook>(), reloaded.lorebooks)
        assertEquals("kept", reloaded.titlePrompt)
    }

    @Test
    fun `concurrent updates are all applied`() = runBlocking {
        val store = open().store
        store.update { it.copy(webServerPort = 0) }

        (1..8).map {
            launch(Dispatchers.Default) {
                repeat(50) { store.update { it.copy(webServerPort = it.webServerPort + 1) } }
            }
        }.joinAll()

        assertEquals(400, store.settingsFlow.value.webServerPort)
        assertEquals(400, reopened().webServerPort)
    }

    @Test
    fun `changes made during a slow write are flushed in a single write`() = runBlocking {
        val opened = open()
        val store = opened.store
        store.awaitLoaded()
        val gate = CompletableDeferred<Unit>()
        opened.disk.writeGate = gate

        val first = launch(start = CoroutineStart.UNDISPATCHED) { store.update { it.copy(webServerPort = 9001) } }
        while (opened.disk.writes.get() == 0) delay(1)
        val rest = (9002..9050).map { port ->
            launch(start = CoroutineStart.UNDISPATCHED) { store.update { it.copy(webServerPort = port) } }
        }
        gate.complete(Unit)
        (rest + first).joinAll()

        assertEquals(2, opened.disk.writes.get())
        assertEquals(9050, store.settingsFlow.value.webServerPort)
        assertEquals(9050, reopened().webServerPort)
    }

    @Test
    fun `fields that did not change are not rewritten`() = runBlocking {
        val opened = open()
        val store = opened.store
        store.update { it.copy(titlePrompt = "first") }
        // 绕过 store 直接改盘上的值：之后的写入如果把没变的字段也重写一遍，它就会被内存里的值盖回去
        opened.disk.edit { it[SettingsStore.OCR_PROMPT] = "on disk" }

        store.update { it.copy(titlePrompt = "second") }

        val stored = opened.disk.data.first()
        assertEquals("second", stored[SettingsStore.TITLE_PROMPT])
        assertEquals("on disk", stored[SettingsStore.OCR_PROMPT])
    }

    @Test
    fun `values repaired while loading are written back by the next update`() = runBlocking {
        // 盘上留着一个越界的下标，读盘时会被收回 0。它必须跟着下一次写入落盘，
        // 否则以后搜索服务变多、这个下标重新落在范围内时，重启后选中的服务会悄悄变掉
        open().disk.edit { it[SettingsStore.SEARCH_SELECTED] = 3 }
        val opened = open()
        val store = opened.store
        assertEquals(0, store.awaitLoaded().searchServiceSelected)

        store.update { it.copy(titlePrompt = "anything") }

        assertEquals(0, opened.disk.data.first()[SettingsStore.SEARCH_SELECTED])
    }

    @Test
    fun `objects that an update did not touch keep their identity`() = runBlocking {
        val store = open().store
        val before = store.awaitLoaded()

        store.update { it.copy(titlePrompt = "anything") }

        val after = store.settingsFlow.value
        assertSame(before.providers, after.providers)
        assertSame(before.assistants, after.assistants)
    }

    @Test
    fun `update issued before settings are loaded is applied on top of the stored settings`() = runBlocking {
        open().store.update { it.copy(titlePrompt = "custom") }

        val gate = CompletableDeferred<Unit>()
        val store = open(loadGate = gate).store
        val assistantId = DEFAULT_ASSISTANTS.last().id
        val update = launch(start = CoroutineStart.UNDISPATCHED) { store.selectAssistant(assistantId) }
        val loadedBeforeGate = !store.settingsFlow.value.init
        gate.complete(Unit)
        update.join()

        assertFalse(loadedBeforeGate)
        assertEquals("custom", store.settingsFlow.value.titlePrompt)
        assertEquals(assistantId, store.settingsFlow.value.assistantId)
        val stored = reopened()
        assertEquals("custom", stored.titlePrompt)
        assertEquals(assistantId, stored.assistantId)
    }

    @Test
    fun `first launch offers the built-in mode injection until the user removes it`() = runBlocking {
        val store = open().store
        assertEquals(DEFAULT_MODE_INJECTIONS, store.awaitLoaded().modeInjections)

        store.update { it.copy(modeInjections = emptyList()) }

        assertEquals(emptyList<Any>(), reopened().modeInjections)
    }

    @Test
    fun `settings are normalized as soon as they are updated`() = runBlocking {
        val store = open().store

        store.update {
            it.copy(providers = emptyList(), favoriteModels = listOf(Uuid.random()), searchServiceSelected = 5)
        }

        val settings = store.settingsFlow.value
        assertEquals(DEFAULT_PROVIDERS.map { it.id }, settings.providers.map { it.id })
        assertEquals(emptyList<Uuid>(), settings.favoriteModels)
        assertEquals(0, settings.searchServiceSelected)
    }

    @Test
    fun `change is still written when its caller is cancelled`() = runBlocking {
        val opened = open()
        val store = opened.store
        store.awaitLoaded()
        val gate = CompletableDeferred<Unit>()
        opened.disk.writeGate = gate

        // 页面关闭时 viewModelScope 里还没写完的修改
        val update = launch(start = CoroutineStart.UNDISPATCHED) { store.update { it.copy(titlePrompt = "kept") } }
        update.cancel()
        gate.complete(Unit)
        update.join()

        assertEquals("kept", reopened().titlePrompt)
    }
}

private class OpenedStore(file: File, loadGate: CompletableDeferred<Unit>?) {
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Default)
    val disk = GatedDataStore(PreferenceDataStoreFactory.create(scope = scope) { file }, loadGate)
    val store = SettingsStore(disk, scope)

    suspend fun close() = scope.coroutineContext.job.cancelAndJoin()
}

// 可以卡住或拖慢读写的磁盘，用来确定地制造「内存已经改了、盘还没写完」的时刻
private class GatedDataStore(
    private val delegate: DataStore<Preferences>,
    private val loadGate: CompletableDeferred<Unit>?,
) : DataStore<Preferences> {
    val writes = AtomicInteger()

    @Volatile
    var writeGate: CompletableDeferred<Unit>? = null

    @Volatile
    var writeDelayMillis = 0L

    override val data: Flow<Preferences> = flow {
        loadGate?.await()
        emitAll(delegate.data)
    }

    override suspend fun updateData(transform: suspend (t: Preferences) -> Preferences): Preferences {
        writes.incrementAndGet()
        writeGate?.await()
        delay(writeDelayMillis)
        return delegate.updateData(transform)
    }
}
