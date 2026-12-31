package com.tahakelley.dis.ui

import android.content.Context
import android.text.InputType
import android.view.ViewGroup
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import androidx.core.content.ContextCompat
import com.google.android.material.dialog.MaterialAlertDialogBuilder
import com.tahakelley.dis.R

/** The shared "Save folder" dialog used from both Library and Settings. */
object FolderDialog {

    fun show(context: Context, vm: MainViewModel, onSaved: (String) -> Unit = {}) {
        val density = context.resources.displayMetrics.density
        val pad = (20 * density).toInt()
        val input = EditText(context).apply {
            setText(vm.folder.value)
            hint = context.getString(R.string.library_folder_dialog_hint)
            isSingleLine = true
            inputType = InputType.TYPE_CLASS_TEXT
            setSelection(text.length)
            setTextColor(ContextCompat.getColor(context, R.color.text_primary))
            setHintTextColor(ContextCompat.getColor(context, R.color.text_tertiary))
        }
        val container = LinearLayout(context).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(pad, (pad * 0.4f).toInt(), pad, 0)
            addView(TextView(context).apply {
                text = context.getString(R.string.library_folder_dialog_desc)
                setTextColor(ContextCompat.getColor(context, R.color.text_secondary))
                textSize = 13f
                setLineSpacing(0f, 1.25f)
            })
            addView(input, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT).apply {
                topMargin = (pad * 0.7f).toInt()
            })
        }
        val dialog = MaterialAlertDialogBuilder(context)
            .setTitle(R.string.library_folder_dialog_title)
            .setView(container)
            .setNegativeButton(R.string.common_cancel, null)
            .setPositiveButton(R.string.common_save, null)
            .create()
        dialog.setOnShowListener {
            dialog.getButton(android.content.DialogInterface.BUTTON_POSITIVE).setOnClickListener {
                val clean = vm.selectFolder(input.text.toString())
                if (clean == null) {
                    input.error = context.getString(R.string.library_folder_invalid)
                } else {
                    Toast.makeText(context, context.getString(R.string.library_folder_saved, clean), Toast.LENGTH_SHORT).show()
                    onSaved(clean)
                    dialog.dismiss()
                }
            }
        }
        dialog.show()
    }
}
