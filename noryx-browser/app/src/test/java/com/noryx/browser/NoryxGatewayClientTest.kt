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
            bootstrapToken = "",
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
}
