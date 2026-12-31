package com.tahakelley.dis.data

import kotlin.math.roundToInt

/**
 * Turns yt-dlp's raw formats into the quality lists shown on the Home tab.
 * Pure Kotlin (no Android imports) so it is covered by JVM unit tests.
 *
 * Mirrors the desktop app's selection rules: for every resolution pick the
 * best video stream (fps, then H.264 > AV1 > VP9, then bitrate), pair it with
 * the best matching audio stream, and offer 4K/2K badges and 50fps+ labels.
 */
object FormatMatcher {

    private const val BEST_ID = "best"
    private const val BEST_SELECTOR = "bestvideo+bestaudio/best"

    fun buildOptions(formats: List<RawFormat>, durationSec: Int): Pair<List<FormatOption>, List<FormatOption>> {
        val usable = formats.filter { it.formatId != null && isUsable(it) }
        val audioOnly = usable.filter { vc(it).isEmpty() && ac(it).isNotEmpty() }
        val videoOnly = usable.filter { vc(it).isNotEmpty() && ac(it).isEmpty() }
        val progressive = usable.filter { vc(it).isNotEmpty() && ac(it).isNotEmpty() }

        val videoOptions = ArrayList<FormatOption>()
        videoOptions += bestOption()

        val heights = (videoOnly + progressive)
            .map { it.height }
            .filter { it >= 120 }
            .distinct()
            .sortedDescending()

        val audioForExt = HashMap<String, RawFormat?>()
        for (h in heights) {
            val only = videoOnly.filter { it.height == h }
            val video: RawFormat
            var audio: RawFormat? = null
            if (only.isNotEmpty()) {
                video = only.sortedWith(
                    compareByDescending<RawFormat> { it.fps }
                        .thenByDescending { codecRank(vc(it)) }
                        .thenByDescending { it.tbr }
                ).first()
                val vext = (video.ext ?: "mp4").lowercase()
                audio = audioForExt.getOrPut(vext) {
                    pickAudioForVideo(audioOnly, vext)
                }
            } else {
                video = progressive.filter { it.height == h }.sortedWith(
                    compareByDescending<RawFormat> { codecRank(vc(it)) }
                        .thenByDescending { it.tbr }
                ).first()
            }

            val vid = video.formatId!!
            val fps = video.fps
            val fpsInt = fps.roundToInt()
            val title = "${h}p" + if (fpsInt >= 50) "$fpsInt" else ""
            val videoExt = (video.ext ?: "mp4").lowercase()
            val codecName = codecName(vc(video))

            var selector: String
            var ext: String
            var mergeFormat: String? = null
            var noAudio = false
            var size: Long?

            if (only.isNotEmpty()) {
                if (audio != null) {
                    selector = "$vid+${audio.formatId!!}"
                    ext = mergedExt(videoExt, (audio.ext ?: "m4a").lowercase())
                    if (ext == "mp4" || ext == "webm") mergeFormat = ext
                    val vs = sizeOf(video, durationSec)
                    val aS = sizeOf(audio, durationSec)
                    size = when {
                        vs != null && aS != null -> vs + aS
                        vs != null -> vs
                        else -> null
                    }
                } else {
                    // Video-only streams with no audio companion: ask yt-dlp for bestaudio.
                    selector = "$vid+bestaudio/$vid"
                    ext = videoExt
                    size = sizeOf(video, durationSec)
                }
            } else {
                selector = vid
                ext = videoExt
                size = sizeOf(video, durationSec)
            }

            val parts = ArrayList<String>()
            parts += ext.uppercase()
            parts += codecName
            size?.let { parts += "~${formatSize(it)}" }
            var sub = parts.joinToString(" · ")
            if (noAudio) sub = "no sound · $sub"

            var badge = when {
                h >= 2160 -> "4K"
                h >= 1440 -> "2K"
                else -> null
            }
            val hasAudio = only.isEmpty() || audio != null
            videoOptions += FormatOption(
                id = "video-$h",
                kind = FormatKind.VIDEO,
                title = title,
                sub = sub,
                selector = selector,
                ext = ext,
                mergeFormat = mergeFormat,
                height = h,
                fps = fpsInt,
                badge = badge,
                estimatedSize = size,
                audioOnlyVideo = !hasAudio,
            )
        }

        // Audio-only options: MP3 (3 bitrates), native M4A, lossless WAV.
        val audioOptions = ArrayList<FormatOption>()
        val bestAudio = pickBestAudio(audioOnly, preferM4a = false)
        val m4aAudio = pickBestAudio(audioOnly, preferM4a = true)
        if (bestAudio != null) {
            val bid = bestAudio.formatId!!
            for ((kbps, desc) in listOf(
                Pair(320, "Maximum quality · cover art"),
                Pair(192, "Balanced quality · cover art"),
                Pair(128, "Compact size · cover art"),
            )) {
                val est = if (durationSec > 0) kbps * 1000L / 8L * durationSec else null
                audioOptions += FormatOption(
                    id = "mp3-$kbps",
                    kind = FormatKind.AUDIO,
                    title = "MP3 · $kbps kbps",
                    sub = if (est != null) desc + " · ~" + formatSize(est) else desc,
                    selector = bid,
                    ext = "mp3",
                    audioTarget = AudioTarget.MP3,
                    audioBitrateKbps = kbps,
                    estimatedSize = est,
                )
            }
            if (m4aAudio != null) {
                val mid = m4aAudio.formatId!!
                val est = sizeOf(m4aAudio, durationSec)
                val abr = abrOf(m4aAudio).roundToInt()
                val sub = buildString {
                    append("Original quality · no re-encode")
                    if (abr > 0) append(" · $abr kbps")
                    if (est != null) append(" · ~").append(formatSize(est))
                }
                audioOptions += FormatOption(
                    id = "m4a",
                    kind = FormatKind.AUDIO,
                    title = "M4A · AAC",
                    sub = sub,
                    selector = mid,
                    ext = "m4a",
                    audioTarget = AudioTarget.M4A,
                    estimatedSize = est,
                )
            }
            val estWav = if (durationSec > 0) durationSec * 44100L * 2L * 2L else null
            audioOptions += FormatOption(
                id = "wav",
                kind = FormatKind.AUDIO,
                title = "WAV · Lossless",
                sub = buildString {
                    append("Uncompressed 16-bit PCM · large file")
                    if (estWav != null) append(" · ~").append(formatSize(estWav))
                },
                selector = bid,
                ext = "wav",
                audioTarget = AudioTarget.WAV,
                estimatedSize = estWav,
            )
        }

        return videoOptions to audioOptions
    }

