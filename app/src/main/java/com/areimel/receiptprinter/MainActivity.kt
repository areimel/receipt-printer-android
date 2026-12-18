package com.areimel.receiptprinter

import android.content.Intent
import android.net.Uri
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.runtime.CompositionLocalProvider
import androidx.core.content.IntentCompat
import com.areimel.receiptprinter.ui.AppShell
import com.areimel.receiptprinter.ui.LocalAppContainer
import com.areimel.receiptprinter.ui.ReceiptPrinterTheme

class MainActivity : ComponentActivity() {
    private val container: AppContainer
        get() = (application as ReceiptApp).container

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        // After a rotation the same intent comes back; the picture was already taken the first time.
        if (savedInstanceState == null) takeSharedImage(intent)
        setContent {
            CompositionLocalProvider(LocalAppContainer provides container) {
                ReceiptPrinterTheme {
                    AppShell()
                }
            }
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        takeSharedImage(intent)
    }

    /** "Share to Receipt Printer": hand the picture to the Photo tab, which AppShell then opens. */
    private fun takeSharedImage(intent: Intent?) {
        if (intent?.action != Intent.ACTION_SEND) return
        if (intent.type?.startsWith("image/") != true) return
        val uri = IntentCompat.getParcelableExtra(intent, Intent.EXTRA_STREAM, Uri::class.java) ?: return
        container.incomingImage.value = uri
    }
}
