package com.tahakelley.dis.ui

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.os.Handler
import android.os.Looper
import android.util.LruCache
import android.view.View
import android.widget.ImageView
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.Executors

/**
 * Minimal thumbnail loader: one HTTP GET for the thumbnail image (the only
 * network request the UI itself makes), memory cache, no disk cache.
 */
object ThumbnailLoader {

    private val cache = LruCache<String, Bitmap>(24)
    private val executor = Executors.newFixedThreadPool(2)
    private val main = Handler(Looper.getMainLooper())

    fun clearTarget(view: ImageView) {
        view.tag = null
        view.setImageDrawable(null)
        view.visibility = View.GONE
    }

    fun load(url: String, view: ImageView) {
        view.tag = url
        cache.get(url)?.let { bmp ->
            view.setImageBitmap(bmp)
            view.visibility = View.VISIBLE
            return
        }
        view.visibility = View.GONE
        executor.execute {
            val bmp = download(url)
            if (bmp != null) {
                cache.put(url, bmp)
                main.post {
                    if (view.tag == url) {
                        view.setImageBitmap(bmp)
                        view.visibility = View.VISIBLE
                    }
                }
            }
        }
    }

    private fun download(url: String): Bitmap? {
        var conn: HttpURLConnection? = null
        return try {
            conn = (URL(url).openConnection() as HttpURLConnection).apply {
                connectTimeout = 10_000
                readTimeout = 15_000
                instanceFollowRedirects = true
                setRequestProperty("User-Agent", "Mozilla/5.0 (Android) DiS/1.0")
            }
            if (conn.responseCode !in 200..299) return null
            val opts = BitmapFactory.Options().apply { inSampleSize = 2 }
            conn.inputStream.use { BitmapFactory.decodeStream(it, null, opts) }
        } catch (_: Throwable) {
            null
        } finally {
            try {
                conn?.disconnect()
            } catch (_: Throwable) {
            }
        }
    }

    /** Prefers the canonical hqdefault image when the id is known. */
    fun thumbnailUrl(videoId: String, fallback: String?): String? {
        if (Regex("^[A-Za-z0-9_-]{11}$").matches(videoId)) {
            return "https://i.ytimg.com/vi/$videoId/hqdefault.jpg"
        }
        return fallback?.takeIf { it.startsWith("https://") }
    }
}
