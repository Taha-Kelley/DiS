# DiS architecture

DiS is a single-process Windows desktop app: a PySide6 window on the main thread, Python
worker threads for yt-dlp, and two bundled helper executables (Node.js for YouTube's
JavaScript challenges and FFmpeg/FFprobe for muxing and audio conversion). Everything else —
settings, history, session, thumbnails — is plain files under `%LOCALAPPDATA%\DiS`.

For the user-facing walkthrough see [USER_GUIDE.md](USER_GUIDE.md).

## Contents

- [Design goals and boundaries](#design-goals-and-boundaries)
- [Technology stack](#technology-stack)
- [Module map](#module-map)
- [Data flow](#data-flow)
- [Threading model](#threading-model)
- [Format selection](#format-selection)
- [Error handling](#error-handling)
- [Session and cookie handling](#session-and-cookie-handling)
- [Persistence and paths](#persistence-and-paths)
- [UI and theme system](#ui-and-theme-system)
- [Packaging and bundled runtime](#packaging-and-bundled-runtime)
- [Build tooling](#build-tooling)
- [Testing and verification](#testing-and-verification)
- [Extension points and known limitations](#extension-points-and-known-limitations)

## Design goals and boundaries

1. **Fully local.** No DiS servers, accounts, telemetry, ads, update checks or license
   validation exist in the codebase. The only network endpoints contacted are YouTube, its
   thumbnail CDN and the page assets yt-dlp needs to extract formats.
2. **Explicit network use.** A connection is made only after the user presses Fetch or
   Download. `dis_app/engine.py` is the only module that touches the network.
3. **No quality cap, no watermark.** Every format YouTube exposes to the current session is
   presented; nothing is added to the media.
4. **Clean cancellation.** Cancelling or failing a download removes every temporary file that
   run created, while finished and unrelated files are never touched.
5. **Portable output.** The packaged app is a folder with Node.js, FFmpeg/FFprobe and all
   assets inside; user data lives separately in `%LOCALAPPDATA%\DiS`.

## Technology stack

| Layer | Choice | Version pinned in the repository |
| --- | --- | --- |
| Language | Python (tested on 3.12.10) | `requirements.txt` |
| GUI | PySide6 / Qt 6 (Widgets, Svg) | 6.12.1 |
| Extraction | yt-dlp + yt-dlp-ejs | 2026.12.12 / 0.9.0 |
| JS challenge runtime | Node.js (bundled in `_internal\runtime`) | 24.13.1 in the tested build |
| Muxing / audio | FFmpeg + FFprobe (gyan.dev essentials) | 9.0.1 in the tested build |
| HTTP | requests, urllib3, certifi, brotli | 2.34.2 / 2.8.1 / 2026.11.20 / 1.2.1 |
| Audio metadata | mutagen, pycryptodomex (+ yt-dlp extras) | 1.48.1 / 3.24.2 |
| Packaging | PyInstaller (onedir) | 6.22.3 |
| Tests | pytest | 9.2.0 |

The interface is drawn with custom QSS generated from design tokens; no web view or JS UI
framework is involved.

## Module map

```text
main.py                 Entry point: AppUserModelID, DIS_SCRIPT hook, QApplication, fonts,
                        global exception hook → dialog + %LOCALAPPDATA%\DiS\error.log
DiS.spec                PyInstaller onedir spec (datas, hidden imports, icon, version info)
requirements.txt        Runtime dependencies
requirements-dev.txt    pytest, PyInstaller
dis_app/
  __init__.py           __version__ = "1.0.0"
  paths.py              Data-folder paths, asset resolution (dev vs. PyInstaller), default output dir
  store.py              JSON store: settings, history, account; atomic writes
  cookies.py            MediaHuman registry import, Netscape cookies.txt import, sign-out
  engine.py             URL normalisation, yt-dlp options, format selection, thumbnail fetch,
                        DownloadWorker (QThread), error mapping, env detection
  theme.py              Preset b56mLA tokens (Dark/Light), OKLCH→sRGB, QSS generator, Inter fonts
  icons.py              Lucide SVG rendering via QSvgRenderer; app icon and logo
  lucide_data.py        Generated Lucide path data (subset used by the UI)
  widgets.py            Shared widgets: title bar, nav rail, buttons, badges, segmented control,
                        switch, spinner, toast, progress bars, shadows
  home.py               HomePage, VideoDetail, DownloadCard, SuccessCard, DownloadBar,
                        _FetchThread, recents and footer placement
  pages.py              LibraryPage (HistoryCard), SettingsPage with General / Appearance /
                        Account / About tabs
  app.py                DiSApp: frameless rounded window, navigation, theme switching,
                        history helpers, file/folder open, confirm dialog
  assets/               logo.svg, Inter fonts (*.ttf + licence), Lucide licence
tools/
  make_assets.py        Renders logo.svg into build/DiS.ico (multi-size) and version_info.txt
  make_icons.py         Regenerates dis_app/lucide_data.py from a lucide-static icons folder
  make_runtime.py       Copies local node.exe + ffmpeg/ffprobe into runtime/
tests/                  Offline pytest suite and sanitised metadata fixture
docs/                   This document, the user guide and screenshots
.github/                CI workflow, issue forms, PR template, Dependabot
```

## Data flow

```text
User pastes link
      │
      ▼
HomePage.start_fetch()
  ├─ engine.normalize_url(text) ──► EngineError("input") ──► inline error card
  └─ _FetchThread(QThread)
         └─ engine.fetch_video_info(url)
               ├─ yt_dlp.YoutubeDL(_base_opts + skip_download).extract_info(url, download=False)
               ├─ playlist / live / missing-format checks
               ├─ _build_options(info) ──► ([QualityOption…] video, [QualityOption…] audio)
               ├─ _download_thumbnail(thumbnail, id) ──► %LOCALAPPDATA%\DiS\thumbs\<id>.jpg
               └─ VideoInfo
      │  ok(info) / fail(kind, title, detail)
      ▼
VideoDetail.set_video(info)
      │  user selects a row and presses Download
      ▼
engine.DownloadWorker(QThread)
      ├─ yt_dlp.YoutubeDL(download_opts).extract_info(url, download=True)
      │      progress hooks ──► progress(dict) ──► DownloadCard
      │      postprocessor hooks ──► stage(str) ──► stage label
      └─ done(result) / failed(kind, title, detail) / canceled()
      │
      ▼
DiSApp.add_history(result, option, thumb_path) ──► %LOCALAPPDATA%\DiS\history.json
Library and Home recents refresh; SuccessCard offers Open file / Show in folder
```

### Fetch details

`fetch_video_info`:

1. Normalises the link (`normalize_url`): accepts a URL inside arbitrary text, bare 11-character
   video IDs and scheme-less `youtube.com/…` / `youtu.be/…` forms.
2. Requires a usable Node.js (`find_node`); otherwise raises `EngineError("runtime", …)`.
3. Runs yt-dlp with cookies if `cookies.txt` exists, `noplaylist`, `windowsfilenames`, a local
   cache dir, 25 s socket timeout, 5 retries, and `js_runtimes = {"node": {"path": node}}`.
4. Rejects playlists/channels, live streams, redirect-style responses without formats and
   videos with no usable formats.
5. Builds the option lists, caches the best thumbnail (reused if already > 500 bytes) and
   returns a `VideoInfo` dataclass.

### Download details

`DownloadWorker` runs yt-dlp with:

- `outtmpl` = `<output_dir>/%(title)s [<tag>].%(ext)s` where the tag is the selected quality
  (`2160p60`, `1080p60`, `720p60`, `480p`, …), or `MP3 320kbps`, `MP3 192kbps`, `MP3 128kbps`,
  `M4A`, `WAV`;
- `overwrites: False`, `noplaylist: True`, `windowsfilenames: True`, `retries: 10`,
  `fragment_retries: 10`, `concurrent_fragment_downloads: 4`, plus the same runtime/cookie
  options as fetch;
- format/merge settings from the chosen `QualityOption` (see below);
- optional `postprocessors` list for audio conversion, metadata and cover art.

It tracks the target file names seen in progress hooks so cancellation can remove exactly
the partial artefacts of this run (`_strip_partial_suffix`, `_partial_files`,
`_remove_partials`, `_cleanup_partial`). Progress emission is throttled to roughly 12 updates
per second. On success it resolves the final file path (from `requested_downloads`, `filepath`
or the prepared name plus known extensions), deletes thumbnail sidecars that should not
remain, and emits `done` with `{file_path, size, title, id, uploader, duration, webpage_url,
ext, kind}`.

## Threading model

- The Qt main thread owns all widgets and all file-store writes from the UI.
- `_FetchThread` (in `home.py`) calls `fetch_video_info` off the UI thread and reports back via
  signals. A monotonically increasing `_fetch_token` discards stale results if the user starts
  another fetch or leaves the view.
- `DownloadWorker` (a `QThread`) runs the download and emits `progress`, `stage`, `done`,
  `failed` and `canceled`. `cancel()` sets a `threading.Event`; the progress hook raises
  `yt_dlp.utils.DownloadCancelled` so yt-dlp unwinds promptly, and the `finally` path cleans up
  partial files.
- Only one fetch or download runs at a time per window; the Fetch button and detail controls
  are disabled while work is in progress.
- `DiSApp.closeEvent` asks for confirmation while a download is running, calls
  `HomePage.shutdown()` (cancel worker, wait for it) and then accepts the close.
- Thumbnails are fetched once per video on the fetch thread.

## Format selection

`_build_options(info)` is pure and covered by offline tests.

**Filtering.** `_usable(f)` drops storyboards (`format_note == "storyboard"`), `mhtml` formats,
non-HTTP(S)/HLS protocols and formats without a `url` or `fragments`.

**Video options.** Usable formats are split into audio-only, video-only and progressive.
Candidates are grouped by `height` (descending, heights below 120 px ignored). For each height:

- the best video-only stream is chosen by a descending sort on frame rate, then codec
  preference (H.264 → AV1 → VP9, i.e. maximum compatibility first), then bitrate; it is paired
  with the best audio-only stream compatible with the video container (`_pick_audio_for_video`,
  preferring AAC/M4A for MP4 output and WebM/Opus for WebM);
- otherwise the best progressive stream (by the same codec preference, then bitrate) is used
  on its own;
- the output container is MP4 when video and audio are both MP4/M4A, WebM when both are WebM,
  otherwise MKV (`_merged_ext`); `merge_output_format` is set accordingly;
- the row title is `<height>p` plus the rounded frame rate when it is 50 fps or higher (for
  example `2160p60`); `4K` / `2K` badges mark 2160p / 1440p and HDR adds an `HDR` suffix;
  estimated size sums the selected streams' sizes (`filesize`, `filesize_approx` or bitrate ×
  duration).

**Audio options.** From the audio-only streams:

| Option | Source stream | Post-processors |
| --- | --- | --- |
| MP3 · 320 kbps | best audio overall, excluding AC-3 / E-AC-3 (`_pick_best_audio`, prefers AAC/Opus, then bitrate) | FFmpegExtractAudio → mp3 @320, FFmpegMetadata, EmbedThumbnail |
| MP3 · 192 kbps | same | FFmpegExtractAudio → mp3 @192, FFmpegMetadata, EmbedThumbnail |
| MP3 · 128 kbps | same | FFmpegExtractAudio → mp3 @128, FFmpegMetadata, EmbedThumbnail |
| M4A · AAC | best M4A (`prefer_m4a=True`) | FFmpegExtractAudio → m4a (copy), FFmpegMetadata |
| WAV · Lossless | best audio overall | FFmpegExtractAudio → wav, FFmpegMetadata |

MP3 rows set `writethumbnail` so cover art can be embedded; the estimated MP3 size uses the
target bitrate × duration.

## Error handling

`friendly_error(raw)` maps yt-dlp error text to `(kind, title, detail)`:

| `kind` | Triggers (examples) |
| --- | --- |
| `session` | "sign in to confirm", bot check, login required, age restriction |
| `private` | private video |
| `members` | members-only / join this channel |
| `unavailable` | video unavailable |
| `url` | unsupported URL |
| `formats` | no video formats / requested format not available |
| `network` | DNS, connection, timeout, SSL, proxy, HTTP 5xx errors |
| `generic` | anything else; ANSI codes stripped, whitespace collapsed, detail capped at 320 chars |

`EngineError` raised directly by the engine covers `input` (bad link), `runtime` (Node.js
missing), `playlist` and `live`. The UI shows the title and detail in an inline error card
(fetch) or the progress card (download) and keeps the app usable.

Unhandled exceptions in the GUI go through `sys.excepthook` in `main.py`: a message box is
shown and the traceback is appended to `%LOCALAPPDATA%\DiS\error.log`. Worker threads catch
engine failures and report them through signals instead of letting them escape.

## Session and cookie handling

- **Storage.** `%LOCALAPPDATA%\DiS\cookies.txt` in Netscape format, readable only through
  `paths.cookies_path()`. `account.json` stores the display email plus the source
  (`legacy` / `file`).
- **One-time legacy import.** On startup, if `legacy_import_done` is false, `DiSApp` calls
  `cookies.import_from_legacy(store)`. It reads `HKCU\Software\MediaHuman\YouTube Downloader\youtubeAuth`
  (`cookies` and optional `userInfo` values) without modifying it, parses the Qt-serialised
  cookie records (`_parse_legacy_cookie_blob`), converts each to a Netscape row
  (`_record_to_netscape`), writes `cookies.txt` and extracts an email for the account card.
  The flag is then set so this never runs again — signing out stays signed out.
- **Netscape import.** `import_cookie_file` validates a user-picked `cookies.txt` (7 tab
  fields per row, keeping `#HttpOnly_` rows), rewrites DiS's copy and marks the source as
  `file`. Non-cookie files are rejected and the existing session is left alone.
- **Sign out.** `sign_out` removes `cookies.txt` and `account.json`; history and settings
  stay.
- **Use.** `_base_opts` passes `cookiefile` to yt-dlp whenever `cookies.txt` exists.
  Without a session, public videos still work.

## Persistence and paths

| Path | Resolved by | Notes |
| --- | --- | --- |
| `%LOCALAPPDATA%\DiS` | `paths.app_data_dir()` | Falls back to `~/.local/share/DiS` when `LOCALAPPDATA` and `XDG_DATA_HOME` are unset (used by tests on other OSes) |
| `settings.json` | `paths.settings_path()` | `output_dir`, `accent` (legacy index), `legacy_import_done`, `theme_mode` (`dark` / `light`) |
| `history.json` | `paths.history_path()` | List of entries; newest first; validated on load |
| `account.json` | `paths.account_path()` | `{email, source}` |
| `cookies.txt` | `paths.cookies_path()` | Optional YouTube session |
| `thumbs\` | `paths.thumbs_dir()` | `<video_id>.jpg` |
| `cache\yt-dlp\` | `paths.cache_dir()` | Passed to yt-dlp as `cachedir` |
| Output folder | `settings.output_dir` → `paths.default_output_dir()` | Default `~/Downloads/DiS` or `~/DiS Downloads` |

`Store` reads each JSON file defensively: missing or corrupt files fall back to defaults
(`theme_mode` defaults to `dark`, unknown settings keys are dropped). Writes go to a temporary
`.tmp` file followed by `os.replace`, so a crash mid-write cannot leave a half-written file.

History entries are created by `DiSApp.add_history(result, option, thumb_path)`: title,
uploader, duration, kind, quality tag, quality detail, file path, size, extension, video id,
web page URL, thumbnail path; `Store.add_history` adds `uid` and `timestamp`, inserts the
entry at the front (newest first) and saves the list. `history.json` is loaded as a list and
entries without a `uid` are ignored.

## UI and theme system

**Design tokens.** `theme.py` encodes shadcn/ui preset `b56mLA` — style `nova`, base
`neutral`, theme `teal`, icons `lucide`, font `Inter`, radius `0.625rem` — as two dictionaries
of hex colours (`DARK`, `LIGHT`) converted from the preset's OKLCH values to sRGB. Helper
functions derive alpha and mixed colours (`rgba`, `alpha`, `mix`, `qcolor`) so every widget
uses the same semantic names (`background`, `foreground`, `card`, `primary`, `muted_fg`,
`border`, `sidebar`, `highlight`, …).

**QSS generation.** `build_qss()` expands a single template with the active palette. It is
applied to the `QApplication` when the theme changes, which restyles every widget at once.
`QWidget#plain` and `QFrame#plain` are transparent helpers used inside cards; avoiding
per-container `background: transparent` stylesheets prevents Qt cascades from blanking button
backgrounds.

**Fonts and icons.** Inter (Regular, Medium, SemiBold, Bold) is registered from
`dis_app/assets/fonts` at startup and set as the application font. `icons.py` renders Lucide
SVG bodies from `lucide_data.py` through `QSvgRenderer` into tinted pixmaps and `QIcon`s at
2× resolution; `refresh_button_icons()` / per-widget theme hooks re-render icons when colours
change. `assets/logo.svg` is rendered for the window icon and in-app branding.

**Theme switching.** `DiSApp.apply_theme(mode, save=True)` calls `theme.set_mode`, re-applies
the QSS, updates the custom title bar, nav rail and toast, and calls `on_theme_changed()` on
the pages. `HomePage`/`VideoDetail` update their icons and dynamic labels; `SettingsPage`
rebuilds its tab contents because its cards embed many inline-coloured elements. The
preference is written to `settings.json` via `Store.set_theme_mode`.

**Window shell.** `DiSApp` is frameless with `WA_TranslucentBackground`; `paintEvent` draws
the rounded surface and hairline border, and `TitleBar` implements drag, minimise, maximise
and close. A `NavRail` on the left switches between Home, Library, Settings and About and
shows the account card. `Toast` renders transient notifications.

**Home.** `HomePage` stacks an idle view (link box, hint, quick-start cards, recent
downloads) and `VideoDetail`. While a video is open, a floating `DownloadBar` is positioned
over the bottom of the page (`place_footer`) showing the selected option and the Download
button; it is hidden on the idle view.

**Library and Settings.** `LibraryPage` renders `HistoryCard` rows grouped by day with
search, per-item open/open-folder/remove actions and a clear-all confirmation. `SettingsPage`
uses a `Segmented` tab switcher for General, Appearance, Account and About. Confirmation
dialogs go through `DiSApp.confirm`, a modal `QMessageBox` styled with the active sheet.

## Packaging and bundled runtime

- `DiS.spec` builds a windowed **onedir** bundle: `dist/DiS/DiS.exe` plus
  `dist/DiS/_internal/`. It collects yt-dlp and yt-dlp-ejs data files and all `yt_dlp`
  extractors as hidden imports, certifi's CA bundle, every file under `dis_app/assets`, and
  `runtime/node.exe` + `runtime/ffmpeg/*.exe` when present. `build/DiS.ico` and
  `build/version_info.txt` (generated by `tools/make_assets.py`) brand the executable.
- At runtime `paths.asset_path` resolves bundled assets under `sys._MEIPASS/dis_app/assets`.
  `engine.find_node()` and `engine.find_ffmpeg_dir()` prefer executables next to the frozen
  executable / `_MEIPASS` (`runtime/`, `runtime/ffmpeg`), then `PATH`, then the
  `FFMPEG_DIR` / `FFMPEG_PATH` environment variables for FFmpeg.
- The packaged folder is self-contained for downloads; the only external requirement is
  Windows 10/11 x64 and a working connection to YouTube.
- Build outputs (`build/`, `dist/`, `runtime/`) are git-ignored and are rebuilt locally with
  `tools/make_runtime.py`, `tools/make_assets.py` and PyInstaller.

## Build tooling

| Script | What it does |
| --- | --- |
| `tools/make_runtime.py` | Locates local `node.exe` and `ffmpeg.exe`/`ffprobe.exe` (PATH, standard install folders, `FFMPEG_DIR`/`FFMPEG_PATH`) and copies them into `runtime/`. Uses no network. |
| `tools/make_assets.py` | Renders `dis_app/assets/logo.svg` with Qt into a multi-size `build/DiS.ico` and writes `build/version_info.txt`. Needs PySide6. |
| `tools/make_icons.py` | Extracts the inner SVG bodies for `ICON_NAMES` from a local `lucide-static` icons folder (`argv[1]`, `LUCIDE_STATIC`, or `vendor/lucide-static/icons`) and rewrites `dis_app/lucide_data.py`. |

## Testing and verification

### Offline test suite

`pytest` (with `QT_QPA_PLATFORM=offscreen`) runs entirely offline with `tmp_path` and the
`isolated_appdata` fixture, which redirects `LOCALAPPDATA`/`XDG_DATA_HOME` so tests never
touch the real profile.

| File | Focus |
| --- | --- |
| `tests/test_engine_helpers.py` | Formatting helpers, `friendly_error`, `normalize_url`, `_build_options` against `tests/fixtures/info_4k.json`, merged extensions |
| `tests/test_partial_cleanup.py` | Temp-name stripping, partial-file detection and removal, cleanup via seen files |
| `tests/test_store.py` | Defaults, corrupt JSON recovery, theme persistence, output folder, history, account/session flags |
| `tests/test_cookies.py` | Netscape conversion, email extraction, `cookies.txt` import validation, sign-out (synthetic cookies only) |
| `tests/test_theme_icons.py` | Preset metadata, Dark/Light token sets, QSS generation without unresolved placeholders, Lucide rendering, Inter registration |
| `tests/test_ui_smoke.py` | Offscreen `DiSApp` startup, navigation, live theme toggle persisted to the store, Settings appearance cards, invalid-link error card |

`tests/fixtures/info_4k.json` is a sanitised metadata snapshot of a 4K 60 fps YouTube video
(42 formats: progressive, video-only, audio-only and storyboards). Every `url` is replaced
with `https://example.invalid/<format_id>`; no real media URLs or signed parameters are
committed.

GitHub Actions (`.github/workflows/ci.yml`) runs on `ubuntu-latest` with Python 3.12: it
installs the pinned requirements plus a few Qt runtime libraries, runs `compileall`, runs the
test suite offscreen, and checks that bundled assets are present and the QSS builds.

### Manual verification on Windows

The Windows-specific parts cannot be exercised on the Linux CI runner and were verified
manually on Windows 11 x64 (Python 3.12.10, local proxy to YouTube):

- Live fetch and download of *Me at the zoo* in both the development run and the frozen
  `DiS.exe`: 2 video options + 5 audio options; 144p MP4 and MP3 320 kbps saved.
- Offline end-to-end downloads of MP4, MP3 192 kbps, M4A and WAV through the real engine
  against a local HLS fixture, and cancellation cleanup with no leftover files.
- Frozen self-checks: bundled Node.js/FFmpeg/FFprobe found, 1,748 extractors loaded, window
  opens at 1280×820, clean exit without `error.log`.
- Screenshots of Home, Library and Settings in Dark and Light themes from the final build.

**Not verified live:** downloading a 4K/8K video from YouTube (the 4K option list is verified
from the saved fixture and the offline end-to-end tests), metered/slow network behaviour,
and anything on macOS or Linux desktops.

## Extension points and known limitations

- **Adding an icon:** append the Lucide name to `ICON_NAMES` in `tools/make_icons.py`, run it
  against a local `lucide-static` package, and use `icons.icon(name, colour, size)`.
- **Adding a theme token:** add the key to both `DARK` and `LIGHT` in `theme.py`; the template
  and tests will fail if one palette is missing a key.
- **Adding a format:** extend `_build_options` and the tests around `QualityOption`; the
  download worker consumes `selector`, `video_id`, `audio_id`, `ext`, `merge_format`,
  `postprocessors` and `tag` generically.
- **Single video per run.** No queue, playlists or concurrent downloads; one download runs at
  a time and the UI reflects that.
- **Windows-first packaging.** The code avoids Windows-only imports at module import time
  (for example `winreg` is imported lazily), so the offscreen test suite runs on Linux, but
  only Windows is packaged and supported.
- **yt-dlp drift.** YouTube changes regularly; updating `yt-dlp`, `yt-dlp-ejs` and FFmpeg is
  the intended maintenance path when extraction breaks.
- **`DIS_SCRIPT` hook.** `main.py` checks the `DIS_SCRIPT` environment variable and, if set,
  executes that Python file inside the process before creating the window. It exists so QA
  scripts can drive the real engine or UI in the frozen build; normal launches never set it.
