package com.tahakelley.dis.engine

import android.content.Context
import android.os.Build
import com.tahakelley.dis.BuildConfig
import java.io.File

/**
 * Locations of the bundled yt-dlp engine. The paths deliberately match what
 * youtubedl-android 0.18.1 uses internally, so the library picks up (and keeps
 * using) the exact binary we place here.
 */
object EnginePaths {

    const val LIBRARY_YTDLP_VERSION = "0.18.1"
    const val PYTHON_VERSION = "3.12"

    /** Generated asset folder to create: app/src/main/assets/yt-dlp/ (build output). */
    const val ASSET_FOLDER = "yt-dlp"

    /** The vendored single-file yt-dlp zipapp (newest version). */
    const val ASSET_VENDORED = "yt-dlp/yt-dlp"

    /** Fallback: yt-dlp merged from youtubedl-android's res/raw/ytdlp at build time. */
    const val ASSET_LIBRARY = "yt-dlp/library-ytdlp"

    const val ASSET_LIBRARY_VERSION = "yt-dlp/engine-library.version.txt"

    fun primaryAbi(): String = Build.SUPPORTED_ABIS.firstOrNull() ?: "arm64-v8a"

    fun engineRoot(context: Context): File = File(context.noBackupFilesDir, "youtubedl-android")

    fun ytdlpDir(context: Context): File = File(engineRoot(context), "yt-dlp")

    fun ytdlpBinary(context: Context): File = File(ytdlpDir(context), "yt-dlp")

    fun backupBinary(context: Context): File = File(File(context.filesDir, "yt-dlp-backup"), "yt-dlp")

    /** Optional Netscape cookies.txt imported by the user for YouTube's bot checks. */
    fun cookiesFile(context: Context): File = File(context.filesDir, "cookies.txt")

    /**
     * Which asset holds the best bundled yt-dlp: the vendored zipapp when it
     * exists in the APK, otherwise the one extracted from the library AAR.
     */
    fun bundledAssetPath(context: Context): String? {
        val names = try {
            context.assets.list(ASSET_FOLDER)?.toSet().orEmpty()
        } catch (_: Exception) {
            emptySet()
        }
        if ("yt-dlp" in names) return ASSET_VENDORED
        if ("library-ytdlp" in names) return ASSET_LIBRARY
        return null
    }

    /** The yt-dlp version that ships inside the APK. */
    fun bundledVersion(context: Context): String {
        return if (bundledAssetPath(context) == ASSET_VENDORED) {
            BuildConfig.BUNDLED_YTDLP_VERSION
        } else {
            readAssetText(context, ASSET_LIBRARY_VERSION)?.trim()?.takeIf { it.isNotEmpty() }
                ?: BuildConfig.BUNDLED_YTDLP_VERSION
        }
    }

    fun parseVersionText(text: String?): String? {
        if (text.isNullOrBlank()) return null
        return Regex("__version__\\s*=\\s*['\"]([^'\"]+)['\"]").find(text)?.groupValues?.get(1)
    }

    private fun readAssetText(context: Context, path: String): String? = try {
        context.assets.open(path).bufferedReader(Charsets.UTF_8).use { it.readText() }
    } catch (_: Exception) {
        null
    }

    /** Copies [assetPath] to [dest] atomically and marks it executable. */
    fun copyAsset(context: Context, assetPath: String, dest: File): Boolean {
        return try {
            val dir = dest.parentFile ?: return false
            if (!dir.exists()) dir.mkdirs()
            val tmp = File(dir, dest.name + ".tmp")
            context.assets.open(assetPath).use { input ->
                tmp.outputStream().use { output -> input.copyTo(output, 64 * 1024) }
            }
            if (dest.exists()) dest.delete()
            val ok = tmp.renameTo(dest)
            if (!ok) {
                tmp.copyTo(dest, overwrite = true)
                tmp.delete()
            }
            dest.setExecutable(true, false)
            dest.length() > 0
        } catch (_: Exception) {
            false
        }
    }
}
