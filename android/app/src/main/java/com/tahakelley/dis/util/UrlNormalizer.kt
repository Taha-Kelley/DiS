package com.tahakelley.dis.util

/**
 * Extracts a YouTube URL (or bare 11-character video id) from pasted text.
 * Mirrors `normalize_url` in the desktop app.
 */
object UrlNormalizer {

    private val URL_RE = Regex("https?://[^\\s<>\"']+", RegexOption.IGNORE_CASE)
    private val ID_RE = Regex("^[A-Za-z0-9_-]{11}$")
    private val BARE_HOST_RE = Regex("^(www\\.|m\\.|music\\.)?(youtube\\.com|youtu\\.be)/", RegexOption.IGNORE_CASE)
    private val TRAILING = charArrayOf('.', ',', ')', ';', ']', '}', '"', '\'')

    /** Returns a normalised URL, or null when the text doesn't contain one. */
    fun normalize(text: String?): String? {
        val raw = text?.trim().orEmpty()
        if (raw.isEmpty()) return null
        URL_RE.find(raw)?.let { m ->
            return m.value.trimEnd(*TRAILING)
        }
        if (ID_RE.matches(raw)) return "https://www.youtube.com/watch?v=$raw"
        if (BARE_HOST_RE.containsMatchIn(raw)) return "https://$raw"
        return null
    }
}
