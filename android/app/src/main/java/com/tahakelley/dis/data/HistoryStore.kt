package com.tahakelley.dis.data

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/**
 * On-device download library. Stored as a small JSON file in app-private
 * storage; nothing is uploaded anywhere. The newest download is first.
 */
class HistoryStore(context: Context) {

    private val app = context.applicationContext
    private val file = File(app.filesDir, "library.json")
    private val lock = Any()

    fun load(): List<DownloadRecord> = synchronized(lock) { readLocked() }

    fun add(record: DownloadRecord): List<DownloadRecord> = synchronized(lock) {
        val next = (listOf(record) + readLocked().filterNot { it.path == record.path }).take(MAX_ENTRIES)
        writeLocked(next)
        next
    }

    /** Removes one entry by file path. The file on disk is not touched. */
    fun removeByPath(path: String): List<DownloadRecord> = synchronized(lock) {
        val next = readLocked().filterNot { it.path == path }
        writeLocked(next)
        next
    }

    fun removeById(id: String): List<DownloadRecord> = synchronized(lock) {
        val next = readLocked().filterNot { it.id == id }
        writeLocked(next)
        next
    }

    fun clear(): List<DownloadRecord> = synchronized(lock) {
        writeLocked(emptyList())
        emptyList()
    }

    private fun readLocked(): List<DownloadRecord> {
        if (!file.isFile) return emptyList()
        return try {
            val arr = JSONArray(file.readText(Charsets.UTF_8))
            (0 until arr.length()).mapNotNull { i ->
                val o = arr.optJSONObject(i) ?: return@mapNotNull null
                val path = o.optString("path")
                val title = o.optString("title")
                if (path.isBlank() || title.isBlank()) return@mapNotNull null
                DownloadRecord(
                    id = o.optString("id").ifBlank { path },
                    title = title,
                    uploader = o.optString("uploader"),
                    formatLabel = o.optString("formatLabel"),
                    kind = if (o.optString("kind") == "AUDIO") FormatKind.AUDIO else FormatKind.VIDEO,
                    path = path,
                    sizeBytes = o.optLong("sizeBytes"),
                    timestamp = o.optLong("timestamp"),
                    durationSec = o.optInt("durationSec"),
                )
            }
        } catch (_: Exception) {
            emptyList()
        }
    }

    private fun writeLocked(records: List<DownloadRecord>) {
        try {
            val arr = JSONArray()
            for (r in records) {
                arr.put(
                    JSONObject()
                        .put("id", r.id)
                        .put("title", r.title)
                        .put("uploader", r.uploader)
                        .put("formatLabel", r.formatLabel)
                        .put("kind", r.kind.name)
                        .put("path", r.path)
                        .put("sizeBytes", r.sizeBytes)
                        .put("timestamp", r.timestamp)
                        .put("durationSec", r.durationSec)
                )
            }
            val tmp = File(file.parentFile, file.name + ".tmp")
            tmp.writeText(arr.toString(), Charsets.UTF_8)
            if (file.exists()) file.delete()
            tmp.renameTo(file)
        } catch (_: Exception) {
            // Losing the history list must never break a finished download.
        }
    }

    companion object {
        private const val MAX_ENTRIES = 1000
    }
}
