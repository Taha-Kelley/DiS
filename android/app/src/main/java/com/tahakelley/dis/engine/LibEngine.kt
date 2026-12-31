package com.tahakelley.dis.engine

import android.content.Context
import com.tahakelley.dis.data.AudioTarget
import com.tahakelley.dis.data.FormatKind
import com.tahakelley.dis.data.FormatMatcher
import com.tahakelley.dis.data.FormatOption
import com.tahakelley.dis.data.RawFormat
import com.tahakelley.dis.data.VideoMeta
import com.tahakelley.dis.util.ErrorMapper
import com.tahakelley.dis.util.FriendlyError
import com.yausername.ffmpeg.FFmpeg
import com.yausername.youtubedl_android.YoutubeDL
import com.yausername.youtubedl_android.YoutubeDLException
import com.yausername.youtubedl_android.YoutubeDLRequest
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import java.io.File
import java.util.UUID

/** Raised when the user cancels a fetch or download. */
class DownloadCanceledException : Exception()

/** Raised when an engine operation fails with a user-presentable message. */
class EngineFailure(val error: FriendlyError) : Exception(error.title)

data class EngineVersions(
    val ytDlp: String,
    val library: String,
    val python: String,
    val bundled: String,
)

/**
 * Owns the on-device YouTube engine: copies the bundled yt-dlp binary into
 * place, runs youtubedl-android's one-time Python/FFmpeg extraction, and
 * exposes fetch/download calls. Everything runs locally on the phone.
 */
object LibEngine {

    private val initMutex = Mutex()

    @Volatile
    var initialized: Boolean = false
        private set

    @Volatile
    var lastInitError: String? = null
        private set

    /** Runs first-time extraction off the main thread. Returns null on success. */
    suspend fun ensureReady(context: Context): FriendlyError? = withContext(Dispatchers.IO) {
        if (initialized) return@withContext null
        initMutex.withLock {
            if (initialized) return@withContext null
            val app = context.applicationContext
            try {
                prepareBinary(app)
                YoutubeDL.getInstance().init(app)
                FFmpeg.getInstance().init(app)
                initialized = true
                lastInitError = null
                null
            } catch (e: Throwable) {
                lastInitError = e.message ?: e.javaClass.simpleName
                ErrorMapper.classify(lastInitError)
            }
        }
    }

    /** Makes sure the best bundled yt-dlp is in place before the library initialises. */
    private fun prepareBinary(app: Context) {
        val prefs = app.getSharedPreferences("dis_prefs", Context.MODE_PRIVATE)
        val asset = EnginePaths.bundledAssetPath(app)
        val dest = EnginePaths.ytdlpBinary(app)
        val backup = EnginePaths.backupBinary(app)
        val bundled = EnginePaths.bundledVersion(app)
        val appliedBundled = prefs.getString("bundled_applied", null)
        val installed = prefs.getString("engine_version", null)

        val missing = !dest.exists() || dest.length() < 1024L
        // A new app build may ship a newer yt-dlp; refresh the copied binary then,
        // but never downgrade an engine the user already updated from Settings.
        val upgradeFromAsset = asset != null && appliedBundled != bundled &&
            EngineUpdater.isNewer(bundled, installed ?: "")
        if (asset != null && (missing || upgradeFromAsset)) {
            if (EnginePaths.copyAsset(app, asset, dest)) {
                EnginePaths.copyAsset(app, asset, backup)
                setVersion(app, prefs, bundled)
            } else if (missing) {
                throw IllegalStateException("Could not unpack the bundled yt-dlp engine.")
            }
        }
        if (asset != null && appliedBundled != bundled) {
            prefs.edit().putString("bundled_applied", bundled).apply()
        }
        if (installed.isNullOrBlank() || !dest.exists()) setVersion(app, prefs, bundled)
        if (!dest.exists()) {
            // Let youtubedl-android extract its own copy on init.
            prefs.edit().putString("bundled_applied", bundled).apply()
            setVersion(app, prefs, bundled)
        }
    }

    private fun setVersion(app: Context, prefs: android.content.SharedPreferences, version: String) {
        prefs.edit().putString("engine_version", version).apply()
        // Keep youtubedl-android's own prefs in sync for its update comparison.
        app.getSharedPreferences("youtubedl-android", Context.MODE_PRIVATE).edit()
            .putString("dlpVersion", version)
            .putString("dlpVersionName", version)
            .apply()
    }

    fun installedVersion(context: Context): String {
        val app = context.applicationContext
        val prefs = app.getSharedPreferences("dis_prefs", Context.MODE_PRIVATE)
        return prefs.getString("engine_version", null)
            ?: EnginePaths.bundledVersion(app)
    }

    fun versions(context: Context): EngineVersions {
        val app = context.applicationContext
        return EngineVersions(
            ytDlp = installedVersion(app),
            library = EnginePaths.LIBRARY_YTDLP_VERSION,
            python = EnginePaths.PYTHON_VERSION,
            bundled = EnginePaths.bundledVersion(app),
        )
    }

    // ------------------------------------------------------------------ fetch

