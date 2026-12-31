package com.tahakelley.dis

import android.app.Application
import android.app.NotificationChannel
import android.app.NotificationManager
import android.os.Build
import androidx.appcompat.app.AppCompatDelegate
import com.tahakelley.dis.data.AppPrefs

/** Lightweight theme helper mirroring the desktop app's Appearance setting. */
object ThemeManager {
    fun apply(saved: String?) {
        val mode = when (saved) {
            AppPrefs.THEME_LIGHT -> AppCompatDelegate.MODE_NIGHT_NO
            AppPrefs.THEME_DARK -> AppCompatDelegate.MODE_NIGHT_YES
            else -> AppCompatDelegate.MODE_NIGHT_FOLLOW_SYSTEM
        }
        if (AppCompatDelegate.getDefaultNightMode() != mode) {
            AppCompatDelegate.setDefaultNightMode(mode)
        }
    }

    fun applySaved(context: android.content.Context) {
        apply(AppPrefs(context).theme)
    }
}

class DisApp : Application() {

    override fun onCreate() {
        super.onCreate()
        ThemeManager.applySaved(this)
        createNotificationChannel()
        // Leftovers from an interrupted previous session live in app-specific storage.
        try {
            val staging = com.tahakelley.dis.data.Storage.stagingDir(this)
            staging.listFiles()?.forEach { it.deleteRecursively() }
        } catch (_: Throwable) {
        }
    }

    private fun createNotificationChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val channel = NotificationChannel(
                CHANNEL_ID,
                getString(R.string.channel_name),
                NotificationManager.IMPORTANCE_LOW
            ).apply {
                description = getString(R.string.channel_desc)
                setShowBadge(false)
            }
            val nm = getSystemService(NotificationManager::class.java)
            nm?.createNotificationChannel(channel)
        }
    }

    companion object {
        const val CHANNEL_ID = "dis_downloads"
    }
}
