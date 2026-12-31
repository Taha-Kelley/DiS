package com.tahakelley.dis.ui

import android.app.Application
import android.content.Context
import android.os.SystemClock
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.tahakelley.dis.R
import com.tahakelley.dis.data.AppPrefs
import com.tahakelley.dis.data.DownloadRecord
import com.tahakelley.dis.data.FormatKind
import com.tahakelley.dis.data.FormatOption
import com.tahakelley.dis.data.HistoryStore
import com.tahakelley.dis.data.Storage
import com.tahakelley.dis.data.VideoMeta
import com.tahakelley.dis.engine.DownloadCanceledException
import com.tahakelley.dis.engine.EngineFailure
import com.tahakelley.dis.engine.EngineUpdater
import com.tahakelley.dis.engine.LibEngine
import com.tahakelley.dis.engine.Stage
import com.tahakelley.dis.engine.UpdateOutcome
import com.tahakelley.dis.util.ErrorMapper
import com.tahakelley.dis.util.FriendlyError
import com.tahakelley.dis.util.UrlNormalizer
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asSharedFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.File

data class EngineUi(
    val ready: Boolean = false,
    val checking: Boolean = false,
    val error: FriendlyError? = null,
)

data class FetchUi(
    val loading: Boolean = false,
    val error: FriendlyError? = null,
)

data class DownloadUi(
    val running: Boolean = false,
    val option: FormatOption? = null,
    val percent: Int = 0,
    val stage: Stage = Stage.STARTING,
    val speed: String = "",
    val eta: String = "",
    val sizeText: String = "",
    val error: FriendlyError? = null,
)

data class DoneUi(val record: DownloadRecord)

data class UpdateUi(
    val checking: Boolean = false,
    val message: String? = null,
)

sealed interface UiEvent {
    data class Toast(val text: String) : UiEvent
    object OpenLibraryTab : UiEvent
    object OpenHomeTab : UiEvent
    object OpenSettingsTab : UiEvent
    data class EngineUpdated(val version: String) : UiEvent
    data class PrefillUrl(val url: String) : UiEvent
}

fun stageLabel(context: Context, stage: Stage): String = context.getString(
    when (stage) {
        Stage.STARTING -> R.string.home_status_starting
        Stage.VIDEO -> R.string.home_status_video
        Stage.AUDIO -> R.string.home_status_audio
        Stage.MERGING -> R.string.home_status_merging
        Stage.CONVERTING -> R.string.home_status_converting
        Stage.FINISHING -> R.string.home_status_finalizing
        Stage.DONE -> R.string.home_status_done
    }
)

/** Single source of truth for every screen; survives configuration changes. */
class MainViewModel(app: Application) : AndroidViewModel(app) {

    private val prefs = AppPrefs(app)
    private val historyStore = HistoryStore(app)

    private val _engine = MutableStateFlow(EngineUi())
    val engine: StateFlow<EngineUi> = _engine.asStateFlow()

    private val _fetch = MutableStateFlow(FetchUi())
    val fetch: StateFlow<FetchUi> = _fetch.asStateFlow()

    private val _meta = MutableStateFlow<VideoMeta?>(null)
    val meta: StateFlow<VideoMeta?> = _meta.asStateFlow()

    private val _selected = MutableStateFlow<FormatOption?>(null)
    val selected: StateFlow<FormatOption?> = _selected.asStateFlow()

    private val _download = MutableStateFlow(DownloadUi())
    val download: StateFlow<DownloadUi> = _download.asStateFlow()

    private val _done = MutableStateFlow<DoneUi?>(null)
    val done: StateFlow<DoneUi?> = _done.asStateFlow()

    private val _history = MutableStateFlow<List<DownloadRecord>>(emptyList())
    val history: StateFlow<List<DownloadRecord>> = _history.asStateFlow()

    private val _folder = MutableStateFlow(prefs.folderName)
    val folder: StateFlow<String> = _folder.asStateFlow()

    private val _update = MutableStateFlow(UpdateUi())
    val update: StateFlow<UpdateUi> = _update.asStateFlow()

    private val _events = MutableSharedFlow<UiEvent>(extraBufferCapacity = 16)
    val events: SharedFlow<UiEvent> = _events.asSharedFlow()

    private var engineJob: Job? = null
    private var fetchJob: Job? = null
    private var downloadJob: Job? = null
    private var activeProcessId: String? = null

    init {
        _history.value = historyStore.load()
    }

    // ------------------------------------------------------------------ engine

    fun startEngine() {
        if (_engine.value.ready || engineJob?.isActive == true) return
        _engine.value = EngineUi(checking = true)
        val app = getApplication<Application>()
        engineJob = viewModelScope.launch {
            val err = withContext(Dispatchers.IO) { LibEngine.ensureReady(app) }
            _engine.value = EngineUi(ready = err == null, checking = false, error = err)
        }
    }

