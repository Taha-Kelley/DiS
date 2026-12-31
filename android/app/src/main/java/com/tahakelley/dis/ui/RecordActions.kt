package com.tahakelley.dis.ui

import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import com.tahakelley.dis.R
import com.tahakelley.dis.data.DownloadRecord
import com.tahakelley.dis.data.Storage

/** Open / share a saved download through the system's own apps. */
object RecordActions {

    fun open(context: Context, record: DownloadRecord) {
        val intent = Storage.openIntent(context, record)
        if (intent == null) {
            toast(context, if (Storage.exists(record)) context.getString(R.string.library_open_failed) else context.getString(R.string.library_missing_toast))
            return
        }
        try {
            context.startActivity(intent)
        } catch (_: ActivityNotFoundException) {
            toast(context, context.getString(R.string.library_open_failed))
        } catch (_: Throwable) {
            toast(context, context.getString(R.string.library_open_failed))
        }
    }

    fun share(context: Context, record: DownloadRecord) {
        val send = Storage.shareIntent(context, record)
        if (send == null) {
            toast(context, if (Storage.exists(record)) context.getString(R.string.library_share_failed) else context.getString(R.string.library_missing_toast))
            return
        }
        val chooser = Intent.createChooser(send, context.getString(R.string.library_share_title)).apply {
            if (context !is android.app.Activity) addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        }
        try {
            context.startActivity(chooser)
        } catch (_: Throwable) {
            toast(context, context.getString(R.string.library_share_failed))
        }
    }

    private fun toast(context: Context, text: String) {
        android.widget.Toast.makeText(context, text, android.widget.Toast.LENGTH_SHORT).show()
    }
}