    private fun bestOption() = FormatOption(
        id = BEST_ID,
        kind = FormatKind.VIDEO,
        title = "Best available",
        sub = "Highest quality with sound · merged automatically",
        selector = BEST_SELECTOR,
        ext = "",
    )

    // ---- helpers -----------------------------------------------------------

    fun vc(f: RawFormat): String = (f.vcodec ?: "").trim().lowercase().let { if (it == "none") "" else it }

    fun ac(f: RawFormat): String = (f.acodec ?: "").trim().lowercase().let { if (it == "none") "" else it }

    fun isUsable(f: RawFormat): Boolean {
        if (f.formatNote.equals("storyboard", ignoreCase = true)) return false
        if ((f.ext ?: "").lowercase() == "mhtml") return false
        if (f.url.isNullOrBlank()) return false
        return true
    }

    fun codecName(codec: String): String {
        val c = codec.lowercase()
        return when {
            c.startsWith("avc") || "h264" in c || "avc1" in c -> "H.264"
            c.startsWith("av01") || c.startsWith("av1") -> "AV1"
            c.startsWith("vp9") || c.startsWith("vp09") -> "VP9"
            c.startsWith("vp8") -> "VP8"
            c.startsWith("hev") || c.startsWith("hvc") || c.startsWith("h265") -> "H.265"
            else -> "Video"
        }
    }

