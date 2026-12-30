package me.rerere.rikkahub.data.datastore.migration

import java.io.File
import java.io.IOException
import java.nio.file.Files
import kotlin.uuid.Uuid

/** Only the per-install UUID is portable to 3.5 SIWC. Account registration and tokens belong to upstream. */
internal fun migratePersonalHostId(directory: File) {
    val target = File(directory, "chatgpt_agent_host_id")
    if (target.exists()) return
    val legacy = File(directory, "chatgpt-host-id")
    if (!legacy.isFile || legacy.length() !in 45L..48L) return
    try {
        val id = legacy.readText().trim()
        if (!id.startsWith("urn:uuid:") || Uuid.parseOrNull(id.removePrefix("urn:uuid:")) == null) return
        val temporary = File.createTempFile("host-", ".tmp", directory)
        try {
            temporary.writeText(id)
            Files.move(temporary.toPath(), target.toPath())
        } finally {
            temporary.delete()
        }
    } catch (_: IOException) {
        // Never block startup or replace an existing host ID. Upstream handles a missing ID on login.
    }
}
