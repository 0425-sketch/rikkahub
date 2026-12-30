package me.rerere.rikkahub.data.datastore

import me.rerere.ai.provider.ChatGPTModelCapabilities
import me.rerere.ai.provider.ChatGPTRegistration
import me.rerere.ai.provider.Modality
import me.rerere.ai.provider.Model
import me.rerere.ai.provider.ModelAbility
import me.rerere.ai.provider.OAuthCredential
import me.rerere.ai.provider.ProviderSetting
import org.junit.Assert.assertEquals
import org.junit.Assert.assertSame
import org.junit.Test
import kotlin.uuid.Uuid

class ProviderModelCatalogTest {
    private val listed = Model(
        modelId = "account-vision",
        inputModalities = listOf(Modality.TEXT, Modality.IMAGE),
        abilities = listOf(ModelAbility.REASONING),
        chatGPTCapabilities = ChatGPTModelCapabilities(listOf("high", "low")),
    )
    private val request = ProviderSetting.ChatGPT(
        credential = OAuthCredential("synthetic", accountId = "A"),
        registration = ChatGPTRegistration("client", subject = "A"),
    )

    @Test
    fun newSelectionsKeepAccountVisionAndReasoning() {
        assertSame(listed, listed.forCatalogSelection(request))
    }

    @Test
    fun refreshPreservesCurrentCredentialsEditsAndOverrides() {
        val manual = Model(modelId = listed.modelId, displayName = "Mine", contextLength = 65536)
        val custom = manual.copy(id = Uuid.random(), providerOverwrite = ProviderSetting.Google())
        val current = request.copy(
            credential = OAuthCredential("rotated", accountId = "A"),
            models = listOf(manual, custom),
        )
        val settings = Settings(providers = listOf(current), promptEnhancementModelId = manual.id)
        val result = settings.withChatGPTModelCatalog(request, listOf(listed))
        val refreshed = manual.copy(chatGPTCapabilities = listed.chatGPTCapabilities)
        assertEquals(current.copy(models = listOf(refreshed, custom)), result.providers.single())
        assertEquals(manual.id, result.promptEnhancementModelId)
        assertSame(result, result.withChatGPTModelCatalog(request, listOf(listed)))
    }

    @Test
    fun lateResultsAfterSignOutAccountChangeOrRemovalAreIgnored() {
        val current = request.copy(models = listOf(Model(modelId = listed.modelId)))
        for (changed in listOf(
            current.copy(credential = null),
            current.copy(credential = OAuthCredential("other", accountId = "B")),
            current.copy(registration = ChatGPTRegistration("other")),
            current.copy(id = Uuid.random()),
        )) {
            val settings = Settings(providers = listOf(changed))
            assertSame(settings, settings.withChatGPTModelCatalog(request, listOf(listed)))
        }
    }
}
