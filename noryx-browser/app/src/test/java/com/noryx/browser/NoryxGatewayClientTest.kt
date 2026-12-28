package com.noryx.browser

import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class NoryxGatewayClientTest {
    @Test
    fun releaseWithoutProofPairingCredentialFailsBeforeNetworkRequest() {
        var requests = 0
        val client = NoryxGatewayClient(
            baseUrl = "https://gateway.example",
            clientId = "noryx-browser-android",
            transport = object : NoryxGatewayClient.Transport {
                override fun request(
                    method: String,
                    path: String,
                    body: String,
                    bearerToken: String?,
                ): NoryxGatewayClient.Response {
                    requests += 1
                    return NoryxGatewayClient.Response(200, "{}")
                }
            },
        )

        val error = assertThrows(NoryxGatewayClient.GatewayException::class.java) {
            client.authenticate()
        }

        assertEquals("gateway_proof_pairing_required", error.message)
        assertEquals(0, requests)
    }

    @Test
    fun challengeBodyDigestMismatchStopsBeforeSigningOrSessionSubmission() {
        var requests = 0
        var signingCalls = 0
        val signer = object : PrincipalProofSigner {
            override val keyId = "device-key"
            override val keyVersion = 1
            override fun sign(statement: ByteArray): ByteArray {
                signingCalls += 1
                return ByteArray(64)
            }
        }
        val transport = object : NoryxGatewayClient.Transport {
            override fun request(
                method: String,
                path: String,
                body: String,
                bearerToken: String?,
            ): NoryxGatewayClient.Response {
                requests += 1
                val challenge = org.json.JSONObject()
                    .put("status", "challenge_issued")
                    .put("challenge_id", "challenge-1")
                    .put("statement_b64", java.util.Base64.getEncoder().encodeToString("statement".toByteArray()))
                    .put("expires_at", System.currentTimeMillis() / 1000L + 60)
                    .put("body_sha256", "0".repeat(64))
                return NoryxGatewayClient.Response(200, challenge.toString())
            }
        }
        val client = NoryxGatewayClient(
            baseUrl = "https://gateway.example",
            clientId = "noryx-browser-android",
            transport = transport,
            proofSigner = signer,
        )

        val error = assertThrows(NoryxGatewayClient.GatewayException::class.java) {
            client.authenticate()
        }

        assertEquals("gateway_challenge_body_digest_mismatch", error.message)
        assertEquals(1, requests)
        assertEquals(0, signingCalls)
    }

    @Test
    fun malformedSignatureStopsBeforeSessionSubmission() {
        var requests = 0
        var sessionRequests = 0
        val sessionBytes = """{"client_id":"noryx-browser-android"}""".toByteArray(Charsets.UTF_8)
        val digest = java.security.MessageDigest.getInstance("SHA-256")
            .digest(sessionBytes).joinToString("") { "%02x".format(it) }
        val signer = object : PrincipalProofSigner {
            override val keyId = "device-key"
            override val keyVersion = 1
            override fun sign(statement: ByteArray): ByteArray = ByteArray(63)
        }
        val transport = object : NoryxGatewayClient.Transport {
            override fun request(
                method: String,
                path: String,
                body: String,
                bearerToken: String?,
            ): NoryxGatewayClient.Response {
                requests += 1
                if (path == "/v1/session") sessionRequests += 1
                val challenge = org.json.JSONObject()
                    .put("status", "challenge_issued")
                    .put("challenge_id", "challenge-2")
                    .put("statement_b64", java.util.Base64.getEncoder().encodeToString("statement".toByteArray()))
                    .put("expires_at", System.currentTimeMillis() / 1000L + 60)
                    .put("body_sha256", digest)
                return NoryxGatewayClient.Response(200, challenge.toString())
            }
        }
        val client = NoryxGatewayClient(
            baseUrl = "https://gateway.example",
            clientId = "noryx-browser-android",
            transport = transport,
            proofSigner = signer,
        )

        val error = assertThrows(NoryxGatewayClient.GatewayException::class.java) {
            client.authenticate()
        }

        assertEquals("gateway_proof_signature_invalid", error.message)
        assertEquals(1, requests)
        assertEquals(0, sessionRequests)
    }
    @Test
    fun validChallengeSignsExactSessionBodyAndSubmitsBoundProofHeaders() {
        var requests = 0
        var signingCalls = 0
        var submittedHeaders: Map<String, String>? = null
        val statement = "noryx7-proof-statement".toByteArray()
        val signature = ByteArray(64) { (it + 1).toByte() }
        val signer = object : PrincipalProofSigner {
            override val keyId = "enrolled-device-key"
            override val keyVersion = 3
            override fun sign(value: ByteArray): ByteArray {
                signingCalls += 1
                assertEquals(statement.toList(), value.toList())
                return signature
            }
        }
        val transport = object : NoryxGatewayClient.Transport {
            override fun request(
                method: String,
                path: String,
                body: String,
                bearerToken: String?,
            ): NoryxGatewayClient.Response {
                requests += 1
                assertEquals("POST", method)
                assertEquals("/v1/session/challenge", path)
                val challengeRequest = org.json.JSONObject(body)
                assertEquals("enrolled-device-key", challengeRequest.getString("key_id"))
                assertEquals(3, challengeRequest.getInt("key_version"))
                val exactSessionBytes = java.util.Base64.getDecoder()
                    .decode(challengeRequest.getString("session_body_b64"))
                val digest = java.security.MessageDigest.getInstance("SHA-256")
                    .digest(exactSessionBytes).joinToString("") { "%02x".format(it) }
                return NoryxGatewayClient.Response(
                    200,
                    org.json.JSONObject()
                        .put("status", "challenge_issued")
                        .put("challenge_id", "challenge-valid")
                        .put("statement_b64", java.util.Base64.getEncoder().encodeToString(statement))
                        .put("expires_at", System.currentTimeMillis() / 1000L + 60)
                        .put("body_sha256", digest)
                        .toString(),
                )
            }

            override fun requestWithHeaders(
                method: String,
                path: String,
                body: String,
                bearerToken: String?,
                headers: Map<String, String>,
            ): NoryxGatewayClient.Response {
                requests += 1
                submittedHeaders = headers
                assertEquals("POST", method)
                assertEquals("/v1/session", path)
                assertEquals(null, bearerToken)
                assertEquals("noryx-browser-android", org.json.JSONObject(body).getString("client_id"))
                return NoryxGatewayClient.Response(
                    200,
                    org.json.JSONObject()
                        .put("status", "session_issued")
                        .put("client_id", "noryx-browser-android")
                        .put("authenticated", true)
                        .put("session_token", "opaque-session-token")
                        .toString(),
                )
            }
        }
        val client = NoryxGatewayClient(
            baseUrl = "https://gateway.example",
            clientId = "noryx-browser-android",
            transport = transport,
            proofSigner = signer,
        )

        val result = client.authenticate()

        assertEquals(true, result.authenticated)
        assertEquals("noryx-browser-android", result.clientId)
        assertEquals(2, requests)
        assertEquals(1, signingCalls)
        assertEquals("challenge-valid", submittedHeaders?.get("X-NORYX7-Challenge-ID"))
        assertEquals(
            java.util.Base64.getUrlEncoder().withoutPadding().encodeToString(signature),
            submittedHeaders?.get("X-NORYX7-Signature"),
        )
    }

}
