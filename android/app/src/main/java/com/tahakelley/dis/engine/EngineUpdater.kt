package com.tahakelley.dis.engine

import android.content.Context
import org.json.JSONObject
import java.io.File
import java.net.HttpURLConnection
import java.net.URL

sealed class UpdateOutcome {
    data class UpToDate(val latest: String) : UpdateOutcome()
    data class Installed(val version: String) : UpdateOutcome()
    data class Failed(val kind: String, val detail: String = "") : UpdateOutcome()
}

/**
 * Optional, user-initiated yt-dlp update. Nothing here runs automatically:
 * the only time DiS contacts GitHub is when the user taps "Check for engine
 * update" in Settings. The new binary is verified to be a yt-dlp zipapp
 * before it replaces the bundled one.
 */
object EngineUpdater {

    const val RELEASES_LATEST_URL = "https://api.github.com/repos/yt-dlp/yt-dlp/releases/latest"
    const val ASSET_NAME = "yt-dlp"
    const val USER_AGENT = "DiS-Android/1.0 (https://github.com/Taha-Kelley/DiS-)"
    private const val MIN_BINARY_BYTES = 100_000L

    data class Release(val tag: String, val assetUrl: String)

    /** Parses the GitHub "latest release" JSON. Returns null if malformed or no asset. */
    fun parseRelease(json: String): Release? {
        return try {
            val root = JSONObject(json)
            val tag = root.optString("tag_name").trim()
            if (tag.isEmpty()) return null
            val assets = root.optJSONArray("assets") ?: return null
            for (i in 0 until assets.length()) {
                val a = assets.optJSONObject(i) ?: continue
                if (a.optString("name") == ASSET_NAME) {
                    val url = a.optString("browser_download_url").trim()
                    if (url.startsWith("https://")) return Release(tag, url)
                }
            }
            null
        } catch (_: Throwable) {
            null
        }
    }

    /** Compares dotted numeric versions ("2026.12.12" > "2026.11.18"). */
    fun isNewer(candidate: String, current: String): Boolean {
        val a = numericParts(candidate)
        val b = numericParts(current)
        if (a.isEmpty()) return false
        val size = maxOf(a.size, b.size)
        for (i in 0 until size) {
            val x = a.getOrElse(i) { 0 }
            val y = b.getOrElse(i) { 0 }
            if (x != y) return x > y
        }
        return false
    }

    private fun numericParts(v: String): List<Long> =
        Regex("\\d+").findAll(v).map { it.value.toLongOrNull() ?: 0L }.toList()

    /** True when the downloaded file looks like a yt-dlp zipapp (script or zip). */
    fun looksLikeYtDlp(bytes: ByteArray): Boolean {
        if (bytes.size < 4) return false
        val head = String(bytes, 0, minOf(64, bytes.size), Charsets.ISO_8859_1)
        return head.startsWith("#!") || (bytes[0] == 'P'.code.toByte() && bytes[1] == 'K'.code.toByte())
    }

    /** Network call + install. Blocking; call from an IO dispatcher. */
    fun checkAndInstall(
        context: Context,
        currentVersion: String,
        httpGet: (String) -> String = { httpGetText(it) },
        httpDownload: (String, File) -> Unit = { url, dest -> httpDownloadFile(url, dest) },
    ): UpdateOutcome {
        val app = context.applicationContext
        val json = try {
            httpGet(RELEASES_LATEST_URL)
        } catch (e: Throwable) {
            return UpdateOutcome.Failed("network", e.message.orEmpty())
        }
        val release = parseRelease(json) ?: return UpdateOutcome.Failed("release")
        if (!isNewer(release.tag, currentVersion)) return UpdateOutcome.UpToDate(release.tag)

        val staging = File(StorageHelper.stagingDir(app), "engine-update")
        staging.mkdirs()
        val staged = File(staging, "yt-dlp")
        try {
            if (staged.exists()) staged.delete()
            httpDownload(release.assetUrl, staged)
            if (!staged.isFile || staged.length() < MIN_BINARY_BYTES) {
                return UpdateOutcome.Failed("download")
            }
            val head = ByteArray(minOf(64, staged.length().toInt()))
            staged.inputStream().use { it.read(head) }
            if (!looksLikeYtDlp(head)) {
                staged.delete()
                return UpdateOutcome.Failed("verify")
            }
            val ok = install(app, staged, release.tag)
            return if (ok) UpdateOutcome.Installed(release.tag) else UpdateOutcome.Failed("install")
        } catch (e: Throwable) {
            return UpdateOutcome.Failed("network", e.message.orEmpty())
        } finally {
            try {
                staged.delete()
                staging.delete()
            } catch (_: Throwable) {
            }
        }
    }

    /** Replaces the active yt-dlp binary (and its backup) with [staged]. */
    fun install(app: Context, staged: File, version: String): Boolean {
        return try {
            val dest = EnginePaths.ytdlpBinary(app)
            val backup = EnginePaths.backupBinary(app)
            backup.parentFile?.mkdirs()
            staged.copyTo(backup, overwrite = true)
            backup.setExecutable(true, false)
            dest.parentFile?.mkdirs()
            val tmp = File(dest.parentFile, "yt-dlp.new")
            staged.copyTo(tmp, overwrite = true)
            tmp.setExecutable(true, false)
            if (dest.exists()) dest.delete()
            if (!tmp.renameTo(dest)) {
                tmp.copyTo(dest, overwrite = true)
                tmp.delete()
            }
            dest.setExecutable(true, false)
            app.getSharedPreferences("dis_prefs", Context.MODE_PRIVATE).edit()
                .putString("engine_version", version).apply()
            app.getSharedPreferences("youtubedl-android", Context.MODE_PRIVATE).edit()
                .putString("dlpVersion", version)
                .putString("dlpVersionName", version)
                .apply()
            dest.isFile && dest.length() > 0
        } catch (_: Throwable) {
            false
        }
    }

    private fun httpGetText(url: String): String {
        val conn = open(url)
        try {
            val code = conn.responseCode
            if (code !in 200..299) throw IllegalStateException("HTTP $code")
            return conn.inputStream.bufferedReader(Charsets.UTF_8).use { it.readText() }
        } finally {
            conn.disconnect()
        }
    }

    private fun httpDownloadFile(url: String, dest: File) {
        val conn = open(url)
        try {
            val code = conn.responseCode
            if (code !in 200..299) throw IllegalStateException("HTTP $code")
            var total = 0L
            conn.inputStream.use { input ->
                dest.outputStream().use { out ->
                    val buf = ByteArray(128 * 1024)
                    while (true) {
                        val n = input.read(buf)
                        if (n < 0) break
                        total += n
                        if (total > MAX_UPDATE_BYTES) throw IllegalStateException("Update file too large")
                        out.write(buf, 0, n)
                    }
                }
            }
        } finally {
            conn.disconnect()
        }
    }

    private const val MAX_UPDATE_BYTES = 80L * 1024 * 1024

    private fun open(url: String): HttpURLConnection {
        val conn = URL(url).openConnection() as HttpURLConnection
        conn.connectTimeout = 15_000
        conn.readTimeout = 45_000
        conn.instanceFollowRedirects = true
        conn.setRequestProperty("User-Agent", USER_AGENT)
        conn.setRequestProperty("Accept", "application/vnd.github+json, application/octet-stream")
        return conn
    }
}

/** Small indirection so EngineUpdater can be unit tested without Android. */
object StorageHelper {
    fun stagingDir(app: Context): File =
        File(app.getExternalFilesDir(null) ?: app.filesDir, "staging")
}
