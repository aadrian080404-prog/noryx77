package com.noryx.browser

import org.json.JSONObject
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest

/** Supplies an authority-enrolled per-install Ed25519 key. Enrollment is not performed by this interface. */
interface PrincipalProofSigner {
    val keyId: String
    val keyVersion: Int
    fun sign(statement: ByteArray): ByteArray
}


/** Small strict Base64 codec so protocol tests do not depend on Android framework stubs. */
private object GatewayBase64 {
    private const val ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"

    fun encodeStandard(bytes: ByteArray): String {
        val out = StringBuilder(((bytes.size + 2) / 3) * 4)
        var i = 0
        while (i < bytes.size) {
            val a = bytes[i].toInt() and 0xff
            val hasB = i + 1 < bytes.size
            val hasC = i + 2 < bytes.size
            val b = if (hasB) bytes[i + 1].toInt() and 0xff else 0
            val c = if (hasC) bytes[i + 2].toInt() and 0xff else 0
            out.append(ALPHABET[a ushr 2])
            out.append(ALPHABET[((a and 0x03) shl 4) or (b ushr 4)])
            out.append(if (hasB) ALPHABET[((b and 0x0f) shl 2) or (c ushr 6)] else '=')
            out.append(if (hasC) ALPHABET[c and 0x3f] else '=')
            i += 3
        }
        return out.toString()
    }

    fun encodeUrlNoPadding(bytes: ByteArray): String =
        encodeStandard(bytes).trimEnd('=').replace('+', '-').replace('/', '_')

    fun decodeStandard(value: String): ByteArray {
        if (value.isEmpty() || value.length % 4 != 0) throw IllegalArgumentException("invalid_base64")
        val padding = when {
            value.endsWith("==") -> 2
            value.endsWith("=") -> 1
            else -> 0
        }
        val payloadEnd = value.length - padding
        if (value.substring(0, payloadEnd).any { ALPHABET.indexOf(it) < 0 } ||
            value.substring(payloadEnd).any { it != '=' }
        ) throw IllegalArgumentException("invalid_base64")
        val out = ByteArray((value.length / 4) * 3 - padding)
        var output = 0
        var i = 0
        while (i < value.length) {
            val c0 = ALPHABET.indexOf(value[i])
            val c1 = ALPHABET.indexOf(value[i + 1])
            val c2 = if (value[i + 2] == '=') 0 else ALPHABET.indexOf(value[i + 2])
            val c3 = if (value[i + 3] == '=') 0 else ALPHABET.indexOf(value[i + 3])
            if (c0 < 0 || c1 < 0 || c2 < 0 || c3 < 0) throw IllegalArgumentException("invalid_base64")
            val triple = (c0 shl 18) or (c1 shl 12) or (c2 shl 6) or c3
            if (output < out.size) out[output++] = (triple ushr 16).toByte()
            if (output < out.size) out[output++] = (triple ushr 8).toByte()
            if (output < out.size) out[output++] = triple.toByte()
            i += 4
        }
        if (encodeStandard(out) != value) throw IllegalArgumentException("noncanonical_base64")
        return out
    }
}

