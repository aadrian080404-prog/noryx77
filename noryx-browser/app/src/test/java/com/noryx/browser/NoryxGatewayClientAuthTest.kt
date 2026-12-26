package com.noryx.browser

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class NoryxGatewayClientAuthTest {
    @Test
    fun blankReleaseBootstrapFailsClosedBeforeAnyNetworkRequest() {
        val requests = mutableListOf<String>()
        val transport = object : NoryxGatewayClient.Transport {
            override fun request(
                method: String,
                path: String,
                body: String,
                bearerToken: String?,
            ): NoryxGatewayClient.Response {
                requests += "$method $path"
                return NoryxGatewayClient.Response(200, """{"session_token":"must-not-be-issued"}""")
            }
        }
        val client = NoryxGatewayClient(
            baseUrl = "https://gateway.example.invalid",
            clientId = "noryx-browser-android",
            transport = transport,
        )

        val error = org.junit.Assert.assertThrows(
            NoryxGatewayClient.GatewayException::class.java,
        ) {
            client.authenticate()
        }

        assertEquals("gateway_proof_pairing_required", error.message)
        assertTrue("unpaired client must not make a bootstrap request", requests.isEmpty())
    }

    @Test
    fun executeCannotSilentlyDowngradeWhenDeviceIsUnpaired() {
        val requests = mutableListOf<String>()
        val transport = object : NoryxGatewayClient.Transport {
            override fun request(
                method: String,
                path: String,
                body: String,
                bearerToken: String?,
            ): NoryxGatewayClient.Response {
                requests += "$method $path"
                return NoryxGatewayClient.Response(200, """{"session_token":"must-not-be-issued"}""")
            }
        }
        val client = NoryxGatewayClient(
            baseUrl = "https://gateway.example.invalid",
            clientId = "noryx-browser-android",
            transport = transport,
        )

        val error = org.junit.Assert.assertThrows(
            NoryxGatewayClient.GatewayException::class.java,
        ) {
            client.execute("run a task")
        }

        assertEquals("gateway_proof_pairing_required", error.message)
        assertTrue("execution must stop before authentication or dispatch", requests.isEmpty())
    }

    @Test
    fun gatewayAuthenticationDoesNotFollowCrossOriginRedirects() {
        val redirectTarget = java.net.ServerSocket(0).apply { soTimeout = 300 }
        val gateway = java.net.ServerSocket(0)
        val serverFailure = java.util.concurrent.atomic.AtomicReference<Throwable?>(null)
        val server = Thread {
            try {
                gateway.accept().use { socket ->
                    val reader = socket.getInputStream().bufferedReader(Charsets.US_ASCII)
                    while (reader.readLine()?.isNotEmpty() == true) {
                        // Consume request headers only; the client has already written its body.
                    }
                    val response = (
                        "HTTP/1.1 302 Found\r\n" +
                            "Location: http://127.0.0.1:${redirectTarget.localPort}/capture\r\n" +
                            "Content-Length: 0\r\n" +
                            "Connection: close\r\n\r\n"
                        ).toByteArray(Charsets.US_ASCII)
                    socket.getOutputStream().apply {
                        write(response)
                        flush()
                    }
                }
            } catch (error: Throwable) {
                serverFailure.set(error)
            }
        }
        server.start()

        try {
            val transport = NoryxGatewayClient.HttpUrlConnectionTransport(
                baseUrl = "http://127.0.0.1:${gateway.localPort}",
                connectTimeoutMs = 1000,
                readTimeoutMs = 1000,
            )
            val response = transport.request(
                "POST",
                "/v1/session",
                """{"bootstrap_token":"debug-only-token","client_id":"noryx-browser-android"}""",
                "sensitive-test-bearer-token",
            )

            assertEquals(302, response.code)
            server.join(2000)
            assertFalse("origin server should finish", server.isAlive)
            assertEquals(null, serverFailure.get())

            val followedRedirect = try {
                redirectTarget.accept().use { true }
            } catch (_: java.net.SocketTimeoutException) {
                false
            }
            assertFalse("authenticated request must not be forwarded to redirect target", followedRedirect)
        } finally {
            gateway.close()
            redirectTarget.close()
            server.join(2000)
        }
    }

    @Test
    fun executeRejectsResponseBoundToDifferentExecutionId() {
        val body = """{"status":"completed","task_id":"task-1","execution_id":"other-execution","result":"answer","verification":{"valid":true,"stage":"runtime_results"}}"""
        assertEquals("gateway_execution_identity_mismatch", executeError(body))
    }

    @Test
    fun executeDoesNotCoerceStringVerificationBoolean() {
        val body = """{"status":"completed","task_id":"task-1","execution_id":"expected","result":"answer","verification":{"valid":"true","stage":"runtime_results"}}"""
        assertEquals("gateway_result_unverified", executeError(body))
    }

    @Test
    fun executeRejectsMissingTaskIdentityAndVerificationStage() {
        val missingIdentity = """{"status":"completed","execution_id":"expected","result":"answer","verification":{"valid":true,"stage":"runtime_results"}}"""
        val missingStage = """{"status":"completed","task_id":"task-1","execution_id":"expected","result":"answer","verification":{"valid":true,"stage":" "}}"""
        assertEquals("gateway_execution_identity_missing", executeError(missingIdentity))
        assertEquals("gateway_verification_stage_missing", executeError(missingStage))
    }

    @Test
    fun proofPairingSignsExactChallengeAndSendsBoundHeadersWithoutBootstrap() {
        val expectedSessionBody = """{"client_id":"noryx-browser-android"}"""
        val sessionBytes = expectedSessionBody.toByteArray(Charsets.UTF_8)
        val digest = java.security.MessageDigest.getInstance("SHA-256")
            .digest(sessionBytes).joinToString("") { "%02x".format(it) }
        val statement = "proof-statement".toByteArray(Charsets.UTF_8)
        val statementB64 = java.util.Base64.getEncoder().encodeToString(statement)
        var signed: ByteArray? = null
        val signer = object : PrincipalProofSigner {
            override val keyId = "android-install-7"
            override val keyVersion = 3
            override fun sign(statement: ByteArray): ByteArray {
                signed = statement.copyOf()
                return ByteArray(64) { 1 }
            }
        }
        val transport = object : NoryxGatewayClient.Transport {
            override fun request(
                method: String,
                path: String,
                body: String,
                bearerToken: String?,
            ): NoryxGatewayClient.Response {
                assertEquals("POST", method)
                assertEquals("/v1/session/challenge", path)
                assertEquals(null, bearerToken)
                val challengeRequest = org.json.JSONObject(body)
                assertEquals("android-install-7", challengeRequest.getString("key_id"))
                assertEquals(3, challengeRequest.getInt("key_version"))
                assertEquals(
                    expectedSessionBody,
                    String(
                        java.util.Base64.getDecoder().decode(
                            challengeRequest.getString("session_body_b64"),
                        ),
                        Charsets.UTF_8,
                    ),
                )
                return NoryxGatewayClient.Response(
                    200,
                    """{"status":"challenge_issued","challenge_id":"challenge-7","statement_b64":"$statementB64","expires_at":${System.currentTimeMillis() / 1000L + 60},"body_sha256":"$digest"}""",
                )
            }

            override fun requestWithHeaders(
                method: String,
                path: String,
                body: String,
                bearerToken: String?,
                headers: Map<String, String>,
            ): NoryxGatewayClient.Response {
                assertEquals("POST", method)
                assertEquals("/v1/session", path)
                assertEquals(expectedSessionBody, body)
                assertEquals(null, bearerToken)
                assertEquals("challenge-7", headers["X-NORYX7-Challenge-ID"])
                assertEquals(
                    java.util.Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(ByteArray(64) { 1 }),
                    headers["X-NORYX7-Signature"],
                )
                return NoryxGatewayClient.Response(
                    200,
                    """{"session_token":"proof-session","authenticated":true,"client_id":"noryx-browser-android"}""",
                )
            }
        }
        val client = NoryxGatewayClient(
            baseUrl = "https://gateway.example.invalid",
            clientId = "noryx-browser-android",
            transport = transport,
            proofSigner = signer,
        )

        val result = client.authenticate()

        assertTrue(result.authenticated)
        assertEquals("noryx-browser-android", result.clientId)
        assertTrue(signed?.let { statement.contentEquals(it) } == true)
    }

    @Test
    fun proofPairingRejectsChallengeBodyDigestMismatchBeforeSigningOrSession() {
        var signCalls = 0
        var sessionCalls = 0
        val signer = object : PrincipalProofSigner {
            override val keyId = "android-install-8"
            override val keyVersion = 1
            override fun sign(statement: ByteArray): ByteArray {
                signCalls += 1
                return ByteArray(64)
            }
        }
        val transport = object : NoryxGatewayClient.Transport {
            override fun request(
                method: String,
                path: String,
                body: String,
                bearerToken: String?,
            ): NoryxGatewayClient.Response = NoryxGatewayClient.Response(
                200,
                """{"status":"challenge_issued","challenge_id":"challenge-8","statement_b64":"cHJvb2Y=","expires_at":${System.currentTimeMillis() / 1000L + 60},"body_sha256":"${"0".repeat(64)}"}""",
            )

            override fun requestWithHeaders(
                method: String,
                path: String,
                body: String,
                bearerToken: String?,
                headers: Map<String, String>,
            ): NoryxGatewayClient.Response {
                sessionCalls += 1
                return NoryxGatewayClient.Response(200, "{}")
            }
        }
        val client = NoryxGatewayClient(
            baseUrl = "https://gateway.example.invalid",
            clientId = "noryx-browser-android",
            transport = transport,
            proofSigner = signer,
        )
        val error = org.junit.Assert.assertThrows(
            NoryxGatewayClient.GatewayException::class.java,
        ) { client.authenticate() }
        assertEquals("gateway_challenge_body_digest_mismatch", error.message)
        assertEquals(0, signCalls)
        assertEquals(0, sessionCalls)
    }

    @Test
    fun executePreservesCompletedUncommittedStatusWithoutPromotingIt() {
        val body = """{"status":"completed_uncommitted","task_id":"task-1","execution_id":"expected","result":"answer","verification":{"valid":true,"stage":"runtime_results"}}"""
        val result = executeResult(body)
        assertEquals("completed_uncommitted", result.status)
        assertEquals("answer", result.result)
    }

    private fun executeError(responseBody: String): String =
        org.junit.Assert.assertThrows(
            NoryxGatewayClient.GatewayException::class.java,
        ) { executeResult(responseBody) }.message.orEmpty()

    private fun executeResult(responseBody: String): NoryxGatewayClient.ExecuteResult {
        val sessionBytes = """{"client_id":"noryx-browser-android"}""".toByteArray(Charsets.UTF_8)
        val digest = java.security.MessageDigest.getInstance("SHA-256")
            .digest(sessionBytes).joinToString("") { "%02x".format(it) }
        val transport = object : NoryxGatewayClient.Transport {
            override fun request(
                method: String,
                path: String,
                body: String,
                bearerToken: String?,
            ): NoryxGatewayClient.Response = when (path) {
                "/v1/session/challenge" -> NoryxGatewayClient.Response(
                    200,
                    """{"status":"challenge_issued","challenge_id":"challenge-1","statement_b64":"c2lnbmVk","expires_at":${System.currentTimeMillis() / 1000L + 60},"body_sha256":"$digest"}""",
                )
                "/v1/session" -> NoryxGatewayClient.Response(
                    200,
                    """{"session_token":"test-session","authenticated":true,"client_id":"noryx-browser-android"}""",
                )
                "/v1/execute" -> NoryxGatewayClient.Response(200, responseBody)
                else -> throw AssertionError("unexpected gateway path: $path")
            }
        }
        val signer = object : PrincipalProofSigner {
            override val keyId = "android-install-1"
            override val keyVersion = 1
            override fun sign(statement: ByteArray): ByteArray = ByteArray(64) { 7 }
        }
        val client = NoryxGatewayClient(
            baseUrl = "https://gateway.example.invalid",
            clientId = "noryx-browser-android",
            transport = transport,
            proofSigner = signer,
        )
        return client.execute("test task", executionId = "expected")
    }
}
