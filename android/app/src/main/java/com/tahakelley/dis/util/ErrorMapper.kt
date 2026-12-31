package com.tahakelley.dis.util

/** A short, user-facing error. */
data class FriendlyError(val kind: String, val title: String, val detail: String)

/**
 * Turns yt-dlp / Android error text into friendly messages, without leaking
 * stack traces or ANSI escape codes into the UI. Pure JVM, unit tested.
 */
object ErrorMapper {

    private val ANSI = Regex("\u001B\\[[0-9;]*m")

    fun classify(raw: String?): FriendlyError {
        val text = clean(raw)
        val lower = text.lowercase()

        if (text.isBlank()) return generic()
        return when {
            containsAny(
                lower,
                "sign in to confirm you're not a bot", "not a bot", "confirm you're not a bot",
                "sign in to confirm that you're not a bot"
            ) -> FriendlyError(
                "bot",
                "YouTube wants to verify you're human.",
                "YouTube is blocking requests from this network right now. Try again later or switch to another network."
            )

            containsAny(lower, "age-restricted", "confirm your age", "inappropriate for some users") ->
                FriendlyError(
                    "age",
                    "This video is age-restricted.",
                    "YouTube asks for a signed-in account before it shares age-restricted videos. DiS never asks for your account."
                )

            containsAny(lower, "members-only", "join this channel", "channel members") ->
                FriendlyError("members", "This video is for channel members only.", "Only public videos can be downloaded.")

            containsAny(lower, "private video", "this video is private") ->
                FriendlyError("private", "This video is private.", "Only public videos can be downloaded.")

            containsAny(lower, "live event will begin", "premieres in", "this live event will begin") ->
                FriendlyError("premiere", "This video hasn't started yet.", "Wait until the premiere or live event is available, then try again.")

            containsAny(lower, "video unavailable", "is not available", "has been removed", "no longer available", "removed by the uploader", "account associated with this video has been terminated") ->
                FriendlyError("unavailable", "This video isn't available.", "It may be private, removed or blocked by YouTube.")

            containsAny(lower, "not available in your country", "blocked it in your country", "blocked it in your region", "geo-restricted") ->
                FriendlyError("region", "Not available in your country.", "The uploader or YouTube blocks this video where you are.")

            containsAny(lower, "requested format is not available") ->
                FriendlyError("format", "That quality isn't available.", "Pick another quality or try Best available.")

            containsAny(lower, "unsupported url", "is not a valid url") ->
                FriendlyError("unsupported", "That link isn't supported.", "Paste a link to a single YouTube video.")

            containsAny(lower, "playlist", "does not support playlists") && containsAny(lower, "not a playlist") ->
                FriendlyError("input", "That looks like a playlist link.", "Paste a link to a single YouTube video.")

            containsAny(
                lower,
                "no space left on device", "enospc", "insufficient storage", "not enough space"
            ) -> FriendlyError(
                "storage",
                "Your device is out of storage.",
                "Free up some space, then try the download again."
            )

            containsAny(lower, "eacces", "permission denied", "read-only file system") ->
                FriendlyError("storage", "Couldn't save the file.", "Check free space and try again.")

            containsAny(
                lower,
                "unable to download webpage", "network is unreachable", "getaddrinfo failed",
                "name or service not known", "nodename nor servname", "failed to resolve",
                "unknownhostexception", "connectexception", "sockettimeoutexception",
                "timeout", "timed out", "no address associated with hostname",
                "network is down", "airplane"
            ) -> FriendlyError(
                "network",
                "Couldn't reach YouTube.",
                "Check your internet connection and try again."
            )

            containsAny(lower, "http error 429", "too many requests") ->
                FriendlyError("network", "YouTube is asking us to slow down.", "Wait a minute, then try again.")

            containsAny(lower, "ffmpeg", "ffprobe") ->
                FriendlyError(
                    "format",
                    "FFmpeg couldn't finish this file.",
                    "Try another quality or format. Original MP4 and M4A usually work best."
                )

            containsAny(lower, "http error 403", "forbidden") ->
                FriendlyError(
                    "format",
                    "YouTube refused the request (403).",
                    "Try again in a moment, or check for an engine update in Settings."
                )

            else -> generic(text)
        }
    }

    fun clean(raw: String?): String {
        if (raw == null) return ""
        val noAnsi = ANSI.replace(raw, "")
        val lines = noAnsi.split('\n')
            .map { it.trim() }
            .filter { it.isNotEmpty() }
        // Prefer yt-dlp's own "ERROR:" line when present: it is the human summary.
        val err = lines.lastOrNull { it.startsWith("ERROR:", ignoreCase = true) }
        val base = err ?: lines.firstOrNull().orEmpty()
        return base.replace(Regex("^ERROR:\\s*", RegexOption.IGNORE_CASE), "")
            .replace(Regex("\\s+"), " ")
            .trim()
    }

    private fun generic(clean: String = ""): FriendlyError =
        FriendlyError("generic", "Download failed.", clean.take(220).ifEmpty { "Something went wrong. Please try again." })

    private fun containsAny(haystack: String, vararg needles: String): Boolean =
        needles.any { haystack.contains(it) }
}
