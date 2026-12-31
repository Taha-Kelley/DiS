package com.tahakelley.dis.data

import android.content.ContentValues
import android.content.Context
import android.content.Intent
import android.media.MediaScannerConnection
import android.net.Uri
import android.os.Build
import android.os.Environment
import android.provider.MediaStore
import androidx.core.content.FileProvider
import com.tahakelley.dis.util.Formatters
import java.io.File

data class PublishResult(
    val success: Boolean,
    val finalPath: String? = null,
    val contentUri: String? = null,
    val error: String? = null,
)

/**
 * Filesystem + MediaStore helpers. Downloads are staged in app-specific
 * external storage, then published into the public Movies/<folder> folder
 * through MediaStore so they show up in Gallery and file managers right away.
 */
object Storage {

    fun publicDir(folderName: String): File =
        File(Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_MOVIES), folderName)

    fun displayFolder(folderName: String): String = "Movies/$folderName"

    fun displayPath(folderName: String): String = "Movies/$folderName"

    fun stagingDir(context: Context): File =
        File(context.getExternalFilesDir(null) ?: context.filesDir, "staging")

    fun clearStaging(context: Context) {
        try {
            stagingDir(context).listFiles()?.forEach { it.deleteRecursively() }
        } catch (_: Throwable) {
        }
    }

    fun mimeFor(ext: String, kind: FormatKind): String {
        return when (ext.lowercase()) {
            "mp4", "m4v" -> "video/mp4"
            "webm" -> "video/webm"
            "mkv" -> "video/x-matroska"
            "mp3" -> "audio/mpeg"
            "m4a", "aac" -> "audio/mp4"
            "wav" -> "audio/x-wav"
            else -> if (kind == FormatKind.AUDIO) "audio/*" else "video/*"
        }
    }

    /** "Title [videoId].ext"; adds " (2)", " (3)"... when a file already exists. */
    fun uniqueBaseName(dir: File, title: String, videoId: String): String {
        val suffix = if (videoId.isNotBlank()) " [$videoId]" else ""
        val cleanTitle = Formatters.safeFileName(title, 110 - suffix.length)
        val base = (cleanTitle + suffix).take(140)
        val existing = try {
            dir.listFiles()?.map { it.name.lowercase() }?.toSet().orEmpty()
        } catch (_: Throwable) {
            emptySet()
        }
        var candidate = base
        var n = 2
        while (existing.any { it.startsWith(candidate.lowercase() + ".") }) {
            candidate = "$base (${n})"
            n++
        }
        return candidate
    }

    /**
     * Copies [source] into the public download collection for [folderName] and
     * removes the staged file. Must run off the main thread.
     */
    fun publish(
        context: Context,
        source: File,
        folderName: String,
        kind: FormatKind,
        durationSec: Int,
        title: String,
    ): PublishResult {
        val resolver = context.contentResolver
        val mime = mimeFor(source.extension, kind)
        val relative = "${Environment.DIRECTORY_MOVIES}/$folderName"
        val collection = if (kind == FormatKind.AUDIO) {
            MediaStore.Audio.Media.getContentUri(MediaStore.VOLUME_EXTERNAL_PRIMARY)
        } else {
            MediaStore.Video.Media.getContentUri(MediaStore.VOLUME_EXTERNAL_PRIMARY)
        }
        var inserted: Uri? = null
        try {
            val values = ContentValues().apply {
                put(MediaStore.MediaColumns.DISPLAY_NAME, source.name)
                put(MediaStore.MediaColumns.MIME_TYPE, mime)
                put(MediaStore.MediaColumns.RELATIVE_PATH, relative)
                put(MediaStore.MediaColumns.IS_PENDING, 1)
                put(MediaStore.MediaColumns.TITLE, title)
                if (kind == FormatKind.AUDIO) {
                    put(MediaStore.Audio.Media.IS_MUSIC, 1)
                }
            }
            val uri = resolver.insert(collection, values)
                ?: return fallbackPublish(context, source, folderName)
            inserted = uri
            resolver.openOutputStream(uri)?.use { out ->
                source.inputStream().use { input -> input.copyTo(out, 128 * 1024) }
            } ?: throw IllegalStateException("Could not open the destination file.")

            resolver.update(uri, ContentValues().apply { put(MediaStore.MediaColumns.IS_PENDING, 0) }, null, null)
            val finalName = queryDisplayName(context, uri) ?: source.name
            val finalFile = File(publicDir(folderName), finalName)
            source.delete()
            return PublishResult(success = true, finalPath = finalFile.absolutePath, contentUri = uri.toString())
        } catch (_: Throwable) {
            if (inserted != null) {
                try {
                    resolver.delete(inserted, null, null)
                } catch (_: Throwable) {
                }
            }
            return fallbackPublish(context, source, folderName)
        }
    }

    private fun queryDisplayName(context: Context, uri: Uri): String? = try {
        context.contentResolver.query(uri, arrayOf(MediaStore.MediaColumns.DISPLAY_NAME), null, null, null)?.use { c ->
            if (c.moveToFirst()) c.getString(0) else null
        }
    } catch (_: Throwable) {
        null
    }

    /** Direct copy for devices where MediaStore refuses the insert (rare). */
    private fun fallbackPublish(context: Context, source: File, folderName: String): PublishResult {
        return try {
            val dir = publicDir(folderName)
            if (!dir.exists() && !dir.mkdirs()) {
                return PublishResult(false, error = "Couldn't create ${displayFolder(folderName)}.")
            }
            val target = File(dir, source.name)
            if (target.exists()) target.delete()
            source.copyTo(target, overwrite = true)
            source.delete()
            try {
                MediaScannerConnection.scanFile(context, arrayOf(target.absolutePath), arrayOf(mimeFor(target.extension, if (target.extension.lowercase() in AUDIO_EXTS) FormatKind.AUDIO else FormatKind.VIDEO)), null)
            } catch (_: Throwable) {
            }
            PublishResult(success = true, finalPath = target.absolutePath, contentUri = null)
        } catch (e: Throwable) {
            PublishResult(false, error = e.message ?: "Couldn't save the file.")
        }
    }

    private val AUDIO_EXTS = setOf("mp3", "m4a", "wav", "aac")

    fun exists(record: DownloadRecord): Boolean = try {
        File(record.path).isFile
    } catch (_: Throwable) {
        false
    }

    /** Best content URI for a saved file: MediaStore first, then FileProvider. */
    fun uriFor(context: Context, record: DownloadRecord): Uri? {
        val file = File(record.path)
        if (!file.isFile) return null
        return try {
            FileProvider.getUriForFile(context, "${context.packageName}.fileprovider", file)
        } catch (_: Throwable) {
            null
        }
    }

    fun openIntent(context: Context, record: DownloadRecord): Intent? {
        val uri = uriFor(context, record) ?: return null
        val mime = mimeFor(File(record.path).extension, record.kind)
        return Intent(Intent.ACTION_VIEW).apply {
            setDataAndType(uri, mime)
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_ACTIVITY_NEW_TASK)
        }
    }

    fun shareIntent(context: Context, record: DownloadRecord): Intent? {
        val uri = uriFor(context, record) ?: return null
        val mime = mimeFor(File(record.path).extension, record.kind)
        return Intent(Intent.ACTION_SEND).apply {
            type = mime
            putExtra(Intent.EXTRA_STREAM, uri)
            putExtra(Intent.EXTRA_SUBJECT, record.title)
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        }
    }

    /** Bytes currently used by throwaway cache files (engine files excluded). */
    fun cacheSizeBytes(context: Context): Long {
        val root = context.cacheDir ?: return 0L
        return try {
            walk(root).filter { it.isFile && !isEnginePath(root, it) }.sumOf { it.length() }
        } catch (_: Throwable) {
            0L
        }
    }

    /** Deletes throwaway cache files, keeping the engine's own files. Returns bytes freed. */
    fun clearCache(context: Context): Long {
        val root = context.cacheDir ?: return 0L
        var freed = 0L
        try {
            walk(root).sortedByDescending { it.path.length }.forEach { f ->
                if (f.isFile && !isEnginePath(root, f)) {
                    val len = f.length()
                    if (f.delete()) freed += len
                }
            }
        } catch (_: Throwable) {
        }
        return freed
    }

    private fun isEnginePath(root: File, file: File): Boolean {
        val rel = try {
            file.relativeTo(root).invariantSeparatorsPath
        } catch (_: Throwable) {
            return true
        }
        val top = rel.substringBefore('/')
        return top.startsWith("engine_") || top.contains("youtubedl-android") ||
            top == "dis_staging" || top == "staging"
    }

    private fun walk(dir: File): List<File> {
        val out = ArrayList<File>()
        dir.listFiles()?.forEach { f ->
            out += f
            if (f.isDirectory) out += walk(f)
        }
        return out
    }
}
