package me.rerere.rikkahub.data.ai

import me.rerere.common.android.CredentialRedactor
import me.rerere.common.android.LogEntry
import me.rerere.common.android.Logging
import okhttp3.Interceptor
import okhttp3.Response
import okio.Buffer

class RequestLoggingInterceptor : Interceptor {
    override fun intercept(chain: Interceptor.Chain): Response {
        if (!Logging.isRequestLoggingEnabled() || CredentialRedactor.omit(chain.request())) {
            return chain.proceed(chain.request())
        }

        val request = chain.request()
        val startTime = System.currentTimeMillis()

        val safeUrl = CredentialRedactor.url(request.url)
        val secrets = CredentialRedactor.secrets(request)
        val requestHeaders = CredentialRedactor.headers(request.headers)
        val requestBody = request.body?.let { body ->
            // Never buffer reference images, one-shot uploads or an unbounded streaming body.
            val size = runCatching { body.contentLength() }.getOrDefault(-1)
            if (body.isOneShot() || body.isDuplex() || body.contentType()?.subtype != "json" ||
                size !in 0..CredentialRedactor.MAX_LOG_CHARS.toLong()
            ) {
                "[Body omitted]"
            } else {
                runCatching {
                    val buffer = Buffer()
                    body.writeTo(buffer)
                    CredentialRedactor.text(buffer.readUtf8(), secrets)
                }.getOrDefault("[Body unavailable]")
            }
        }

        val response: Response
        var error: String? = null

        try {
            response = chain.proceed(request)
        } catch (e: Exception) {
            error = e.javaClass.simpleName
            Logging.logRequest(
                LogEntry.RequestLog(
                    tag = "HTTP",
                    url = safeUrl,
                    method = request.method,
                    requestHeaders = requestHeaders,
                    requestBody = requestBody,
                    error = error
                )
            )
            throw e
        }

        val durationMs = System.currentTimeMillis() - startTime
        val responseHeaders = CredentialRedactor.headers(response.headers)

        Logging.logRequest(
            LogEntry.RequestLog(
                tag = "HTTP",
                url = safeUrl,
                method = request.method,
                requestHeaders = requestHeaders,
                requestBody = requestBody,
                responseCode = response.code,
                responseHeaders = responseHeaders,
                durationMs = durationMs,
                error = error
            )
        )

        return response
    }
}