    fun engineVersions() = LibEngine.versions(getApplication())

    // ------------------------------------------------------------------- fetch

    fun initialUrl(): String = prefs.lastUrl

    /** Puts [url] into the Home input; used when a link is shared into DiS. */
    fun emitPrefill(url: String) {
        _events.tryEmit(UiEvent.PrefillUrl(url))
    }

    fun fetch(rawUrl: String) {
        val app = getApplication<Application>()
        if (_download.value.running) {
            _events.tryEmit(UiEvent.Toast(app.getString(R.string.home_already_downloading)))
            return
        }
        val url = UrlNormalizer.normalize(rawUrl)
        if (url == null) {
            val empty = rawUrl.trim().isEmpty()
            _fetch.value = FetchUi(
                error = FriendlyError(
                    "input",
                    app.getString(if (empty) R.string.error_url_empty_title else R.string.error_url_invalid_title),
                    app.getString(if (empty) R.string.error_url_empty_detail else R.string.error_url_invalid_detail),
                )
            )
            return
        }
        prefs.lastUrl = rawUrl.trim()
        fetchJob?.cancel()
        _meta.value = null
        _selected.value = null
        _fetch.value = FetchUi(loading = true)
        _done.value = null
        _download.value = DownloadUi()
        fetchJob = viewModelScope.launch {
            try {
                val result = withContext(Dispatchers.IO) {
                    val err = LibEngine.ensureReady(app)
                    if (err != null) {
                        _engine.value = EngineUi(ready = false, checking = false, error = err)
                        throw EngineFailure(err)
                    }
                    if (!_engine.value.ready) _engine.value = EngineUi(ready = true, checking = false)
                    LibEngine.fetch(app, url)
                }
                _meta.value = result
                val restored = prefs.selectedFormatId?.let { id -> result.allOptions.firstOrNull { it.id == id } }
                _selected.value = restored
                    ?: result.videoOptions.firstOrNull { it.id != "best" && !it.audioOnlyVideo }
                    ?: result.videoOptions.firstOrNull { it.id == "best" }
                    ?: result.allOptions.firstOrNull()
                _fetch.value = FetchUi()
            } catch (e: EngineFailure) {
                _fetch.value = FetchUi(error = e.error)
            } catch (e: CancellationException) {
                throw e
            } catch (e: Throwable) {
                _fetch.value = FetchUi(error = ErrorMapper.classify(e.message ?: e.javaClass.simpleName))
            }
        }
    }

    /** Clears the fetched result and any messages, keeping the pasted link. */
    fun clearResult() {
        if (_download.value.running) return
        fetchJob?.cancel()
        _meta.value = null
        _selected.value = null
        _done.value = null
        _fetch.value = FetchUi()
        _download.value = DownloadUi()
    }

    fun selectOption(option: FormatOption) {
        if (_download.value.running) return
        _selected.value = option
        prefs.selectedFormatId = option.id
        if (_download.value.error != null) _download.value = _download.value.copy(error = null)
    }

    // ---------------------------------------------------------------- download

