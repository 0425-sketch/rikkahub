package me.rerere.rikkahub.data.datastore.migration

import androidx.datastore.core.DataMigration
import androidx.datastore.preferences.core.Preferences
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.jsonObject
import me.rerere.rikkahub.data.datastore.SettingsStore
import me.rerere.rikkahub.utils.JsonInstant

/** Match the old follow preference to the closest 3.5 scroll mode on disk and in ZIP imports. */
internal object Release1DisplayMigration : DataMigration<Preferences> {
    override suspend fun shouldMigrate(currentData: Preferences): Boolean =
        currentData[SettingsStore.DISPLAY_SETTING]?.contains("\"enableAutoScroll\"") == true

    override suspend fun migrate(currentData: Preferences): Preferences {
        val raw = currentData[SettingsStore.DISPLAY_SETTING] ?: return currentData
        val updated = JsonInstant.parseToJsonElement(raw).jsonObject.migrateScrollMode()
        return currentData.toMutablePreferences().apply {
            this[SettingsStore.DISPLAY_SETTING] = JsonInstant.encodeToString(updated)
        }.toPreferences()
    }

    override suspend fun cleanUp() = Unit
}

internal fun JsonObject.migrateScrollMode(): JsonObject {
    val follow = get("enableAutoScroll") ?: return this
    val updated = toMutableMap()
    updated.remove("enableAutoScroll")
    if ("chatScrollMode" !in updated) {
        updated["chatScrollMode"] = JsonPrimitive(if (follow == JsonPrimitive(false)) "pin_message" else "follow_reply")
    }
    return JsonObject(updated)
}
