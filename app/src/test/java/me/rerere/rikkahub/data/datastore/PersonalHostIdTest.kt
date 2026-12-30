package me.rerere.rikkahub.data.datastore

import me.rerere.rikkahub.data.ai.account.ChatGPTAuth
import me.rerere.rikkahub.data.datastore.migration.migratePersonalHostId
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File

class PersonalHostIdTest {
    @get:Rule val folder = TemporaryFolder()

    @Test fun migrationReusesOnlyValidLocalIdsAndNeverOverwritesUpstream() {
        val old = File(folder.root, "chatgpt-host-id")
        val current = File(folder.root, "chatgpt_agent_host_id")
        migratePersonalHostId(folder.root)
        assertFalse(current.exists())
        old.writeText("urn:uuid:" + "z".repeat(36))
        migratePersonalHostId(folder.root)
        assertFalse(current.exists())
        val id = "urn:uuid:12345678-1234-4567-a123-1234567890ab"
        old.writeText(id)
        migratePersonalHostId(folder.root)
        assertEquals(id, old.readText())
        assertEquals(id, ChatGPTAuth.loadHostId(current))
        old.writeText(id.dropLast(1) + "d")
        migratePersonalHostId(folder.root)
        assertEquals(id, ChatGPTAuth.loadHostId(current))
    }
}