    fun startDownload() {
        val app = getApplication<Application>()
        val meta = _meta.value
        if (meta == null) {
            _events.tryEmit(UiEvent.Toast(app.getString(R.string.home_toast_paste_first)))
            return
        }
        val option = _selected.value
        if (option == null) {
            _events.tryEmit(UiEvent.Toast(app.getString(R.string.home_toast_select_format)))
            return
        }
        if (_download.value.running) {
            _events.tryEmit(UiEvent.Toast(app.getString(R.string.home_already_downloading)))
            return
        }
        val folder = prefs.folderName
        val stagedDir = Storage.stagingDir(app)
        try {
            stagedDir.listFiles()?.forEach { it.deleteRecursively() }
        } catch (_: Throwable) {
        }
        val baseName = Storage.uniqueBaseName(Storage.publicDir(folder), meta.title, meta.id)
        val processId = LibEngine.newProcessId()
        activeProcessId = processId
        _done.value = null
        _download.value = DownloadUi(running = true, option = option, percent = 0, stage = Stage.STARTING)
        DownloadNotifier.notifyProgress(app, meta.title, app.getString(R.string.home_status_starting), 0)

        downloadJob = viewModelScope.launch {
            try {
                val record = withContext(Dispatchers.IO) {
                    var lastNotify = 0L
                    val staged = LibEngine.download(
                        context = app,
                        url = meta.webpageUrl,
                        title = meta.title,
                        option = option,
                        dir = stagedDir,
                        baseName = baseName,
                        processId = processId,
                    ) { snap ->
                        if (_download.value.running) {
                            _download.value = _download.value.copy(
                                percent = snap.percent,
                                stage = snap.stage,
                                speed = snap.speed,
                                eta = snap.eta,
                                sizeText = snap.sizeText,
                                error = null,
                            )
                        }
                        val now = SystemClock.elapsedRealtime()
                        val majorChange = snap.stage == Stage.MERGING || snap.stage == Stage.CONVERTING ||
                            snap.stage == Stage.FINISHING || snap.stage == Stage.DONE
                        if (now - lastNotify >= 500 || majorChange) {
                            lastNotify = now
                            DownloadNotifier.notifyProgress(app, meta.title, stageLabel(app, snap.stage), snap.percent)
                        }
                    }
                    val published = Storage.publish(app, staged, folder, option.kind, meta.duration, meta.title)
                    if (!published.success || published.finalPath == null) {
                        throw EngineFailure(
                            FriendlyError(
                                "storage",
                                app.getString(R.string.home_download_error_size),
                                published.error ?: app.getString(R.string.error_storage),
                            )
                        )
                    }
                    val rec = DownloadRecord(
                        id = meta.id + "-" + System.currentTimeMillis(),
                        title = meta.title,
                        uploader = meta.uploader,
                        formatLabel = option.title,
                        kind = option.kind,
                        path = published.finalPath,
                        sizeBytes = File(published.finalPath).length(),
                        timestamp = System.currentTimeMillis(),
                        durationSec = meta.duration,
                    )
                    _history.value = historyStore.add(rec)
                    prefs.librarySeen = true
                    rec
                }
                _download.value = _download.value.copy(running = false, percent = 100, stage = Stage.DONE, error = null)
                _done.value = DoneUi(record)
                _events.tryEmit(UiEvent.Toast(app.getString(R.string.home_done_title)))
                DownloadNotifier.notifyDone(app, record)
            } catch (e: DownloadCanceledException) {
                _download.value = DownloadUi()
                _events.tryEmit(UiEvent.Toast(app.getString(R.string.home_toast_canceled)))
                DownloadNotifier.cancel(app)
            } catch (e: EngineFailure) {
                _download.value = _download.value.copy(running = false, error = e.error)
                DownloadNotifier.notifyFailed(app, meta.title, e.error.title)
            } catch (e: CancellationException) {
                throw e
            } catch (e: Throwable) {
                val fe = ErrorMapper.classify(e.message ?: e.javaClass.simpleName)
                _download.value = _download.value.copy(running = false, error = fe)
                DownloadNotifier.notifyFailed(app, meta.title, fe.title)
            } finally {
                activeProcessId = null
                try {
                    stagedDir.listFiles()?.forEach { it.deleteRecursively() }
                } catch (_: Throwable) {
                }
            }
        }
    }

    fun cancelDownload() {
        val processId = activeProcessId ?: return
        viewModelScope.launch(Dispatchers.IO) {
            LibEngine.cancel(processId)
        }
    }

    // ----------------------------------------------------------------- library

    fun refreshHistory() {
        _history.value = historyStore.load()
    }

    fun clearHistory() {
        _history.value = historyStore.clear()
    }

    fun removeRecord(record: DownloadRecord) {
        _history.value = historyStore.removeByPath(record.path)
    }

    /** Returns the cleaned folder name, or null if [raw] is not allowed. */
    fun selectFolder(raw: String): String? {
        val clean = AppPrefs.sanitizeFolderName(raw) ?: return null
        prefs.folderName = clean
        _folder.value = clean
        return clean
    }

    // ------------------------------------------------------------------ update

    fun checkEngineUpdate() {
        if (_update.value.checking) return
        val app = getApplication<Application>()
        _update.value = UpdateUi(checking = true, message = null)
        viewModelScope.launch {
            val current = LibEngine.installedVersion(app)
            val outcome = withContext(Dispatchers.IO) { EngineUpdater.checkAndInstall(app, current) }
            when (outcome) {
                is UpdateOutcome.UpToDate -> {
                    _update.value = UpdateUi(checking = false, message = app.getString(R.string.settings_engine_update_latest, outcome.latest))
                }
                is UpdateOutcome.Installed -> {
                    _update.value = UpdateUi(checking = false, message = app.getString(R.string.settings_engine_update_done, outcome.version))
                    _events.tryEmit(UiEvent.EngineUpdated(outcome.version))
                }
                is UpdateOutcome.Failed -> {
                    _update.value = UpdateUi(
                        checking = false,
                        message = app.getString(
                            if (outcome.kind == "network") R.string.settings_engine_update_no_network
                            else R.string.settings_engine_update_failed
                        ),
                    )
                }
            }
        }
    }
}
