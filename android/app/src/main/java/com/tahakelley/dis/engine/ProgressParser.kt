package com.tahakelley.dis.engine

import com.tahakelley.dis.data.FormatKind

enum class Stage { STARTING, VIDEO, AUDIO, MERGING, CONVERTING, FINISHING, DONE }

/** Everything the Home card needs to render progress for one yt-dlp line. */
data class ProgressSnapshot(
    val percent: Int,
    val stage: Stage,
    val speed: String = "",
    val eta: String = "",
    val sizeText: String = "",
    val finalPath: String? = null,
    val destination: String? = null,
)

/**
 * Incrementally parses yt-dlp stdout lines (as delivered by
 * youtubedl-android's progress callback) into a smooth 0..100 progress value
 * and a meaningful stage. Pure Kotlin, covered by unit tests.
 */
class ProgressParser(
    private val kind: FormatKind,
    private val expectTwoStreams: Boolean,
    private val willConvertAudio: Boolean,
    private val audioTarget: String? = null,
) {
    var stage: Stage = Stage.STARTING
        private set
    var finalPath: String? = null
        private set

    private var streamPercent = 0f
    private var destinations = 0
    private var lastPercent = 0
    private var lastSpeed = ""
    private var lastEta = ""
    private var lastSize = ""

    companion object {
        private val DEST_RE = Regex("""^\[download]\s+Destination:\s+(.+)$""")
        private val PROGRESS_RE = Regex(
            """^\[download]\s+(\d+(?:\.\d+)?)%\s+of\s+~?\s*([0-9.]+\s*[A-Za-z]+)(?:\s+at\s+([0-9.]+\s*[A-Za-z]+/s))?(?:\s+ETA\s+([0-9:]+|Unknown))?(?:\s+\(frag.*\))?\s*$"""
        )
        private val IN_TIME_RE = Regex("""^\[download]\s+(\d+(?:\.\d+)?)%\s+of\s+~?\s*([0-9.]+\s*[A-Za-z]+)\s+in\s+([0-9:]+)""")
        private val MERGE_RE = Regex("""^\[Merger]\s+Merging formats into\s+"(.+)"$""")
        private val EXTRACT_RE = Regex("""^\[ExtractAudio]\s+Destination:\s+(.+)$""")
        private val ALREADY_RE = Regex("""^\[download]\s+(.+?)\s+has already been downloaded""")
        private val FFMPEG_DEST_RE = Regex("""^\[ffmpeg]\s+Destination:\s+(.+)$""")
        private val PATH_RE = Regex("""^/[^\s].*\.[A-Za-z0-9]{2,5}$""")
    }

    /** Feed one output line. Returns the new snapshot when the line was relevant. */
    fun feed(rawLine: String): ProgressSnapshot? {
        val line = rawLine.trim().trim('\r')
        if (line.isEmpty() || line.startsWith("ERROR:")) return null

        DEST_RE.matchEntire(line)?.let { m ->
            destinations++
            val path = m.groupValues[1].trim().trim('"')
            if (kind == FormatKind.AUDIO) {
                stage = Stage.AUDIO
            } else if (expectTwoStreams) {
                stage = if (destinations == 1) Stage.VIDEO else Stage.AUDIO
            } else {
                stage = Stage.VIDEO
            }
            streamPercent = 0f
            return snapshot(destination = path)
        }

        PROGRESS_RE.matchEntire(line)?.let { m ->
            streamPercent = m.groupValues[1].toFloatOrNull() ?: streamPercent
            lastSize = m.groupValues[2].replace(Regex("\\s+"), " ")
            lastSpeed = m.groupValues[3].replace(Regex("\\s+"), " ")
            val eta = m.groupValues[4]
            lastEta = if (eta.isBlank() || eta.equals("Unknown", true)) "" else eta
            if (streamPercent >= 100f) {
                lastSpeed = ""
                lastEta = ""
            }
            return snapshot()
        }

        IN_TIME_RE.matchEntire(line)?.let { m ->
            streamPercent = 100f
            lastSize = m.groupValues[2].replace(Regex("\\s+"), " ")
            lastSpeed = ""
            lastEta = ""
            return snapshot()
        }

        MERGE_RE.matchEntire(line)?.let { m ->
            stage = Stage.MERGING
            finalPath = m.groupValues[1].trim().trim('"')
            return snapshot()
        }

        EXTRACT_RE.matchEntire(line)?.let { m ->
            stage = Stage.CONVERTING
            finalPath = m.groupValues[1].trim().trim('"')
            return snapshot()
        }

        FFMPEG_DEST_RE.matchEntire(line)?.let { m ->
            if (stage == Stage.STARTING || stage == Stage.VIDEO || stage == Stage.AUDIO) stage = Stage.CONVERTING
            finalPath = m.groupValues[1].trim().trim('"')
            return snapshot()
        }

        ALREADY_RE.matchEntire(line)?.let { m ->
            finalPath = m.groupValues[1].trim().trim('"')
            stage = Stage.FINISHING
            return snapshot()
        }

        if (line.startsWith("[Merger]") || line.startsWith("[ExtractAudio]")) {
            stage = Stage.MERGING
            return snapshot()
        }
        if (line.startsWith("[EmbedThumbnail]") || line.startsWith("[Metadata]") || line.startsWith("[Fixup") ||
            line.startsWith("[ThumbnailsConvertor]") || line.startsWith("[MoveFiles]")
        ) {
            stage = Stage.FINISHING
            return snapshot()
        }
        if (line.startsWith("[ffmpeg]") || line.startsWith("[AV1]") || line.startsWith("[VideoConvertor]") || line.startsWith("[VideoRemuxer]")) {
            if (stage != Stage.MERGING) stage = Stage.CONVERTING
            return snapshot()
        }
        if (line.startsWith("[download]")) {
            // e.g. "fragment not found" retries or "Downloading 1 format(s): ..."
            return if (stage == Stage.STARTING) snapshot() else null
        }
        if (line.startsWith("[youtube]") || line.startsWith("[info]") || line.startsWith("[generic]")) {
            return snapshot()
        }
        // --print after_move:filepath prints the bare final path as the last stdout line.
        if (PATH_RE.matches(line) && (stage == Stage.MERGING || stage == Stage.CONVERTING || stage == Stage.FINISHING || stage == Stage.VIDEO || stage == Stage.AUDIO)) {
            finalPath = line
            stage = Stage.DONE
            return snapshot()
        }
        return null
    }

    fun markDone(path: String?): ProgressSnapshot {
        stage = Stage.DONE
        if (!path.isNullOrBlank()) finalPath = path
        return ProgressSnapshot(percent = 100, stage = Stage.DONE, finalPath = finalPath)
    }

    private fun snapshot(destination: String? = null): ProgressSnapshot {
        val overall: Float = when (stage) {
            Stage.STARTING -> 0f
            Stage.VIDEO -> if (expectTwoStreams) streamPercent * 0.42f else streamPercent * 0.88f
            Stage.AUDIO -> if (expectTwoStreams) 42f + streamPercent * 0.44f else streamPercent * 0.88f
            Stage.MERGING -> 90f
            Stage.CONVERTING -> 95f
            Stage.FINISHING -> 98f
            Stage.DONE -> 100f
        }
        // Progress must never jump backwards.
        val pct = maxOf(lastPercent, overall.toInt().coerceIn(0, 100))
        lastPercent = pct
        return ProgressSnapshot(
            percent = pct,
            stage = stage,
            speed = lastSpeed,
            eta = lastEta,
            sizeText = lastSize,
            finalPath = finalPath,
            destination = destination,
        )
    }
}
