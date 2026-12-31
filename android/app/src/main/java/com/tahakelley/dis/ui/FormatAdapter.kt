package com.tahakelley.dis.ui

import android.view.LayoutInflater
import android.view.View
import android.view.ViewGroup
import androidx.core.content.ContextCompat
import androidx.core.view.isVisible
import androidx.recyclerview.widget.RecyclerView
import com.tahakelley.dis.R
import com.tahakelley.dis.data.FormatKind
import com.tahakelley.dis.data.FormatOption
import com.tahakelley.dis.databinding.ItemFormatBinding

/** Quality rows for the Home tab (video options or audio options). */
class FormatAdapter(
    private val onClick: (FormatOption) -> Unit,
) : RecyclerView.Adapter<FormatAdapter.VH>() {

    private val items = ArrayList<FormatOption>()
    private var selectedId: String? = null

    fun submit(newItems: List<FormatOption>, selected: String?) {
        items.clear()
        items.addAll(newItems)
        selectedId = selected
        @Suppress("NotifyDataSetChanged")
        notifyDataSetChanged()
    }

    fun setSelected(id: String?) {
        if (selectedId == id) return
        val old = items.indexOfFirst { it.id == selectedId }
        selectedId = id
        val new = items.indexOfFirst { it.id == id }
        if (old >= 0) notifyItemChanged(old)
        if (new >= 0) notifyItemChanged(new)
    }

    override fun getItemCount(): Int = items.size

    override fun onCreateViewHolder(parent: ViewGroup, viewType: Int): VH {
        val binding = ItemFormatBinding.inflate(LayoutInflater.from(parent.context), parent, false)
        return VH(binding)
    }

    override fun onBindViewHolder(holder: VH, position: Int) {
        holder.bind(items[position], items[position].id == selectedId)
    }

    inner class VH(private val b: ItemFormatBinding) : RecyclerView.ViewHolder(b.root) {
        fun bind(opt: FormatOption, isSelected: Boolean) {
            val ctx = b.root.context
            b.formatTitle.text = opt.title
            b.formatBadge.isVisible = !opt.badge.isNullOrBlank()
            if (!opt.badge.isNullOrBlank()) {
                b.formatBadge.text = opt.badge
                b.formatBadge.setTextColor(ContextCompat.getColor(ctx, R.color.brand_soft_text))
                b.formatBadge.setBackgroundResource(R.drawable.bg_badge)
            }
            b.formatSub.text = opt.sub
            b.formatIcon.setImageResource(if (opt.kind == FormatKind.AUDIO || opt.kind == FormatKind.AUDIO && opt.audioTarget != null) R.drawable.ic_music else R.drawable.ic_film)
            b.root.isSelected = isSelected
            b.formatCheck.isVisible = isSelected
            b.formatTitle.setTextColor(ContextCompat.getColor(ctx, if (isSelected) R.color.brand_soft_text else R.color.text_primary))
            b.formatSub.setTextColor(ContextCompat.getColor(ctx, if (isSelected) R.color.brand_soft_text else R.color.text_secondary))
            b.formatCard.setOnClickListener { onClick(opt) }
            b.root.contentDescription = listOf(opt.title, opt.sub, if (isSelected) ctx.getString(R.string.home_selected_label) else "").filter { it.isNotBlank() }.joinToString(", ")
        }
    }
}
