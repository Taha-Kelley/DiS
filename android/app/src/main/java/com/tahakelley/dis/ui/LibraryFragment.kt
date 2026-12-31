package com.tahakelley.dis.ui

import android.os.Bundle
import android.view.View
import android.widget.Toast
import androidx.core.view.isVisible
import androidx.fragment.app.Fragment
import androidx.fragment.app.activityViewModels
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import androidx.recyclerview.widget.LinearLayoutManager
import com.google.android.material.dialog.MaterialAlertDialogBuilder
import com.tahakelley.dis.MainActivity
import com.tahakelley.dis.R
import com.tahakelley.dis.data.DownloadRecord
import com.tahakelley.dis.data.Storage
import com.tahakelley.dis.databinding.FragmentLibraryBinding
import com.tahakelley.dis.util.Formatters
import kotlinx.coroutines.launch

class LibraryFragment : Fragment(R.layout.fragment_library) {

    private var _binding: FragmentLibraryBinding? = null
    private val binding get() = _binding!!
    private val vm: MainViewModel by activityViewModels()
    private lateinit var adapter: LibraryAdapter

    override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
        super.onViewCreated(view, savedInstanceState)
        _binding = FragmentLibraryBinding.bind(view)

        adapter = LibraryAdapter(
            onOpen = { RecordActions.open(requireContext(), it) },
            onShare = { RecordActions.share(requireContext(), it) },
            onRemove = { confirmRemove(it) },
        )
        binding.libraryList.layoutManager = LinearLayoutManager(requireContext())
        binding.libraryList.adapter = adapter
        binding.libraryList.itemAnimator = null

        binding.btnFolderChoose.setOnClickListener { FolderDialog.show(requireContext(), vm) }
        binding.btnEmptyHome.setOnClickListener { (activity as? MainActivity)?.selectTab(R.id.nav_home) }
        binding.btnClearList.setOnClickListener { confirmClear() }

        viewLifecycleOwner.lifecycleScope.launch {
            viewLifecycleOwner.repeatOnLifecycle(Lifecycle.State.STARTED) {
                launch { vm.history.collect { render(vm.folder.value, it) } }
                launch { vm.folder.collect { render(it, vm.history.value) } }
            }
        }
    }

    override fun onResume() {
        super.onResume()
        vm.refreshHistory()
        _binding?.libraryList?.adapter?.let { if (it.itemCount > 0) it.notifyItemRangeChanged(0, it.itemCount) }
    }

    override fun onDestroyView() {
        super.onDestroyView()
        _binding = null
    }

    private fun toast(text: String) = Toast.makeText(requireContext(), text, Toast.LENGTH_SHORT).show()

    private fun render(folder: String, list: List<DownloadRecord>) {
        val b = _binding ?: return
        b.libraryFolder.text = Storage.displayFolder(folder)
        b.libraryEmptyDesc.text = getString(R.string.library_empty_desc, folder)
        b.librarySummary.text = if (list.isEmpty()) {
            getString(R.string.library_summary_empty)
        } else {
            // Only count files that are still on the device for the total size.
            val present = list.filter { Storage.exists(it) }
            getString(R.string.library_summary, list.size, Formatters.humanSize(present.sumOf { it.sizeBytes }).ifEmpty { "0 B" })
        }
        b.libraryEmpty.isVisible = list.isEmpty()
        b.libraryList.isVisible = list.isNotEmpty()
        b.btnClearList.isVisible = list.isNotEmpty()
        adapter.submit(list)
    }

    private fun confirmRemove(record: DownloadRecord) {
        val folder = vm.folder.value
        MaterialAlertDialogBuilder(requireContext())
            .setTitle(R.string.library_remove_title)
            .setMessage(getString(R.string.library_remove_message, folder))
            .setNegativeButton(R.string.common_cancel, null)
            .setPositiveButton(R.string.library_remove_yes) { _, _ ->
                vm.removeRecord(record)
                toast(getString(R.string.library_removed_toast, folder))
            }
            .show()
    }

    private fun confirmClear() {
        val folder = vm.folder.value
        MaterialAlertDialogBuilder(requireContext())
            .setTitle(R.string.library_clear_title)
            .setMessage(getString(R.string.library_clear_message, folder))
            .setNegativeButton(R.string.common_cancel, null)
            .setPositiveButton(R.string.library_clear_yes) { _, _ ->
                vm.clearHistory()
                toast(getString(R.string.library_history_cleared_toast))
            }
            .show()
    }
}
