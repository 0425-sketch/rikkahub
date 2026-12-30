package me.rerere.rikkahub.utils

import kotlinx.coroutines.cancel
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.flowOf
import me.rerere.rikkahub.AppScope
import okhttp3.HttpUrl.Companion.toHttpUrl
import okhttp3.OkHttpClient
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class UpdateDownloadTest {
    private val scope = AppScope()

    @After
    fun cancelScope() = scope.cancel()

    @Test
    fun `redirects stay on GitHub HTTPS release infrastructure`() {
        assertTrue("https://release-assets.githubusercontent.com/download".toHttpUrl().isGithubUpdateUrl())
        for (url in listOf("https://example.org/apk", "http://github.com/a", "https://github.com:444/a", "https://x@y.github.com/a")) {
            assertFalse(url.toHttpUrl().isGithubUpdateUrl())
        }
    }

    @Test
    fun debugDoesNotQueryThePublicReleaseFeed() = kotlinx.coroutines.runBlocking {
        val checker =
            UpdateChecker(OkHttpClient.Builder().addInterceptor { error("Unexpected network request") }.build(), scope)
        val state = checker.visibleUpdateState(flowOf(me.rerere.rikkahub.data.datastore.Settings())).first()
        assertEquals(UiState.Loading, state)
    }
}
