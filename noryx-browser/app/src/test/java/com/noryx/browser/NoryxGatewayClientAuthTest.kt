package com.noryx.browser

import org.junit.Assert.assertEquals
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
            bootstrapToken = "",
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
            bootstrapToken = " ",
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
}
