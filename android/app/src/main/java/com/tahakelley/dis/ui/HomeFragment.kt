package com.tahakelley.dis.ui

import android.content.ClipboardManager
import android.content.Context
import android.os.Bundle
import android.view.View
import android.view.inputmethod.EditorInfo
import android.view.inputmethod.InputMethodManager
import android.widget.Toast
import androidx.core.view.isVisible
import androidx.fragment.app.Fragment
import androidx.fragment.app.activityViewModels
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import androidx.recyclerview.widget.LinearLayoutManager
import com.tahakelley.dis.MainActivity
import com.tahakelley.dis.R
import com.tahakelley.dis.data.FormatKind
import com.tahakelley.dis.data.FormatOption
import com.tahakelley.dis.data.VideoMeta
import com.tahakelley.dis.databinding.FragmentHomeBinding
import com.tahakelley.dis.engine.Stage
import com.tahakelley.dis.util.Formatters
import com.tahakelley.dis.util.UrlNormalizer
import kotlinx.coroutines.launch

class HomeFragment : Fragment(R.layout.fragment_home) {

    private var _binding: FragmentHomeBinding? = null
    private val binding get() = _binding!!
    private val vm: MainViewModel by activityViewModels()

    private lateinit var videoAdapter: FormatAdapter
    private lateinit var audioAdapter: FormatAdapter

    private var currentMeta: VideoMeta? = null
    private var currentFolder: String = "DiS"

    override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
        super.onViewCreated(view, savedInstanceState)
        _binding = FragmentHomeBinding.bind(view)

        videoAdapter = FormatAdapter { vm.selectOption(it) }
        audioAdapter = FormatAdapter { vm.selectOption(it) }
        binding.videoList.layoutManager = LinearLayoutManager(requireContext())
        binding.videoList.adapter = videoAdapter
        binding.videoList.itemAnimator = null
        binding.audioList.layoutManager = LinearLayoutManager(requireContext())
        binding.audioList.adapter = audioAdapter
        binding.audioList.itemAnimator = null

        if (savedInstanceState == null) {
            binding.urlInput.setText(vm.initialUrl())
            binding.urlInput.setSelection(binding.urlInput.text?.length ?: 0)
        }

        binding.btnPaste.setOnClickListener { pasteFromClipboard() }
        binding.btnFetch.setOnClickListener { fetchFromInput() }
        binding.urlInput.setOnEditorActionListener { _, actionId, _ ->
            if (actionId == EditorInfo.IME_ACTION_GO || actionId == EditorInfo.IME_ACTION_DONE) {
                fetchFromInput()
                true
            } else {
                false
            }
        }
        binding.btnClear.setOnClickListener {
            binding.urlInput.setText("")
            vm.clearResult()
            hideKeyboard()
        }
        binding.btnSettings.setOnClickListener { (activity as? MainActivity)?.selectTab(R.id.nav_settings) }
        binding.btnDownload.setOnClickListener {
            hideKeyboard()
            vm.startDownload()
        }
        binding.btnCancel.setOnClickListener { vm.cancelDownload() }
        binding.btnOpen.setOnClickListener { vm.done.value?.record?.let { RecordActions.open(requireContext(), it) } }
        binding.btnShare.setOnClickListener { vm.done.value?.record?.let { RecordActions.share(requireContext(), it) } }