    fun codecRank(codec: String): Int {
        val c = codec.lowercase()
        return when {
            c.startsWith("avc") || "avc1" in c -> 3
            c.startsWith("av01") || c.startsWith("av1") -> 2
            c.startsWith("vp9") || c.startsWith("vp09") -> 1
            else -> 0
        }
    }

    fun abrOf(f: RawFormat): Float = if (f.abr > 0f) f.abr else f.tbr

    fun pickAudioForVideo(audioOnly: List<RawFormat>, videoExt: String): RawFormat? {
        if (audioOnly.isEmpty()) return null
        val aac = audioOnly.filter { it.ext == "m4a" && ac(it).startsWith("mp4a") }
        val opus = audioOnly.filter { it.ext == "webm" && "opus" in ac(it) }
        return when (videoExt) {
            "mp4" -> {
                val pool = aac.ifEmpty { audioOnly.filter { it.ext == "m4a" } }
                    .ifEmpty { opus }
                    .ifEmpty { audioOnly }
                pool.maxWithOrNull(
                    compareBy<RawFormat> { if (ac(it).startsWith("mp4a.40.2")) 1 else 0 }
                        .thenBy { abrOf(it) }
                )
            }
            "webm" -> {
                val pool = opus.ifEmpty { audioOnly.filter { it.ext == "webm" } }
                    .ifEmpty { aac }
                    .ifEmpty { audioOnly }
                pool.maxByOrNull { abrOf(it) }
            }
            else -> audioOnly.maxByOrNull { abrOf(it) }
        }
    }

    fun pickBestAudio(audioOnly: List<RawFormat>, preferM4a: Boolean): RawFormat? {
        if (audioOnly.isEmpty()) return null
        val pool = audioOnly.filter { ac(it) !in setOf("ac-3", "ec-3", "eac3") }.ifEmpty { audioOnly }
        if (preferM4a) {
            val m4a = pool.filter { it.ext == "m4a" && ac(it).startsWith("mp4a") }
            if (m4a.isNotEmpty()) {
                return m4a.maxWithOrNull(
                    compareBy<RawFormat> { if (ac(it).startsWith("mp4a.40.2")) 1 else 0 }
                        .thenBy { abrOf(it) }
                )
            }
        }
        return pool.maxWithOrNull(
            compareBy<RawFormat> { a ->
                val codec = ac(a)
                when {
                    codec.startsWith("mp4a.40.2") -> 2
                    codec.startsWith("mp4a") || "opus" in codec -> 1
                    else -> 0
                }
            }.thenBy { abrOf(it) }
        )
    }

    fun mergedExt(videoExt: String, audioExt: String): String {
        val ve = videoExt.lowercase()
        val ae = audioExt.lowercase()
        return when {
            ve == "mp4" && (ae == "m4a" || ae == "mp4") -> "mp4"
            ve == "webm" && ae == "webm" -> "webm"
            (ve == "mp4" || ve == "m4a") && (ae == "mp4" || ae == "m4a") -> "mp4"
            else -> "mkv"
        }
    }

    fun sizeOf(f: RawFormat, durationSec: Int): Long? {
        if (f.fileSize > 0) return f.fileSize
        if (f.fileSizeApprox > 0) return f.fileSizeApprox
        if (f.tbr > 0f && durationSec > 0) {
            return (f.tbr * 1000.0 / 8.0 * durationSec).toLong()
        }
        return null
    }

    /** Compact size label matching the desktop app (1.2 MB, 506 KB, 970 MB...). */
    fun formatSize(n: Long): String {
        if (n <= 0) return ""
        val kb = 1024.0
        val mb = kb * 1024.0
        val gb = mb * 1024.0
        return when {
            n >= gb -> String.format(java.util.Locale.US, "%.2f GB", n / gb)
            n >= mb -> String.format(java.util.Locale.US, "%.1f MB", n / mb)
            n >= kb -> String.format(java.util.Locale.US, "%.0f KB", n / kb)
            else -> "$n B"
        }
    }
}