    /** Adds `--cookies` when the user imported a cookies.txt session. */
    private fun applyCookies(context: Context, request: YoutubeDLRequest) {
        val cookies = EnginePaths.cookiesFile(context.applicationContext)
        if (cookies.isFile && cookies.length() > 0L) {
            request.addOption("--cookies", cookies.absolutePath)
        }
    }

    /** Blocking metadata fetch. Call from an IO dispatcher. */
    @Throws(EngineFailure::class, DownloadCanceledException::class)
    fun fetch(context: Context, url: String): VideoMeta {
        val request = YoutubeDLRequest(url)
        request.addOption("--ignore-config")
        request.addOption("--no-playlist")
        request.addOption("--socket-timeout", 20)
        applyCookies(context, request)
        val info = try {
            YoutubeDL.getInstance().getInfo(request)
        } catch (e: YoutubeDL.CanceledException) {
            throw DownloadCanceledException()
        } catch (e: InterruptedException) {
            throw DownloadCanceledException()
        } catch (e: YoutubeDLException) {
            throw EngineFailure(ErrorMapper.classify(e.message))
        } catch (e: Throwable) {
            throw EngineFailure(ErrorMapper.classify(e.message ?: e.javaClass.simpleName))
        }
        return toMeta(info, url)
    }

    /** Builds a [VideoMeta] from the library's Jackson-mapped info object. */
    fun toMeta(info: com.yausername.youtubedl_android.mapper.VideoInfo, sourceUrl: String): VideoMeta {
        val raw = info.formats.orEmpty().map { f ->
            RawFormat(
                formatId = f.formatId,
                ext = f.ext,
                formatNote = f.formatNote,
                vcodec = f.vcodec,
                acodec = f.acodec,
                height = f.height,
                width = f.width,
                fps = f.fps.toFloat(),
                tbr = f.tbr.toFloat(),
                abr = f.abr.toFloat(),
                fileSize = f.fileSize,
                fileSizeApprox = f.fileSizeApproximate,
                url = f.url,
            )
        }
        val title = info.title?.takeIf { it.isNotBlank() }
            ?: info.fulltitle?.takeIf { it.isNotBlank() }
            ?: "Untitled video"
        val (videoOptions, audioOptions) = FormatMatcher.buildOptions(raw, info.duration)
        if (videoOptions.size <= 1 && audioOptions.isEmpty()) {
            val avail = (info.formats ?: emptyList()).size
            throw EngineFailure(
                FriendlyError(
                    "format",
                    "No downloadable formats found.",
                    if (avail == 0) "YouTube returned no streams for this video."
                    else "This video's streams aren't supported by the engine. Try updating the engine in Settings."
                )
            )
        }
        val thumb = info.thumbnail?.takeIf { it.startsWith("http") }
            ?: info.thumbnails?.mapNotNull { it.url?.takeIf { u -> u.startsWith("http") } }?.lastOrNull()
        val videoId = info.id?.takeIf { it.isNotBlank() } ?: Regex("v=([A-Za-z0-9_-]{11})").find(sourceUrl)?.groupValues?.get(1)
        ?: info.displayId ?: ""
        return VideoMeta(
            id = videoId,
            title = title,
            uploader = info.uploader?.takeIf { it.isNotBlank() }.orEmpty(),
            duration = info.duration,
            viewCount = info.viewCount?.toLongOrNull(),
            uploadDate = info.uploadDate,
            thumbnailUrl = thumb,
            webpageUrl = info.webpageUrl?.takeIf { it.startsWith("http") } ?: sourceUrl,
            videoOptions = videoOptions,
            audioOptions = audioOptions,
        )
    }

    // --------------------------------------------------------------- download

