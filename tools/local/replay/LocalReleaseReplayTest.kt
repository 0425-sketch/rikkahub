package me.rerere.rikkahub.utils

import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.test.runTest
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.int
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File

/** Used only with replay.init.gradle. No server, signing material or publishing API. */
class LocalReleaseReplayTest {
    @get:Rule
    val tmp = TemporaryFolder()

    private val root = File(requireNotNull(System.getenv("RH_QA_DATA")))
    private val apk = File(requireNotNull(System.getenv("RH_QA_APK")))
    private val listing = File(root, "listing.json").readText()
    private val proof = File(root, "build-provenance.json").readText()
    private val metadata = Json.parseToJsonElement(proof).jsonObject
    private val code = metadata.getValue("version_code").jsonPrimitive.int
    private val tag = metadata.getValue("tag").jsonPrimitive.content
    private val repo = "0425-sketch/rikkahub"
    private val prefix = "https://github.com/$repo/releases/download/$tag/"
    private val url = "https://api.github.com/repos/$repo/releases?per_page=100&page=1"
    private val initial = System.getenv("RH_QA_BASELINE")?.toInt() ?: (code - 1)

    private suspend fun read(installed: Int, rows: String = listing, details: String = proof) =
        PersonalReleaseFeed.latest(installed) { request ->
            when (request) {
                url -> rows
                prefix + "build-provenance.json" -> details
                else -> error("Outside the local QA fixture")
            }
        }

    @Test
    fun verifiesRealReleaseMetadataAndBytes() = runTest {
        val release = requireNotNull(read(initial))
        assertEquals(code, release.versionCode)
        assertEquals(metadata.getValue("version_name").jsonPrimitive.content, release.versionName)
        assertEquals(metadata.getValue("apk_sha256").jsonPrimitive.content, release.apkSha256)
        assertEquals(prefix + release.apkName, release.apkUrl)
        assertEquals(apk.length(), release.apkSize)
        val target = tmp.newFile()
        apk.inputStream().use { release.saveVerifiedBytes(it, target) }
        assertTrue(apk.readBytes().contentEquals(target.readBytes()))
        target.checkPersonalAbi()
    }

    @Test
    fun rejectsEqualOlderAndWrongSource() = runTest {
        assertNull(read(code))
        assertNull(read(code + 1))
        val good = requireNotNull(read(initial))
        assertNull(read(initial, listing.replace(good.apkUrl, "https://example.invalid/other.apk")))
        assertNull(read(initial, listing.replace(prefix + "build-provenance.json", "https://example.invalid/proof")))
        assertNull(read(initial, details = proof.replace(PersonalReleaseFeed.APPLICATION_ID, "other.application")))
        assertNull(read(initial, details = proof.replace(PersonalReleaseFeed.CERTIFICATE_SHA256, "0".repeat(64))))
        assertNull(read(initial, details = proof.replace(good.apkSha256, "0".repeat(64))))
        assertNull(read(initial, details = "{"))
    }

    @Test
    fun rejectsCorruptTransferAndPermitsRetry() = runTest {
        val release = requireNotNull(read(initial))
        val damaged = apk.readBytes()
        damaged[damaged.size / 2] = (damaged[damaged.size / 2].toInt() xor 1).toByte()
        val target = tmp.newFile()
        assertThrows(IllegalStateException::class.java) {
            runBlocking { damaged.inputStream().use { release.saveVerifiedBytes(it, target) } }
        }
        apk.inputStream().use { release.saveVerifiedBytes(it, target) }
        assertTrue(apk.readBytes().contentEquals(target.readBytes()))
        target.checkPersonalAbi()
    }

    @Test
    fun keepsPrimarySeparateFromSuccessor() = runTest {
        val primary = requireNotNull(read(initial))
        assertEquals(code, primary.versionCode)
        assertNull(read(primary.versionCode))
        val path = System.getenv("RH_QA_NEXT")
        if (path == null) {
            assertNull(System.getenv("RH_QA_BASELINE"))
        } else {
            val rows = File(root, "qa-next-listing.json").readText()
            val details = File(root, "qa-next-proof.json").readText()
            val successor = requireNotNull(read(code, rows, details))
            assertEquals(code + 1, successor.versionCode)
            assertTrue(successor.apkSha256 != primary.apkSha256)
            File(path).inputStream().use { successor.saveVerifiedBytes(it, tmp.newFile()) }
            assertNull(read(code + 1, rows, details))
        }
    }
}
