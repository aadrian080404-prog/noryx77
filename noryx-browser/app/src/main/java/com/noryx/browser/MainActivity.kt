package com.noryx.browser

import android.content.Intent
import android.os.Bundle
import android.view.View
import android.widget.EditText
import android.widget.LinearLayout
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import com.noryx.browser.databinding.ActivityMainBinding
import java.util.concurrent.ExecutorService
import java.util.concurrent.Executors

class MainActivity : AppCompatActivity() {
    private lateinit var binding: ActivityMainBinding
    private lateinit var controller: BrowserController
    private lateinit var gatewayExecutor: ExecutorService
    private var gatewayClient: NoryxGatewayClient? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        binding = ActivityMainBinding.inflate(layoutInflater)
        setContentView(binding.root)
        gatewayExecutor = Executors.newSingleThreadExecutor()

        configureWebView()
        controller = BrowserController(binding.webView)

        binding.back.setOnClickListener { controller.goBack() }
        binding.forward.setOnClickListener { controller.goForward() }
        binding.reload.setOnClickListener {
            clearError()
            controller.reload()
        }
        binding.home.setOnClickListener {
            clearError()
            controller.loadHome()
        }
        binding.retry.setOnClickListener {
            clearError()
            controller.reload()
        }
        binding.tabs.setOnClickListener { showGatewayDialog() }
        binding.tabs.contentDescription = "NORYX7 Gateway"
        configureDebugTestLab()

        binding.address.setOnEditorActionListener { _, _, _ ->
            clearError()
            try {
                controller.navigateInput(binding.address.text.toString())
            } catch (_: IllegalArgumentException) {
                showError()
            }
            true
        }

        if (savedInstanceState == null) controller.loadHome()
        updateNavigationState()
    }

    private fun configureDebugTestLab() {
        if (!BuildConfig.DEBUG) return
        val id = resources.getIdentifier("debugTestLab", "id", packageName)
        if (id == 0) return
        findViewById<View>(id)?.setOnClickListener {
            startActivity(
                Intent(
                    this,
                    Class.forName("com.noryx.browser.testlab.TestLabActivity"),
                ),
            )
        }
    }

    private fun showGatewayDialog() {
        val input = EditText(this).apply {
            hint = "Scrivi una richiesta per NORYX7"
            minLines = 3
            maxLines = 6
            setPadding(32, 24, 32, 24)
        }
        val container = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(24, 0, 24, 0)
            addView(input)
        }
        val dialog = AlertDialog.Builder(this)
            .setTitle("NORYX7 Gateway")
            .setMessage("Richiesta → Gateway → Runtime → esito e stato del commit")
            .setView(container)
            .setNegativeButton("Annulla", null)
            .setPositiveButton("Invia", null)
            .create()

        dialog.setOnShowListener {
            dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener {
                val text = input.text.toString().trim()
                if (text.isEmpty()) {
                    input.error = "Inserisci una richiesta"
                    return@setOnClickListener
                }
                dialog.getButton(AlertDialog.BUTTON_POSITIVE).isEnabled = false
                input.isEnabled = false
                executeGatewayRequest(text, dialog)
            }
        }
        dialog.show()
    }

    private fun executeGatewayRequest(text: String, dialog: AlertDialog) {
        gatewayExecutor.execute {
            try {
                val client = gatewayClient ?: createGatewayClient().also { gatewayClient = it }
                val result = client.execute(text)
                runOnUiThread {
                    dialog.dismiss()
                    val statusNote = if (result.status == "completed_uncommitted") {
                        "Stato: risposta prodotta, ma non committata. Non è stata registrata come stato persistente verificato."
                    } else {
                        "Stato: ${result.status}"
                    }
                    AlertDialog.Builder(this)
                        .setTitle("NORYX7 — Risposta")
                        .setMessage("${result.result}\n\n$statusNote")
                        .setPositiveButton("OK", null)
                        .show()
                }
            } catch (error: Exception) {
                runOnUiThread {
                    dialog.dismiss()
                    AlertDialog.Builder(this)
                        .setTitle("Gateway rifiutato")
                        .setMessage(error.message ?: "Impossibile completare la richiesta.")
                        .setPositiveButton("OK", null)
                        .show()
                }
            }
        }
    }

    private fun createGatewayClient(): NoryxGatewayClient = NoryxGatewayClient(
        baseUrl = getString(R.string.noryx_gateway_url),
        clientId = getString(R.string.noryx_gateway_client_id),
    )

    private fun configureWebView() {
        binding.webView.settings.javaScriptEnabled = true
        binding.webView.settings.domStorageEnabled = true
        binding.webView.settings.allowFileAccess = false
        binding.webView.settings.allowContentAccess = false
        binding.webView.settings.mixedContentMode =
            android.webkit.WebSettings.MIXED_CONTENT_NEVER_ALLOW
        binding.webView.webViewClient = NoryxWebViewClient(
            onNavigationChanged = { state ->
                runOnUiThread {
                    binding.address.setText(state.url)
                    binding.back.isEnabled = state.canGoBack
                    binding.forward.isEnabled = state.canGoForward
                }
            },
            onError = { runOnUiThread { showError() } },
        )
        binding.webView.webChromeClient = NoryxWebChromeClient { progress ->
            binding.progress.progress = progress
            binding.progress.visibility = if (progress < 100) View.VISIBLE else View.GONE
        }
    }

    private fun updateNavigationState() {
        binding.back.isEnabled = binding.webView.canGoBack()
        binding.forward.isEnabled = binding.webView.canGoForward()
        binding.address.setText(binding.webView.url.orEmpty())
    }

    private fun showError() { binding.errorPanel.visibility = View.VISIBLE }

    private fun clearError() {
        binding.errorPanel.visibility = View.GONE
        binding.address.error = null
    }

    override fun onSaveInstanceState(outState: Bundle) {
        binding.webView.saveState(outState)
        super.onSaveInstanceState(outState)
    }

    override fun onRestoreInstanceState(savedInstanceState: Bundle) {
        super.onRestoreInstanceState(savedInstanceState)
        binding.webView.restoreState(savedInstanceState)
        updateNavigationState()
    }

    override fun onDestroy() {
        gatewayExecutor.shutdownNow()
        binding.webView.stopLoading()
        binding.webView.destroy()
        super.onDestroy()
    }
}
