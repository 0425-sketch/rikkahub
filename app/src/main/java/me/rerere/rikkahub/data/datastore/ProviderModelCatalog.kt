package me.rerere.rikkahub.data.datastore

import me.rerere.ai.provider.Model
import me.rerere.ai.provider.ProviderSetting
import me.rerere.ai.registry.ModelRegistry

/** Use the same capability mapping for the preview and both add actions. */
internal fun Model.forCatalogSelection(provider: ProviderSetting): Model =
    if (provider is ProviderSetting.ChatGPT) {
        this
    } else {
        copy(
            inputModalities = ModelRegistry.MODEL_INPUT_MODALITIES.getData(modelId),
            outputModalities = ModelRegistry.MODEL_OUTPUT_MODALITIES.getData(modelId),
            abilities = ModelRegistry.MODEL_ABILITIES.getData(modelId),
        )
    }

/** Refresh only the enhancement choices. Do not roll back edits or use another account's response. */
internal fun Settings.withChatGPTModelCatalog(requested: ProviderSetting.ChatGPT, catalog: List<Model>): Settings {
    val provider = providers.find { it.id == requested.id } as? ProviderSetting.ChatGPT ?: return this
    if (provider.credential == null || requested.credential == null || provider.registration == null ||
        provider.registration != requested.registration ||
        provider.credential?.accountId != requested.credential?.accountId
    ) {
        return this
    }

    val bySlug = catalog.associateBy { it.modelId }
    val models = provider.models.map { saved ->
        val listed = bySlug[saved.modelId] ?: return@map saved
        if (saved.providerOverwrite != null) saved else saved.copy(chatGPTCapabilities = listed.chatGPTCapabilities)
    }
    if (models == provider.models) return this
    return copy(providers = providers.map { if (it.id == provider.id) provider.copy(models = models) else it })
}
