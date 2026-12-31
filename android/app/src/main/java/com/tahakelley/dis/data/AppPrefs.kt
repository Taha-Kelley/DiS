package com.tahakelley.dis.data

import android.content.Context

/** Tiny typed wrapper around the app's private SharedPreferences. */
class AppPrefs(context: Context) {

    private val prefs = context.applicationContext.getSharedPreferences("dis_prefs", Context.MODE_PRIVATE)

    /** "system", "light" or "dark" — the same values the desktop app stores. */
    var theme: String
        get() = prefs.getString(KEY_THEME, THEME_SYSTEM)?.takeIf { it in THEMES } ?: THEME_SYSTEM
        set(value) = prefs.edit().putString(KEY_THEME, value.takeIf { it in THEMES } ?: THEME_SYSTEM).apply()

    /** Folder name inside Movies/ where downloads are saved. */
    var folderName: String
        get() = sanitizeFolderName(prefs.getString(KEY_FOLDER, DEFAULT_FOLDER)) ?: DEFAULT_FOLDER
        set(value) = prefs.edit().putString(KEY_FOLDER, sanitizeFolderName(value) ?: DEFAULT_FOLDER).apply()

    var lastUrl: String
        get() = prefs.getString(KEY_LAST_URL, "").orEmpty()
        set(value) = prefs.edit().putString(KEY_LAST_URL, value.trim()).apply()

    var librarySeen: Boolean
        get() = prefs.getBoolean(KEY_LIBRARY_SEEN, false)
        set(value) = prefs.edit().putBoolean(KEY_LIBRARY_SEEN, value).apply()

    var selectedFormatId: String?
        get() = prefs.getString(KEY_FORMAT, null)
        set(value) = prefs.edit().putString(KEY_FORMAT, value).apply()

    fun clearEnginePrefsForTests() {
        prefs.edit().remove(KEY_LAST_URL).remove(KEY_FORMAT).apply()
    }

    companion object {
        const val THEME_SYSTEM = "system"
        const val THEME_LIGHT = "light"
        const val THEME_DARK = "dark"
        val THEMES = setOf(THEME_SYSTEM, THEME_LIGHT, THEME_DARK)

        const val DEFAULT_FOLDER = "DiS"
        private const val KEY_THEME = "theme"
        private const val KEY_FOLDER = "folder"
        private const val KEY_LAST_URL = "last_url"
        private const val KEY_LIBRARY_SEEN = "library_seen"
        private const val KEY_FORMAT = "last_format"

        /**
         * Folder names are restricted to plain ASCII so every file manager,
         * MediaStore and FAT-formatted SD card handles them identically.
         */
        fun sanitizeFolderName(raw: String?): String? {
            val cleaned = raw.orEmpty().trim().replace(Regex("\\s+"), " ")
            if (cleaned.isEmpty() || cleaned.length > 40) return null
            if (!Regex("[A-Za-z0-9 _-]+").matches(cleaned)) return null
            if (cleaned.trim('.', ' ').isEmpty()) return null
            return cleaned.trimEnd(' ', '.')
        }
    }
}
