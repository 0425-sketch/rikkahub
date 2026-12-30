package me.rerere.rikkahub.data.db.migrations

import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase

/**
 * Personal 33 has usage columns instead of the new message index. Release 1 (personal 35)
 * has that index and usage columns, but no conversation preview. Both versions also
 * exist in upstream archives with different Room hashes. Upgrade the on-disk shape in
 * Room's transaction, then let Room validate the full result before it commits.
 */
internal val personalMigrations = (33..36).map { from ->
    object : Migration(from, 37) {
        override fun migrate(db: SupportSQLiteDatabase) {
            db.execSQL(
                "CREATE INDEX IF NOT EXISTS `index_message_node_conversation_id_node_index` ON `message_node` (`conversation_id`, `node_index`)"
            )
            db.execSQL("DROP INDEX IF EXISTS `index_message_node_conversation_id`")
            if ("preview" !in db.columnNames("ConversationEntity")) {
                Migration_34_35.migrate(db)
            }
            val workspace = db.columnNames("workspaces")
            if ("storage_mounts" !in workspace) {
                db.execSQL("ALTER TABLE workspaces ADD COLUMN storage_mounts TEXT NOT NULL DEFAULT '[]'")
            }
            if ("sandbox_config" !in workspace) {
                db.execSQL("ALTER TABLE workspaces ADD COLUMN sandbox_config TEXT")
            }
            if ("sandbox_id" !in workspace) {
                db.execSQL("ALTER TABLE workspaces ADD COLUMN sandbox_id TEXT")
            }
            val usageColumns = db.columnNames("usage_record")
            // Preserve previously recorded explicit zero/unknown flags and cache writes verbatim.
            // Only newly added flags can be inferred, and old zero counts remain unknown.
            if ("prompt_tokens_reported" !in usageColumns) {
                db.execSQL("ALTER TABLE usage_record ADD COLUMN prompt_tokens_reported INTEGER NOT NULL DEFAULT 0")
                db.execSQL(
                    "UPDATE usage_record SET prompt_tokens_reported = CASE WHEN prompt_tokens > 0 THEN 1 ELSE 0 END"
                )
            }
            if ("cached_tokens_reported" !in usageColumns) {
                db.execSQL("ALTER TABLE usage_record ADD COLUMN cached_tokens_reported INTEGER NOT NULL DEFAULT 0")
                db.execSQL(
                    "UPDATE usage_record SET cached_tokens_reported = CASE WHEN cached_tokens > 0 THEN 1 ELSE 0 END"
                )
            }
            if ("cache_write_tokens" !in usageColumns) {
                db.execSQL("ALTER TABLE usage_record ADD COLUMN cache_write_tokens INTEGER")
            }
        }
    }
}.toTypedArray()

private fun SupportSQLiteDatabase.columnNames(table: String): Set<String> =
    query("PRAGMA table_info(`$table`)").use { cursor ->
        val nameIndex = cursor.getColumnIndexOrThrow("name")
        buildSet { while (cursor.moveToNext()) add(cursor.getString(nameIndex)) }
    }
