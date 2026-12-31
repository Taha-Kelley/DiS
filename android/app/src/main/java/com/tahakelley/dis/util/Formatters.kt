package com.tahakelley.dis.util

import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import kotlin.math.abs

/** Pure-JVM text helpers shared by the UI and the engine. */
object Formatters {

    fun humanSize(bytes: Long?): String {
        if (bytes == null || bytes <= 0L) return ""
        val kb = 1024.0
        val mb = kb * 1024.0
        val gb = mb * 1024.0
        return when {
            bytes >= gb -> String.format(Locale.US, "%.2f GB", bytes / gb)
            bytes >= mb -> String.format(Locale.US, "%.1f MB", bytes / mb)
            bytes >= kb -> String.format(Locale.US, "%.0f KB", bytes / kb)
            else -> "$bytes B"
        }
    }

    fun humanDuration(seconds: Int): String {
        val s = seconds.coerceAtLeast(0)
        val h = s / 3600
        val m = (s % 3600) / 60
        val sec = s % 60
        return if (h > 0) String.format(Locale.US, "%d:%02d:%02d", h, m, sec)
        else String.format(Locale.US, "%d:%02d", m, sec)
    }

    fun formatViews(n: Long?): String {
        if (n == null || n <= 0L) return ""
        return when {
            n >= 1_000_000_000L -> String.format(Locale.US, "%.1fB views", n / 1_000_000_000.0)
            n >= 1_000_000L -> {
                val v = n / 1_000_000.0
                if (v < 100) String.format(Locale.US, "%.1fM views", v)
                else String.format(Locale.US, "%.0fM views", v)
            }
            n >= 1_000L -> {
                val v = n / 1_000.0
                if (v < 100) String.format(Locale.US, "%.1fK views", v)
                else String.format(Locale.US, "%.0fK views", v)
            }
            else -> "$n views"
        }
    }

    fun formatDate(yyyymmdd: String?): String {
        if (yyyymmdd.isNullOrBlank() || yyyymmdd.length != 8) return ""
        return try {
            val d = SimpleDateFormat("yyyyMMdd", Locale.US).parse(yyyymmdd) ?: return ""
            SimpleDateFormat("MMM d, yyyy", Locale.US).format(d)
        } catch (_: Exception) {
            ""
        }
    }

    fun formatEta(seconds: Long): String {
        if (seconds <= 0L) return ""
        return humanDuration(seconds.toInt())
    }

    fun formatTimestamp(millis: Long): String =
        SimpleDateFormat("MMM d, yyyy · HH:mm", Locale.US).format(Date(millis))

    /**
     * Makes a title safe for the file systems yt-dlp writes to. Keeps letters
     * from every language, digits, spaces and common punctuation.
     */
    fun safeFileName(title: String, maxLength: Int = 110): String {
        var name = title
            .replace(Regex("[\\\\/:*?\"<>|\\p{Cntrl}]"), " ")
            .replace(Regex("\\s+"), " ")
            .trim()
            .trimEnd('.', ' ')
        // Avoid Windows device names and empty names.
        if (name.isEmpty()) name = "video"
        if (name.length > maxLength) name = name.substring(0, maxLength).trim()
        if (name.matches(Regex("(?i)(con|prn|aux|nul|com[1-9]|lpt[1-9])"))) name = "_$name"
        return name.ifEmpty { "video" }
    }

    /** Rough progress speed label: "3.4 MB/s". */
    fun bytesPerSecond(bytesPerSec: Double): String {
        if (bytesPerSec <= 0.0) return ""
        return humanSize(abs(bytesPerSec).toLong()) + "/s"
    }
}
