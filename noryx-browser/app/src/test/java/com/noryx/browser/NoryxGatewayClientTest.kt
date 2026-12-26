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
}
