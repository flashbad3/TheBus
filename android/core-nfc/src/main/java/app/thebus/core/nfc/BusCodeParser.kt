package app.thebus.core.nfc

import android.content.Intent
import android.nfc.NdefMessage
import android.nfc.NfcAdapter
import android.nfc.tech.Ndef
import java.net.URI

object BusCodeParser {
    private val pathRegex = Regex(""".*/b/([^/?#]+)""")

    fun fromIntent(intent: Intent?): String? {
        if (intent == null) return null
        intent.dataString?.let { uri ->
            pathRegex.find(uri)?.groupValues?.getOrNull(1)?.let { return it }
            if (uri.startsWith("thebus://b/")) return uri.removePrefix("thebus://b/")
        }
        val raw = intent.getParcelableArrayExtra(NfcAdapter.EXTRA_NDEF_MESSAGES) ?: return null
        val msg = raw.firstOrNull() as? NdefMessage ?: return null
        val payload = msg.records.firstOrNull()?.payload ?: return null
        // Skip language code prefix for well-known text; try URI record as UTF-8 string
        val text = runCatching { String(payload, Charsets.UTF_8) }.getOrNull() ?: return null
        pathRegex.find(text)?.groupValues?.getOrNull(1)?.let { return it }
        val cleaned = text.trim().filter { !it.isISOControl() }
        return cleaned.takeIf { it.isNotBlank() && it.length <= 64 }
    }

    fun fromDeepLink(uri: String): String? =
        pathRegex.find(uri)?.groupValues?.getOrNull(1)
            ?: URI(uri).path?.substringAfterLast('/')?.takeIf { it.isNotBlank() }
}
