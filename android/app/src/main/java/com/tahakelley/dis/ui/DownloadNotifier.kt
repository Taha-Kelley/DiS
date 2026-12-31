package com.tahakelley.dis.ui

import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import com.tahakelley.dis.DisApp
import com.tahakelley.dis.MainActivity
import com.tahakelley.dis.R
import com.tahakelley.dis.data.DownloadRecord
import com.tahakelley.dis.util.Formatters

/** One ongoing notification for the active download; no history of alerts. */
object DownloadNotifier {

    private const val NOTIFICATION_ID = 4201

    private fun contentIntent(context: Context): PendingIntent {
        val intent = Intent(context, MainActivity::class.java).apply {
            addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP)
        }
        return PendingIntent.getActivity(
            context, 0, intent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )
    }

    private fun canNotify(context: Context): Boolean = try {
        NotificationManagerCompat.from(context).areNotificationsEnabled()
    } catch (_: Throwable) {
        false
    }

    private fun post(context: Context, builder: NotificationCompat.Builder) {
        if (!canNotify(context)) return
        try {
            NotificationManagerCompat.from(context).notify(NOTIFICATION_ID, builder.build())
        } catch (_: SecurityException) {
            // POST_NOTIFICATIONS was denied; in-app progress still works.
        } catch (_: Throwable) {
        }
    }

    fun notifyProgress(context: Context, title: String, status: String, percent: Int) {
        val pct = percent.coerceIn(0, 100)
        val builder = NotificationCompat.Builder(context, DisApp.CHANNEL_ID)
            .setSmallIcon(R.drawable.ic_download)
            .setContentTitle(title.ifBlank { context.getString(R.string.notif_downloading_title) })
            .setContentText(status)
            .setSubText("$pct%")
            .setProgress(100, pct, percent <= 0)
            .setOngoing(true)
            .setSilent(true)
            .setOnlyAlertOnce(true)
            .setPriority(NotificationCompat.PRIORITY_LOW)
            .setCategory(NotificationCompat.CATEGORY_PROGRESS)
            .setContentIntent(contentIntent(context))
        post(context, builder)
    }

    fun notifyDone(context: Context, record: DownloadRecord) {
        val size = Formatters.humanSize(record.sizeBytes)
        val text = if (size.isNotEmpty()) "${record.title} · $size" else record.title
        val builder = NotificationCompat.Builder(context, DisApp.CHANNEL_ID)
            .setSmallIcon(R.drawable.ic_circle_check)
            .setContentTitle(context.getString(R.string.notif_done_title))
            .setContentText(text)
            .setStyle(NotificationCompat.BigTextStyle().bigText(text))
            .setOngoing(false)
            .setAutoCancel(true)
            .setSilent(true)
            .setPriority(NotificationCompat.PRIORITY_DEFAULT)
            .setCategory(NotificationCompat.CATEGORY_STATUS)
            .setContentIntent(contentIntent(context))
        post(context, builder)
    }

    fun notifyFailed(context: Context, title: String, reason: String) {
        val builder = NotificationCompat.Builder(context, DisApp.CHANNEL_ID)
            .setSmallIcon(R.drawable.ic_circle_alert)
            .setContentTitle(context.getString(R.string.notif_failed_title))
            .setContentText("$title — $reason")
            .setStyle(NotificationCompat.BigTextStyle().bigText("$title — $reason"))
            .setOngoing(false)
            .setAutoCancel(true)
            .setSilent(true)
            .setPriority(NotificationCompat.PRIORITY_DEFAULT)
            .setCategory(NotificationCompat.CATEGORY_ERROR)
            .setContentIntent(contentIntent(context))
        post(context, builder)
    }

    fun cancel(context: Context) {
        try {
            NotificationManagerCompat.from(context).cancel(NOTIFICATION_ID)
        } catch (_: Throwable) {
        }
    }
}
