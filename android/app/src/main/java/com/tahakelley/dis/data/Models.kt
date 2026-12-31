package com.tahakelley.dis.data

/** One entry of yt-dlp's `formats` list, flattened into plain JVM values. */
data class RawFormat(
    val formatId: String?,
    val ext: String?,
    val formatNote: String?,
    val vcodec: String?,
    val acodec: String?,
    val height: Int = 0,
    val width: Int = 0,
    val fps: Float = 0f,
    val tbr: Float = 0f,
    val abr: Float = 0f,
    val fileSize: Long = 0L,
    val fileSizeApprox: Long = 0L,
    val url: String? = null,
)

enum class FormatKind { VIDEO, AUDIO }

enum class AudioTarget(val ext: String) { MP3("mp3"), M4A("m4a"), WAV("wav") }

/**
 * A user-facing quality choice. [selector] is passed to yt-dlp's `-f`;
 * [mergeFormat] is set when two streams are merged; audio options carry
 * [audioTarget] and apply post-processing instead.
 */
data class FormatOption(
    val id: String,
    val kind: FormatKind,
    val title: String,
    val sub: String,
    val selector: String,
    val ext: String,
    val mergeFormat: String? = null,
    val audioTarget: AudioTarget? = null,
    val audioBitrateKbps: Int? = null,
    val height: Int = 0,
    val fps: Int = 0,
    val badge: String? = null,
    val estimatedSize: Long? = null,
    val audioOnlyVideo: Boolean = false,
)

/** Immutable result of a successful metadata fetch. */
data class VideoMeta(
    val id: String,
    val title: String,
    val uploader: String,
    val duration: Int,
    val viewCount: Long?,
    val uploadDate: String?,
    val thumbnailUrl: String?,
    val webpageUrl: String,
    val videoOptions: List<FormatOption>,
    val audioOptions: List<FormatOption>,
) {
    val allOptions: List<FormatOption> get() = videoOptions + audioOptions
}

/** Lightweight copy stored in the on-device history. */
data class DownloadRecord(
    val id: String,
    val title: String,
    val uploader: String,
    val formatLabel: String,
    val kind: FormatKind,
    val path: String,
    val sizeBytes: Long,
    val timestamp: Long,
    val durationSec: Int,
)