class NoryxGatewayClient internal constructor(
    private val baseUrl: String,
    private val clientId: String,
    private val transport: Transport,
    private val proofSigner: PrincipalProofSigner? = null,
) {
    constructor(
        baseUrl: String,
        clientId: String,
        connectTimeoutMs: Int = 5000,
        readTimeoutMs: Int = 30000,
        proofSigner: PrincipalProofSigner? = null,
    ) : this(
        baseUrl = baseUrl,
        clientId = clientId,
        transport = HttpUrlConnectionTransport(
            baseUrl = baseUrl,
            connectTimeoutMs = connectTimeoutMs,
            readTimeoutMs = readTimeoutMs,
        ),
        proofSigner = proofSigner,
    )

    private var sessionToken: String? = null

    @Synchronized
    fun authenticate(): SessionResult {
        require(
            baseUrl.startsWith("https://") ||
                (BuildConfig.DEBUG && baseUrl.startsWith("http://"))
        ) { "gateway_https_required" }
        require(clientId.isNotBlank()) { "gateway_client_id_required" }
        sessionToken = null
        val signer = proofSigner ?: throw GatewayException("gateway_proof_pairing_required")
        if (signer.keyId.isBlank() || signer.keyId.toByteArray(Charsets.UTF_8).size > 1024 || signer.keyVersion < 1) {
            throw GatewayException("gateway_proof_signing_key_invalid")
        }

        // Construct the exact session bytes once. The challenge request and the
        // proof-bearing session request use these same bytes without re-encoding.
        val sessionBytes = JSONObject().put("client_id", clientId)
            .toString().toByteArray(Charsets.UTF_8)
        val sessionBodyB64 = GatewayBase64.encodeStandard(sessionBytes)
        val challengeBody = JSONObject()
            .put("key_id", signer.keyId)
            .put("key_version", signer.keyVersion)
            .put("session_body_b64", sessionBodyB64)
            .toString()
        val challengeResponse = transport.request(
            "POST", "/v1/session/challenge", challengeBody, null,
        )
        if (challengeResponse.code !in 200..299) {
            sessionToken = null
            throw GatewayException("gateway_challenge_failed:${challengeResponse.code}")
        }

        val challenge = parseObject(challengeResponse.body)
        if (challenge.optString("status", "") != "challenge_issued") {
            sessionToken = null
            throw GatewayException("gateway_challenge_invalid")
        }
        val challengeId = challenge.opt("challenge_id")
        val statementEncoded = challenge.opt("statement_b64")
        val expiry = challenge.opt("expires_at")
        val expectedDigest = challenge.opt("body_sha256")
        if (challengeId !is String || challengeId.isBlank() ||
            statementEncoded !is String || statementEncoded.isBlank() ||
            expiry !is Number || expectedDigest !is String
        ) {
            sessionToken = null
            throw GatewayException("gateway_challenge_malformed")
        }
        val actualDigest = MessageDigest.getInstance("SHA-256")
            .digest(sessionBytes).joinToString("") { "%02x".format(it) }
        if (actualDigest != expectedDigest) {
            sessionToken = null
            throw GatewayException("gateway_challenge_body_digest_mismatch")
        }
        if (expiry.toDouble() != expiry.toLong().toDouble() ||
            expiry.toLong() <= System.currentTimeMillis() / 1000L
        ) {
            sessionToken = null
            throw GatewayException("gateway_challenge_expired")
        }
        val statement = decodeCanonicalBase64(statementEncoded, "gateway_challenge_statement_invalid")
        val signature = try {
            signer.sign(statement)
        } catch (error: Exception) {
            sessionToken = null
            throw GatewayException("gateway_proof_signing_failed", error)
        }
        if (signature.size != 64) {
            sessionToken = null
            throw GatewayException("gateway_proof_signature_invalid")
        }
        val signatureHeader = GatewayBase64.encodeUrlNoPadding(signature)
        val proofHeaders = mapOf(
            "X-NORYX7-Challenge-ID" to challengeId,
            "X-NORYX7-Signature" to signatureHeader,
        )
        val sessionResponse = transport.requestWithHeaders(
            "POST", "/v1/session", String(sessionBytes, Charsets.UTF_8), null, proofHeaders,
        )
        if (sessionResponse.code !in 200..299) {
            sessionToken = null
            val reason = runCatching { parseObject(sessionResponse.body).optString("reason", "") }
                .getOrDefault("")
            throw GatewayException(
                if (reason.isNotBlank()) reason else "gateway_auth_failed:${sessionResponse.code}",
            )
        }
        val json = parseObject(sessionResponse.body)
        val token = json.opt("session_token")
        if (token !is String || token.isBlank() || json.opt("authenticated") != true ||
            json.opt("client_id") != clientId
        ) {
            sessionToken = null
            throw GatewayException("gateway_authenticated_session_invalid")
        }
        sessionToken = token
        return SessionResult(authenticated = true, clientId = clientId)
    }

    private fun decodeCanonicalBase64(value: String, error: String): ByteArray {
        val decoded = try {
            GatewayBase64.decodeStandard(value)
        } catch (_: IllegalArgumentException) {
            throw GatewayException(error)
        }
        if (GatewayBase64.encodeStandard(decoded) != value) {
            throw GatewayException(error)
        }
        return decoded
    }

    @Synchronized
    fun execute(text: String, executionId: String? = null): ExecuteResult {
        require(text.isNotBlank()) { "gateway_input_required" }
        val token = sessionToken ?: run {
            authenticate()
            sessionToken ?: throw GatewayException("gateway_session_required")
        }
        val json = JSONObject().put("input", text).apply {
            if (!executionId.isNullOrBlank()) put("execution_id", executionId)
        }
        var response = transport.request("POST", "/v1/execute", json.toString(), token)
        if (response.code == 401) {
            authenticate()
            response = transport.request(
                "POST", "/v1/execute", json.toString(),
                sessionToken ?: throw GatewayException("gateway_session_required"),
            )
        }
        if (response.code !in 200..299) {
            val reason = runCatching { parseObject(response.body).optString("reason", "") }
                .getOrDefault("")
            throw GatewayException(
                if (reason.isNotBlank()) reason else "gateway_execute_failed:${response.code}",
            )
        }
        val result = parseObject(response.body)
        val executionStatus = result.optString("status", "")
        if (executionStatus !in setOf("completed", "completed_uncommitted")) {
            throw GatewayException("gateway_execution_not_completed")
        }
        val answer = result.optString("result", "")
        if (answer.isBlank()) throw GatewayException("gateway_answer_missing")
        val taskIdValue = result.opt("task_id")
        val responseExecutionIdValue = result.opt("execution_id")
        if (taskIdValue !is String || taskIdValue.isBlank() ||
            responseExecutionIdValue !is String || responseExecutionIdValue.isBlank()
        ) throw GatewayException("gateway_execution_identity_missing")
        if (!executionId.isNullOrBlank() && responseExecutionIdValue != executionId) {
            throw GatewayException("gateway_execution_identity_mismatch")
        }
        val verification = result.optJSONObject("verification")
            ?: throw GatewayException("gateway_verification_missing")
        if (verification.opt("valid") != true) throw GatewayException("gateway_result_unverified")
        val verificationStage = verification.opt("stage")
        if (verificationStage !is String || verificationStage.isBlank()) {
            throw GatewayException("gateway_verification_stage_missing")
        }
        return ExecuteResult(executionStatus, taskIdValue, responseExecutionIdValue, answer, verificationStage)
    }

    @Synchronized
    fun clearSession() { sessionToken = null }

    internal interface Transport {
        fun request(method: String, path: String, body: String, bearerToken: String?): Response
        fun requestWithHeaders(
            method: String, path: String, body: String, bearerToken: String?,
            headers: Map<String, String>,
        ): Response = request(method, path, body, bearerToken)
    }

    internal data class Response(val code: Int, val body: String)

    internal class HttpUrlConnectionTransport(
        private val baseUrl: String,
        private val connectTimeoutMs: Int,
        private val readTimeoutMs: Int,
    ) : Transport {
        override fun request(
            method: String, path: String, body: String, bearerToken: String?,
        ): Response = requestWithHeaders(method, path, body, bearerToken, emptyMap())

        override fun requestWithHeaders(
            method: String, path: String, body: String, bearerToken: String?,
            headers: Map<String, String>,
        ): Response {
            val url = URL(baseUrl.trimEnd('/') + path)
            val connection = url.openConnection() as HttpURLConnection
            try {
                connection.requestMethod = method
                // Never forward proof headers or bearer sessions through redirects.
                connection.instanceFollowRedirects = false
                connection.connectTimeout = connectTimeoutMs
                connection.readTimeout = readTimeoutMs
                connection.useCaches = false
                connection.doInput = true
                connection.doOutput = true
                connection.setRequestProperty("Accept", "application/json")
                connection.setRequestProperty("Content-Type", "application/json; charset=utf-8")
                if (!bearerToken.isNullOrBlank()) {
                    connection.setRequestProperty("Authorization", "Bearer $bearerToken")
                }
                headers.forEach { (name, value) -> connection.setRequestProperty(name, value) }
                val bytes = body.toByteArray(Charsets.UTF_8)
                connection.setFixedLengthStreamingMode(bytes.size)
                connection.outputStream.use { it.write(bytes) }
                val code = connection.responseCode
                val stream = if (code >= 400) connection.errorStream else connection.inputStream
                val responseBody = stream?.bufferedReader(Charsets.UTF_8)?.use { it.readText() }.orEmpty()
                return Response(code, responseBody)
            } catch (error: IOException) {
                throw GatewayException("gateway_network_failure", error)
            } finally {
                connection.disconnect()
            }
        }
    }

    private fun parseObject(body: String): JSONObject = try {
        JSONObject(body)
    } catch (error: Exception) {
        throw GatewayException("gateway_invalid_json", error)
    }

    data class SessionResult(val authenticated: Boolean, val clientId: String)
    data class ExecuteResult(
        val status: String, val taskId: String, val executionId: String,
        val result: String, val verificationStage: String,
    )
    class GatewayException(message: String, cause: Throwable? = null) : RuntimeException(message, cause)
}
