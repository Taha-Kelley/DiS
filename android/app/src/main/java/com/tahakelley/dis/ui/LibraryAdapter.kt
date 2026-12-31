package com.tahakelley.dis.ui

import android.view.LayoutInflater
import android.view.ViewGroup
import androidx.recyclerview.widget.RecyclerView
import com.tahakelley.dis.R
import com.tahakelley.dis.data.DownloadRecord
import com.tahakelley.dis.data.FormatKind
import com.tahakelley.dis.data.Storage
import com.tahakelley.dis.databinding.ItemLibraryBinding
import com.tahakelley.dis.util.Formatters
import java.io.File

/** Rows of the Library tab. */
class LibraryAdapter(
    private val onOpen: (DownloadRecord) -> Unit,
    private val onShare: (DownloadRecord) -> Unit,
    private val onRemove: (DownloadRecord) -> Unit,
) : RecyclerView.Adapter<LibraryAdapter.VH>() {

    private val items = ArrayList<DownloadRecord>()

    fun submit(newItems: List<DownloadRecord>) {
        items.clear()
        items.addAll(newItems)
        @Suppress("NotifyDataSetChanged")
        notifyDataSetChanged()
    }

    override fun getItemCount(): Int = items.size

    override fun onCreateViewHolder(parent: ViewGroup, viewType: Int): VH =
        VH(ItemLibraryBinding.inflate(LayoutInflater.from(parent.context), parent, false))

    override fun onBindViewHolder(holder: VH, position: Int) = holder.bind(items[position])

    inner class VH(private val b: ItemLibraryBinding) : RecyclerView.ViewHolder(b.root) {
        fun bind(r: DownloadRecord) {
            val ctx = b.root.context
            val isAudio = r.kind == FormatKind.AUDIO
            b.libIcon.setImageResource(if (isAudio) R.drawable.ic_music else R.drawable.ic_film)
            b.libTitle.text = r.title
            val exists = Storage.exists(r)
            val size = Formatters.humanSize(r.sizeBytes)
            val type = File(r.path).extension.uppercase().ifBlank { if (isAudio) "AUDIO" else "VIDEO" }
            b.libMeta.text = listOf(
                r.formatLabel.ifBlank { type },
                size,
                Formatters.formatTimestamp(r.timestamp),
            ).filter { it.isNotBlank() }.joinToString(" · ")
            val file = File(r.path)
            val folder = file.parentFile?.name ?: "DiS"
            b.libDetail.text = if (exists) {
                "Movies/$folder/${file.name}"
            } else {
                ctx.getString(R.string.library_status_missing) + " · Movies/$folder/${file.name}"
            }
            b.libDetail.setTextColor(
                androidx.core.content.ContextCompat.getColor(ctx, if (exists) R.color.text_tertiary else R.color.error)
            )
            b.libOpen.isEnabled = exists
            b.libShare.isEnabled = exists
            b.libOpen.setOnClickListener { onOpen(r) }
            b.libShare.setOnClickListener { onShare(r) }
            b.libRemove.setOnClickListener { onRemove(r) }
        }
    }
}
