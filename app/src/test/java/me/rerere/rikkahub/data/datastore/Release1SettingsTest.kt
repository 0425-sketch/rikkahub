package me.rerere.rikkahub.data.datastore

import androidx.datastore.preferences.core.mutablePreferencesOf
import kotlinx.coroutines.runBlocking
import me.rerere.ai.core.TokenUsage
import me.rerere.ai.provider.ProviderSetting
import me.rerere.mediagen.provider.MediaGenerationProviderSetting
import me.rerere.rikkahub.data.datastore.migration.Release1DisplayMigration
import me.rerere.rikkahub.data.datastore.migration.SettingsJsonMigrator
import me.rerere.rikkahub.utils.JsonInstant
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import kotlin.uuid.Uuid

class Release1SettingsTest {
    private val model = Uuid.parse("12345678-1234-4567-a123-1234567890ab")
    private val display = """{"userNickname":"R1","enableAutoScroll":false,"showModelName":true,"showModelIcon":true}"""
    private val providers = """[{
        "type":"chatgpt","name":"R1 synthetic","chatGPTRegistration":{"clientId":"obsolete"},
        "credential":{"accessToken":"synthetic-old","protocolVersion":1,"grantedScopes":["old"]},
        "models":[{"modelId":"vision","id":"$model","chatGPTCapabilities":{"reasoningEfforts":["low","high"]}}]
    }]"""
    private val media = """[{
        "type":"openai_platform_images","name":"Platform","apiKey":"synthetic-platform","historyModelId":"$model"
    }]"""

    private fun verify(settings: Settings) {
        val account = settings.providers.filterIsInstance<ProviderSetting.ChatGPT>().single {
            it.name == "R1 synthetic"
        }
        assertNull(account.credential)
        assertNull(account.registration)
        assertEquals(model, account.models.single().id)
        assertEquals(listOf("low", "high"), account.models.single().chatGPTCapabilities?.reasoningEfforts)
        val platform = settings.mediaGenerationProviders.single() as MediaGenerationProviderSetting.OpenAIPlatform
        assertEquals(model, platform.historyModelId)
        assertEquals("synthetic-platform", platform.apiKey)
        assertEquals(model, settings.promptEnhancementModelId)
        assertEquals("chat rule", settings.chatEnhancementPrompt)
        assertEquals("image rule", settings.imageEnhancementPrompt)
        assertEquals(1000, settings.chatEnhancementThinkingBudget)
        assertEquals(8000, settings.imageEnhancementThinkingBudget)
        assertEquals("R1", settings.displaySetting.userNickname)
        assertTrue(settings.displaySetting.showModelName && settings.displaySetting.showModelIcon)
        assertEquals(ChatScrollMode.PIN_MESSAGE, settings.displaySetting.chatScrollMode)
    }

    @Test
    fun release1PreferencesSurviveReopening() = runBlocking {
        val prefs = mutablePreferencesOf(
            SettingsStore.DISPLAY_SETTING to display,
            SettingsStore.PROVIDERS to providers,
            SettingsStore.MEDIA_GENERATION_PROVIDERS to media,
            SettingsStore.PROMPT_ENHANCEMENT_MODEL to model.toString(),
            SettingsStore.CHAT_ENHANCEMENT_PROMPT to "chat rule",
            SettingsStore.IMAGE_ENHANCEMENT_PROMPT to "image rule",
            SettingsStore.CHAT_ENHANCEMENT_THINKING_BUDGET to 1000,
            SettingsStore.IMAGE_ENHANCEMENT_THINKING_BUDGET to 8000,
        )
        assertTrue(Release1DisplayMigration.shouldMigrate(prefs))
        val migrated = Release1DisplayMigration.migrate(prefs)
        assertFalse(Release1DisplayMigration.shouldMigrate(migrated))
        val loaded = migrated.toSettings().normalized()
        verify(loaded)
        val saved = mutablePreferencesOf().apply { putSettings(loaded) }
        assertFalse(saved[SettingsStore.PROVIDERS]!!.contains("synthetic-old"))
        verify(saved.toSettings().normalized())
    }

    @Test
    fun release1BackupUsesSameMappingAndPreservesNewerChoices() {
        val raw = """{
            "displaySetting":$display,"providers":$providers,"mediaGenerationProviders":$media,
            "promptEnhancementModelId":"$model","chatEnhancementPrompt":"chat rule","imageEnhancementPrompt":"image rule",
            "chatEnhancementThinkingBudget":1000,"imageEnhancementThinkingBudget":8000
        }"""
        fun load(
            value: String
        ) = JsonInstant.decodeFromString<Settings>(SettingsJsonMigrator.migrate(value)).normalized()
        verify(load(raw))
        val both = raw.replace("\"enableAutoScroll\"", "\"chatScrollMode\":\"follow_reply\",\"enableAutoScroll\"")
        assertEquals(ChatScrollMode.FOLLOW_REPLY, load(both).displaySetting.chatScrollMode)
        assertEquals(ChatScrollMode.FOLLOW_REPLY, load(raw.replace("false", "true")).displaySetting.chatScrollMode)
    }

    @Test
    fun reserializingHistoryRetainsKnownZeroAndMissingUsageFields() {
        val usage = JsonInstant.decodeFromString<TokenUsage>(
            """{"promptTokens":100,"cachedTokens":0,"cachedTokensReported":true,"cacheWriteTokens":17,"completionTokensReported":false}"""
        )
        val reopened = JsonInstant.decodeFromString<TokenUsage>(JsonInstant.encodeToString(usage))
        assertTrue(reopened.cachedTokensReported)
        assertFalse(reopened.completionTokensReported)
        assertEquals(17, reopened.cacheWriteTokens)
    }
}