    /**
     * Downloads [option] into [dir]. Blocking; call from an IO dispatcher.
     * [processId] can be passed to [cancel] from another thread.
     */
    @Throws(EngineFailure::class, DownloadCanceledException::class)
    fun download(
        context: Context,
        url: String,
        title: String,
        option: FormatOption,
        dir: File,
        baseName: String,
        processId: String,
        onProgress: (ProgressSnapshot) -> Unit,
    ): File {
        if (!dir.exists() && !dir.mkdirs()) {
            throw EngineFailure(FriendlyError("storage", "Couldn't create the save folder.", dir.absolutePath))
        }
        if (!dir.canWrite()) {
            throw EngineFailure(FriendlyError("storage", "Couldn't save the file.", "The save folder isn't writable."))
        }
        // "best" tries "bestvideo+bestaudio/best", so it may download two streams
        // (then merge) or a single progressive stream. Every selector with "+"
        // follows the same two-stage progress mapping; progressive streams and
        // audio-only downloads use the single-stage mapping.
        val expectTwo = option.kind == FormatKind.VIDEO && (option.id == "best" || "+" in option.selector)
        val parser = ProgressParser(
            kind = option.kind,
            expectTwoStreams = expectTwo,
            willConvertAudio = option.kind == FormatKind.AUDIO,
            audioTarget = option.audioTarget?.ext,
        )

        val request = YoutubeDLRequest(url)
        request.addOption("--ignore-config")
        request.addOption("--no-playlist")
        request.addOption("--socket-timeout", 20)
        applyCookies(context, request)
        request.addOption("--retries", 10)
        request.addOption("--fragment-retries", 10)
        request.addOption("-f", option.selector)
        option.mergeFormat?.let { request.addOption("--merge-output-format", it) }
        val template = File(dir, "$baseName.%(ext)s").absolutePath
        request.addOption("-o", template)
        request.addOption("--newline")
        request.addOption("--print", "after_move:filepath")

        when (option.kind) {
            FormatKind.AUDIO -> {
                request.addOption("-x")
                val target = option.audioTarget ?: AudioTarget.MP3
                request.addOption("--audio-format", target.ext)
                when (target) {
                    AudioTarget.MP3 -> {
                        request.addOption("--audio-quality", (option.audioBitrateKbps ?: 192).toString())
                        request.addOption("--embed-thumbnail")
                        request.addOption("--embed-metadata")
                    }
                    AudioTarget.M4A -> {
                        request.addOption("--audio-quality", "0")
                        request.addOption("--embed-metadata")
                    }
                    AudioTarget.WAV -> {
                        request.addOption("--audio-quality", "0")
                    }
                }
            }
            FormatKind.VIDEO -> Unit
        }

        var lastSnapshot = ProgressSnapshot(percent = 0, stage = Stage.STARTING)
        try {
            val response = YoutubeDL.getInstance().execute(request, processId) { _, _, line ->
                parser.feed(line)?.let { snap ->
                    if (snap.percent >= lastSnapshot.percent || snap.stage != lastSnapshot.stage) {
                        lastSnapshot = snap
                        onProgress(snap)
                    }
                }
            }
            if (response.exitCode != 0) {
                val msg = ErrorMapper.clean(response.err.ifBlank { response.out })
                throw EngineFailure(ErrorMapper.classify(msg))
            }
            val finalFile = locateOutput(dir, baseName, parser.finalPath, option)
            if (finalFile == null || !finalFile.isFile || finalFile.length() == 0L) {
                val detail = "yt-dlp finished but the output file wasn't found. ${ErrorMapper.clean(response.err)}".trim()
                throw EngineFailure(FriendlyError("storage", "The file wasn't saved.", detail.take(260)))
            }
            onProgress(parser.markDone(finalFile.absolutePath))
            return finalFile
        } catch (e: DownloadCanceledException) {
            cleanup(dir, baseName)
            throw e
        } catch (e: EngineFailure) {
            cleanup(dir, baseName)
            throw e
        } catch (e: YoutubeDL.CanceledException) {
            cleanup(dir, baseName)
            throw DownloadCanceledException()
        } catch (e: InterruptedException) {
            cleanup(dir, baseName)
            throw DownloadCanceledException()
        } catch (e: YoutubeDLException) {
            cleanup(dir, baseName)
            // cancel() records the process id before killing it; if this was a
            // user cancellation the library may surface it as a generic error.
            if (canceledIds.remove(processId)) throw DownloadCanceledException()
            throw EngineFailure(ErrorMapper.classify(e.message))
        }
    }

    private val canceledIds: MutableSet<String> = java.util.Collections.newSetFromMap(java.util.concurrent.ConcurrentHashMap())

    /** Kills the running yt-dlp process (and its FFmpeg children). */
    fun cancel(processId: String): Boolean {
        canceledIds.add(processId)
        return try {
            YoutubeDL.getInstance().destroyProcessById(processId)
        } catch (_: Throwable) {
            false
        }
    }

    /** Picks the file yt-dlp produced: printed path first, then a directory scan. */
    fun locateOutput(dir: File, baseName: String, printedPath: String?, option: FormatOption): File? {
        if (!printedPath.isNullOrBlank()) {
            val f = File(printedPath)
            if (f.isFile) return f
            // Older prints may be the relative output name inside the save dir.
            val rel = File(dir, printedPath)
            if (rel.isFile) return rel
        }
        // yt-dlp names merged audio files "<base>.<ext>"; for partial scans, match the prefix.
        val candidates = dir.listFiles()?.filter { f ->
            f.isFile && f.length() > 0L && f.name.startsWith("$baseName.") &&
                !f.name.endsWith(".part") && !f.name.endsWith(".ytdl") && !f.name.endsWith(".temp") &&
                !f.name.endsWith(".m4a.part") && f.extension.lowercase() in setOf("mp4", "mkv", "webm", "mp3", "m4a", "wav")
        }.orEmpty()
        // Skip leftovers that are clearly intermediate streams (e.g. base.f137.mp4) when a final exists.
        val merged = candidates.filter { !Regex("""\.f\d+\.[A-Za-z0-9]+$""").containsMatchIn(it.name) }
        return (merged.ifEmpty { candidates }).maxByOrNull { it.lastModified() }
    }

    private fun cleanup(dir: File, baseName: String) {
        try {
            dir.listFiles()?.filter { it.isFile && it.name.startsWith("$baseName.") }?.forEach { it.delete() }
        } catch (_: Throwable) {
        }
    }

    fun newProcessId(): String = "dis-" + UUID.randomUUID()
}
