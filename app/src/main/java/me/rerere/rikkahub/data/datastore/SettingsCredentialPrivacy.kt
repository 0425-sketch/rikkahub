package me.rerere.rikkahub.data.datastore

import me.rerere.ai.provider.ProviderSetting

internal fun ProviderSetting.withoutChatGPTCredentials(): ProviderSetting {
    val portableModels = models.map { model ->
        val overwrite = model.providerOverwrite ?: return@map model
        model.copy(providerOverwrite = overwrite.withoutChatGPTCredentials())
    }
    val provider = if (portableModels == models) this else copyProvider(models = portableModels)
    return if (provider is ProviderSetting.ChatGPT) provider.copy(credential = null) else provider
}