        viewLifecycleOwner.lifecycleScope.launch {
            viewLifecycleOwner.repeatOnLifecycle(Lifecycle.State.STARTED) {
                launch { vm.meta.collect { renderMeta(it) } }
                launch { vm.fetch.collect { renderFetch(it) } }
                launch { vm.selected.collect { renderSelected(it) } }
                launch { vm.download.collect { renderDownload(it) } }
                launch { vm.done.collect { renderDone(it) } }
                launch { vm.folder.collect { folder ->
                    currentFolder = folder
                    renderSelected(vm.selected.value)
                    renderDone(vm.done.value)
                } }
                launch { vm.events.collect { event ->
                    if (event is UiEvent.PrefillUrl) {
                        binding.urlInput.setText(event.url)
                        binding.urlInput.setSelection(event.url.length)
                    }
                } }
            }
        }
    }

    override fun onDestroyView() {
        super.onDestroyView()
        _binding = null
    }

    private fun toast(text: String) {
        Toast.makeText(requireContext(), text, Toast.LENGTH_SHORT).show()
    }

    private fun fetchFromInput() {
        val text = binding.urlInput.text?.toString().orEmpty()
        if (text.isBlank()) {
            toast(getString(R.string.home_toast_paste_first))
            binding.urlInput.requestFocus()
            return
        }
        hideKeyboard()
        vm.fetch(text)
    }

    private fun pasteFromClipboard() {
        val cm = requireContext().getSystemService(Context.CLIPBOARD_SERVICE) as? ClipboardManager
        val clip = cm?.primaryClip
        val text = if (clip != null && clip.itemCount > 0) clip.getItemAt(0).coerceToText(requireContext())?.toString().orEmpty() else ""
        val url = UrlNormalizer.normalize(text)
        if (url == null) {
            toast(getString(R.string.home_toast_clipboard_no_link))
            return
        }
        binding.urlInput.setText(url)
        binding.urlInput.setSelection(url.length)
        toast(getString(R.string.home_toast_pasted))
    }

    private fun hideKeyboard() {
        val imm = requireContext().getSystemService(Context.INPUT_METHOD_SERVICE) as? InputMethodManager
        imm?.hideSoftInputFromWindow(binding.urlInput.windowToken, 0)
        binding.urlInput.clearFocus()
    }

    // ---------------------------------------------------------------- render

    private fun renderFetch(state: FetchUi) {
        binding.fetchingCard.isVisible = state.loading
        binding.btnFetch.isEnabled = !state.loading
        binding.btnFetch.text = getString(if (state.loading) R.string.home_fetching else R.string.home_fetch)
        if (state.loading) {
            binding.errorCard.isVisible = false
        } else {
            val err = state.error
            if (err != null) {
                binding.errorCard.isVisible = true
                binding.errorTitle.text = err.title
                binding.errorDetail.text = err.detail
                binding.errorDetail.isVisible = err.detail.isNotBlank()
            } else {
                binding.errorCard.isVisible = false
            }
        }
        binding.btnClear.isVisible = state.error != null || currentMeta != null
        binding.urlInput.isEnabled = !vm.download.value.running
    }

    private fun renderMeta(meta: VideoMeta?) {
        currentMeta = meta
        if (meta == null) {
            binding.resultContainer.isVisible = false
            binding.stepsCard.isVisible = true
            binding.downloadCard.isVisible = false
            binding.doneCard.isVisible = false
            binding.btnClear.isVisible = vm.fetch.value.error != null
            ThumbnailLoader.clearTarget(binding.thumbImage)
            videoAdapter.submit(emptyList(), null)
            audioAdapter.submit(emptyList(), null)
            return
        }
        binding.resultContainer.isVisible = true
        binding.stepsCard.isVisible = false
        binding.downloadCard.isVisible = true
        binding.btnClear.isVisible = true

        binding.videoTitle.text = meta.title
        binding.thumbDuration.text = Formatters.humanDuration(meta.duration)
        val bits = ArrayList<String>()
        if (meta.uploader.isNotBlank()) bits += meta.uploader
        Formatters.formatViews(meta.viewCount).takeIf { it.isNotBlank() }?.let { bits += it }
        bits += Formatters.humanDuration(meta.duration)
        Formatters.formatDate(meta.uploadDate).takeIf { it.isNotBlank() }?.let { bits += it }
        binding.videoMeta.text = bits.joinToString(" · ")

        val thumbUrl = ThumbnailLoader.thumbnailUrl(meta.id, meta.thumbnailUrl)
        if (thumbUrl != null) ThumbnailLoader.load(thumbUrl, binding.thumbImage) else ThumbnailLoader.clearTarget(binding.thumbImage)

        val selectedId = vm.selected.value?.id
        videoAdapter.submit(meta.videoOptions, selectedId)
        audioAdapter.submit(meta.audioOptions, selectedId)
        binding.videoCount.text = meta.videoOptions.size.toString()
        binding.audioCount.text = meta.audioOptions.size.toString()
        binding.audioCount.isVisible = meta.audioOptions.isNotEmpty()
        binding.audioList.isVisible = meta.audioOptions.isNotEmpty()
        binding.formatsEmpty.isVisible = meta.videoOptions.isEmpty() && meta.audioOptions.isEmpty()
    }

    private fun renderSelected(option: FormatOption?) {
        videoAdapter.setSelected(option?.id)
        audioAdapter.setSelected(option?.id)
        val dl = vm.download.value
        if (option == null) {
            binding.selectedTitle.text = getString(R.string.home_selected_none)
            binding.selectedDetail.text = getString(R.string.home_selected_none_sub)
            binding.selectedIcon.setImageResource(R.drawable.ic_download)
            binding.btnDownload.isEnabled = false
            return
        }
        binding.selectedTitle.text = option.title
        val desc = option.sub.ifBlank { getString(R.string.home_pick_best_sub) }
        binding.selectedDetail.text = "$desc · ${getString(R.string.library_save_to)} ${com.tahakelley.dis.data.Storage.displayFolder(currentFolder)}"
        binding.selectedIcon.setImageResource(
            if (option.kind == FormatKind.AUDIO) R.drawable.ic_music else R.drawable.ic_download
        )
        binding.btnDownload.isEnabled = !dl.running
    }

    private fun renderDownload(dl: DownloadUi) {
        binding.btnDownload.isEnabled = vm.selected.value != null && !dl.running
        binding.btnDownload.isVisible = !dl.running
        binding.btnCancel.isVisible = dl.running
        binding.btnCancel.isEnabled = dl.running
        binding.downloadProgressBox.isVisible = dl.running
        binding.urlInput.isEnabled = !dl.running
        binding.btnFetch.isEnabled = !dl.running && !vm.fetch.value.loading
        binding.btnPaste.isEnabled = !dl.running

        if (dl.running) {
            val indeterminate = dl.stage == Stage.STARTING || dl.percent <= 0
            binding.downloadProgress.isIndeterminate = indeterminate
            if (!indeterminate) binding.downloadProgress.setProgressCompat(dl.percent, true)
            binding.downloadStatus.text = stageLabel(requireContext(), dl.stage)
            binding.downloadPercent.text = if (indeterminate) "" else "${dl.percent}%"
            val stats = ArrayList<String>()
            dl.speed.takeIf { it.isNotBlank() }?.let { stats += it }
            if (dl.eta.isNotBlank()) stats += getString(R.string.home_eta_left, dl.eta)
            dl.sizeText.takeIf { it.isNotBlank() }?.let { stats += it }
            binding.downloadStats.text = stats.joinToString(" · ")
            binding.downloadStats.isVisible = stats.isNotEmpty()
        }

        val err = dl.error
        if (err != null) {
            binding.downloadError.isVisible = true
            binding.downloadError.text = buildString {
                append(err.title)
                if (err.detail.isNotBlank()) append('\n').append(err.detail)
            }
        } else {
            binding.downloadError.isVisible = false
        }
    }

    private fun renderDone(done: DoneUi?) {
        if (done == null) {
            binding.doneCard.isVisible = false
            return
        }
        val r = done.record
        binding.doneCard.isVisible = true
        val file = java.io.File(r.path)
        val size = Formatters.humanSize(r.sizeBytes)
        binding.doneDetail.text = buildString {
            append("Movies/$currentFolder/${file.name}")
            append(" · ${r.formatLabel}")
            if (size.isNotBlank()) append(" · $size")
        }
    }
}
