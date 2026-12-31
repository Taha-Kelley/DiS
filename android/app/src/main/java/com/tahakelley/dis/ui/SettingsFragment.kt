package com.tahakelley.dis.ui

import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import androidx.activity.result.contract.ActivityResultContracts
import android.view.View
import android.view.ViewGroup
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import androidx.core.content.ContextCompat
import androidx.core.view.isVisible
import androidx.fragment.app.Fragment
import androidx.fragment.app.activityViewModels
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import com.google.android.material.dialog.MaterialAlertDialogBuilder
import com.tahakelley.dis.BuildConfig
import com.tahakelley.dis.R
import com.tahakelley.dis.ThemeManager
import com.tahakelley.dis.data.AppPrefs
import com.tahakelley.dis.data.Storage
import com.tahakelley.dis.databinding.FragmentSettingsBinding
import com.tahakelley.dis.engine.EnginePaths
import com.tahakelley.dis.util.Formatters
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

class SettingsFragment : Fragment(R.layout.fragment_settings) {

    private var _binding: FragmentSettingsBinding? = null
    private val binding get() = _binding!!
    private val vm: MainViewModel by activityViewModels()
    private val prefs by lazy { AppPrefs(requireContext().applicationContext) }

    private val cookiePicker = registerForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri != null) importCookies(uri)
    }

    override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
        super.onViewCreated(view, savedInstanceState)
        _binding = FragmentSettingsBinding.bind(view)

        binding.aboutVersion.text = getString(R.string.settings_about_version, BuildConfig.VERSION_NAME, "10")
        syncTheme(prefs.theme)

        binding.themeGroup.addOnButtonCheckedListener { _, checkedId, isChecked ->
            if (!isChecked) return@addOnButtonCheckedListener
            val value = when (checkedId) {
                R.id.theme_light -> AppPrefs.THEME_LIGHT
                R.id.theme_dark -> AppPrefs.THEME_DARK
                else -> AppPrefs.THEME_SYSTEM
            }
            if (prefs.theme != value) {
                prefs.theme = value
                ThemeManager.apply(value)
            }
        }

        binding.btnSettingsFolder.setOnClickListener { FolderDialog.show(requireContext(), vm) }
        binding.btnEngineUpdate.setOnClickListener { vm.checkEngineUpdate() }
        binding.btnClearHistory.setOnClickListener { confirmClearHistory() }
        binding.btnClearCache.setOnClickListener { clearCache() }
        binding.btnLicenses.setOnClickListener { showLicenses() }
        binding.btnSource.setOnClickListener { openSource() }
        binding.btnImportCookies.setOnClickListener { cookiePicker.launch(arrayOf("*/*")) }
        binding.btnClearCookies.setOnClickListener { removeCookies() }

        viewLifecycleOwner.lifecycleScope.launch {
            viewLifecycleOwner.repeatOnLifecycle(Lifecycle.State.STARTED) {
                launch { vm.engine.collect { renderEngine(it) } }
                launch { vm.update.collect { renderUpdate(it) } }
                launch { vm.folder.collect { renderFolder(it) } }
                launch {
                    vm.history.collect {
                        refreshStorageCounts()
                    }
                }
            }
        }
    }

    override fun onResume() {
        super.onResume()
        _binding?.let {
            syncTheme(prefs.theme)
            renderFolder(vm.folder.value)
            refreshStorageCounts()
            renderCookies()
        }
    }

    override fun onDestroyView() {
        super.onDestroyView()
        _binding = null
    }

    private fun toast(text: String) = Toast.makeText(requireContext(), text, Toast.LENGTH_SHORT).show()

    private fun syncTheme(theme: String) {
        val target = when (theme) {
            AppPrefs.THEME_LIGHT -> R.id.theme_light
            AppPrefs.THEME_DARK -> R.id.theme_dark
            else -> R.id.theme_system
        }
        if (binding.themeGroup.checkedButtonId != target) binding.themeGroup.check(target)
    }

    private fun renderFolder(folder: String) {
        binding.settingsFolderPath.text = Storage.displayPath(folder)
    }

    private fun renderEngine(state: EngineUi) {
        val b = _binding ?: return
        val v = vm.engineVersions()
        when {
            state.checking -> {
                b.engineVersions.text = getString(R.string.settings_engine_checking)
                b.engineHint.text = getString(R.string.settings_engine_init_hint)
            }
            state.ready -> {
                b.engineVersions.text = getString(R.string.settings_engine_versions, v.ytDlp, v.library)
                b.engineHint.text = getString(R.string.settings_engine_hint, v.bundled)
            }
            else -> {
                b.engineVersions.text = getString(R.string.settings_engine_not_ready)
                val err = state.error ?: vm.engine.value.error
                b.engineHint.text = if (err != null) {
                    getString(R.string.error_engine_init, listOf(err.title, err.detail).filter { it.isNotBlank() }.joinToString(" "))
                } else {
                    getString(R.string.settings_engine_init_hint)
                }
            }
        }
    }

    private fun renderUpdate(state: UpdateUi) {
        val b = _binding ?: return
        b.btnEngineUpdate.isEnabled = !state.checking
        b.btnEngineUpdate.setText(if (state.checking) R.string.settings_engine_update_checking_btn else R.string.settings_engine_update)
        b.engineUpdateSpinner.isVisible = state.checking
        b.engineUpdateNote.text = state.message ?: getString(R.string.settings_engine_update_note)
        renderEngine(vm.engine.value)
    }

    private fun refreshStorageCounts() {
        val app = requireContext().applicationContext
        viewLifecycleOwner.lifecycleScope.launch {
            val cacheBytes = withContext(Dispatchers.IO) { Storage.cacheSizeBytes(app) }
            val b = _binding ?: return@launch
            val cacheLabel = Formatters.humanSize(cacheBytes).ifEmpty { "0 B" }
            b.cacheSize.text = getString(R.string.settings_cache_value, cacheLabel)
            val count = vm.history.value.size
            b.historyCount.text = if (count == 1) getString(R.string.settings_history_count_one) else getString(R.string.settings_history_count, count)
            b.btnClearHistory.isEnabled = count > 0
        }
    }

    private fun confirmClearHistory() {
        val folder = vm.folder.value
        MaterialAlertDialogBuilder(requireContext())
            .setTitle(R.string.library_clear_title)
            .setMessage(getString(R.string.library_clear_message, folder))
            .setNegativeButton(R.string.common_cancel, null)
            .setPositiveButton(R.string.library_clear_yes) { _, _ ->
                vm.clearHistory()
                toast(getString(R.string.library_history_cleared_toast))
                refreshStorageCounts()
            }
            .show()
    }

    private fun clearCache() {
        val app = requireContext().applicationContext
        viewLifecycleOwner.lifecycleScope.launch {
            val freed = withContext(Dispatchers.IO) { Storage.clearCache(app) }
            if (freed > 0L) {
                val size = Formatters.humanSize(freed).ifEmpty { "$freed B" }
                toast(getString(R.string.settings_cache_cleared, size))
            } else {
                toast(getString(R.string.settings_cache_empty))
            }
            refreshStorageCounts()
        }
    }

    private fun renderCookies() {
        val app = requireContext().applicationContext
        viewLifecycleOwner.lifecycleScope.launch {
            val count = withContext(Dispatchers.IO) {
                val file = EnginePaths.cookiesFile(app)
                if (!file.isFile || file.length() == 0L) null else countCookies(file.readText())
            }
            val b = _binding ?: return@launch
            b.cookieStatus.text = if (count == null) {
                getString(R.string.settings_session_none)
            } else {
                getString(R.string.settings_session_loaded, count)
            }
            b.btnClearCookies.isVisible = count != null
        }
    }

    private fun countCookies(text: String): Int =
        text.lineSequence().count { line -> line.isNotBlank() && !line.startsWith("#") && line.count { it == '\t' } >= 6 }

    private fun importCookies(uri: Uri) {
        val app = requireContext().applicationContext
        viewLifecycleOwner.lifecycleScope.launch {
            val ok = withContext(Dispatchers.IO) {
                try {
                    val text = app.contentResolver.openInputStream(uri)?.bufferedReader(Charsets.UTF_8)?.use { input ->
                        val sb = StringBuilder()
                        val buf = CharArray(8192)
                        while (sb.length < 2_000_000) {
                            val n = input.read(buf)
                            if (n < 0) break
                            sb.append(buf, 0, n)
                        }
                        sb.toString()
                    } ?: return@withContext false
                    if (countCookies(text) == 0 || (!text.contains("youtube.com") && !text.contains("google.com"))) {
                        return@withContext false
                    }
                    EnginePaths.cookiesFile(app).writeText(text)
                    true
                } catch (_: Throwable) {
                    false
                }
            }
            toast(getString(if (ok) R.string.settings_session_imported_toast else R.string.settings_session_invalid))
            renderCookies()
        }
    }

    private fun removeCookies() {
        val app = requireContext().applicationContext
        viewLifecycleOwner.lifecycleScope.launch {
            withContext(Dispatchers.IO) {
                try {
                    EnginePaths.cookiesFile(app).delete()
                } catch (_: Throwable) {
                }
            }
            toast(getString(R.string.settings_session_removed_toast))
            renderCookies()
        }
    }

    private fun openSource() {
        val url = "https://github.com/Taha-Kelley/DiS-"
        try {
            startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
        } catch (_: ActivityNotFoundException) {
            toast(getString(R.string.settings_source_unavailable))
        } catch (_: Throwable) {
            toast(getString(R.string.settings_source_unavailable))
        }
    }

    private fun showLicenses() {
        val context = requireContext()
        val text = buildString {
            append("DiS for Android is free software built on open-source work by others. Thank you to every maintainer.\n\n")
            append("• yt-dlp — The Unlicense\nhttps://github.com/yt-dlp/yt-dlp\n\n")
            append("• youtubedl-android — GPL-3.0\nhttps://github.com/yausername/youtubedl-android\n\n")
            append("• FFmpeg, as bundled by youtubedl-android — GPL-3.0\nhttps://ffmpeg.org\n\n")
            append("• Python 3.12, embedded in the engine — PSF License\nhttps://www.python.org\n\n")
            append("• Inter typeface — SIL Open Font License 1.1\n\n")
            append("• Lucide icons — ISC License\n\n")
            append("• AndroidX & Material Components — Apache License 2.0\n\n")
            append("• DiS for Android source code — published at\nhttps://github.com/Taha-Kelley/DiS-\n\n")
            append("Full license texts for Inter and Lucide are bundled inside the app. yt-dlp, FFmpeg and Python keep their original licenses inside the engine.")
        }
        val density = context.resources.displayMetrics.density
        val pad = (20 * density).toInt()
        val body = TextView(context).apply {
            this.text = text
            setTextColor(ContextCompat.getColor(context, R.color.text_primary))
            textSize = 13f
            setLineSpacing(0f, 1.25f)
            setPadding(pad, (pad * 0.5f).toInt(), pad, 0)
        }
        val scroll = ScrollView(context).apply {
            addView(body, ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT))
        }
        MaterialAlertDialogBuilder(context)
            .setTitle(R.string.settings_licenses_title)
            .setView(scroll)
            .setPositiveButton(R.string.common_close, null)
            .show()
    }
}
