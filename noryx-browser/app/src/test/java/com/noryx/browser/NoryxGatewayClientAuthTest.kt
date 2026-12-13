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
                        "HTTP/1.1 302 Found\\r\\n" +
                            "Location: http://127.0.0.1:${redirectTarget.localPort}/capture\\r\\n" +
                            "Content-Length: 0\\r\\n" +
                            "Connection: close\\r\\n\\r\\n"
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
            val client = NoryxGatewayClient(
                baseUrl = "http://127.0.0.1:${gateway.localPort}",
                bootstrapToken = "debug-only-token",
                clientId = "noryx-browser-android",
                connectTimeoutMs = 1000,
                readTimeoutMs = 1000,
            )
            val error = org.junit.Assert.assertThrows(
                NoryxGatewayClient.GatewayException::class.java,
            ) {
                client.authenticate()
            }

            assertEquals("gateway_auth_failed:302", error.message)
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
}
