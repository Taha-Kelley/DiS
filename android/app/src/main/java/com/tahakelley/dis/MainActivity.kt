package com.tahakelley.dis

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import android.widget.Toast
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat
import androidx.core.view.ViewCompat
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.fragment.app.Fragment
import androidx.activity.viewModels
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import com.tahakelley.dis.databinding.ActivityMainBinding
import com.tahakelley.dis.ui.HomeFragment
import com.tahakelley.dis.ui.LibraryFragment
import com.tahakelley.dis.ui.MainViewModel
import com.tahakelley.dis.ui.SettingsFragment
import com.tahakelley.dis.ui.UiEvent
import kotlinx.coroutines.launch

class MainActivity : AppCompatActivity() {

    private lateinit var binding: ActivityMainBinding
    private val vm: MainViewModel by viewModels()
    private var currentTab = R.id.nav_home

    private val notificationPermission = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { /* Denied is fine: in-app progress still works. */ }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        binding = ActivityMainBinding.inflate(layoutInflater)
        setContentView(binding.root)

        WindowCompat.setDecorFitsSystemWindows(window, false)
        ViewCompat.setOnApplyWindowInsetsListener(binding.mainRoot) { view, insets ->
            val bars = insets.getInsets(
                WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.displayCutout()
            )
            val ime = insets.getInsets(WindowInsetsCompat.Type.ime())
            view.setPadding(bars.left, bars.top, bars.right, maxOf(bars.bottom, ime.bottom))
            insets
        }

        binding.bottomNav.setOnItemSelectedListener { item ->
            showTab(item.itemId)
            true
        }

        if (savedInstanceState == null) {
            currentTab = R.id.nav_home
            binding.bottomNav.selectedItemId = R.id.nav_home
            showTab(R.id.nav_home)
            requestNotificationPermission()
        } else {
            currentTab = savedInstanceState.getInt(KEY_TAB, R.id.nav_home)
            binding.bottomNav.selectedItemId = currentTab
        }

        vm.startEngine()
        if (savedInstanceState == null) handleShareIntent(intent)

        lifecycleScope.launch {
            repeatOnLifecycle(Lifecycle.State.STARTED) {
                vm.events.collect { event ->
                    when (event) {
                        is UiEvent.Toast -> Toast.makeText(this@MainActivity, event.text, Toast.LENGTH_SHORT).show()
                        UiEvent.OpenLibraryTab -> selectTab(R.id.nav_library)
                        UiEvent.OpenHomeTab -> selectTab(R.id.nav_home)
                        UiEvent.OpenSettingsTab -> selectTab(R.id.nav_settings)
                        is UiEvent.EngineUpdated -> Unit
                        is UiEvent.PrefillUrl -> Unit
                    }
                }
            }
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        handleShareIntent(intent)
    }

    /** A YouTube link shared from another app lands in Home and is fetched right away. */
    private fun handleShareIntent(intent: Intent?) {
        if (intent?.action != Intent.ACTION_SEND) return
        val text = intent.getStringExtra(Intent.EXTRA_TEXT) ?: return
        val url = com.tahakelley.dis.util.UrlNormalizer.normalize(text) ?: return
        selectTab(R.id.nav_home)
        vm.emitPrefill(url)
        vm.fetch(url)
    }

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        outState.putInt(KEY_TAB, currentTab)
    }

    /** Switches the bottom-navigation tab (also used by buttons inside fragments). */
    fun selectTab(itemId: Int) {
        if (binding.bottomNav.selectedItemId == itemId) {
            showTab(itemId)
        } else {
            binding.bottomNav.selectedItemId = itemId
        }
    }

    private fun showTab(itemId: Int) {
        currentTab = itemId
        val fm = supportFragmentManager
        val tx = fm.beginTransaction()
        val tags = mapOf(
            R.id.nav_home to TAG_HOME,
            R.id.nav_library to TAG_LIBRARY,
            R.id.nav_settings to TAG_SETTINGS,
        )
        for ((id, tag) in tags) {
            val existing = fm.findFragmentByTag(tag)
            if (id == itemId) {
                if (existing == null) {
                    tx.add(R.id.content_container, createFragment(id), tag)
                } else {
                    tx.show(existing)
                }
            } else if (existing != null) {
                tx.hide(existing)
            }
        }
        tx.commit()
    }

    private fun createFragment(id: Int): Fragment = when (id) {
        R.id.nav_library -> LibraryFragment()
        R.id.nav_settings -> SettingsFragment()
        else -> HomeFragment()
    }

    private fun requestNotificationPermission() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            val granted = ContextCompat.checkSelfPermission(this, Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED
            if (!granted) notificationPermission.launch(Manifest.permission.POST_NOTIFICATIONS)
        }
    }

    companion object {
        private const val KEY_TAB = "tab"
        private const val TAG_HOME = "tab_home"
        private const val TAG_LIBRARY = "tab_library"
        private const val TAG_SETTINGS = "tab_settings"
    }
}
