# DiS

**Free, local YouTube downloader for Windows — no trial, no watermark, no quality cap.**

DiS fetches every video quality and audio format YouTube offers to your session and saves them straight to your PC. It runs fully on your machine, has no DiS servers or accounts, and only talks to the network when you ask it to fetch or download a video.

Built with **Python · PySide6 (Qt 6) · yt-dlp · Node.js · FFmpeg**, styled with **shadcn/ui preset [`b56mLA`](https://ui.shadcn.com/create?preset=b56mLA)**.
Created by **[Taha Kelley](https://github.com/Taha-Kelley)** together with a custom-built AI agent — see [How DiS was built](#how-dis-was-built).

> **DiS for Android** (Android 10+, Kotlin, fully on-device engine) lives in [`android/`](android/README.md).

[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Qt 6 / PySide6](https://img.shields.io/badge/Qt%206-PySide6%206.12-41CD52?logo=qt&logoColor=white)](https://doc.qt.io/qtforpython-6/)
[![yt-dlp](https://img.shields.io/badge/yt--dlp-2026.12.12-FF0000?logo=youtube&logoColor=white)](https://github.com/yt-dlp/yt-dlp)
[![Platform Windows 10/11](https://img.shields.io/badge/Platform-Windows%2010%2F11-0078D4?logo=windows11&logoColor=white)](#requirements)
[![License Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)

<table>
  <tr>
    <td width="50%"><img src="docs/screenshots/home_dark.png" alt="DiS — video quality picker, dark theme" width="100%"></td>
    <td width="50%"><img src="docs/screenshots/home_light.png" alt="DiS — audio format picker, light theme" width="100%"></td>
  </tr>
  <tr>
    <td align="center"><sub>Home — video qualities · Dark</sub></td>
    <td align="center"><sub>Home — audio formats · Light</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/screenshots/library_dark.png" alt="DiS — Library page" width="100%"></td>
    <td width="50%"><img src="docs/screenshots/settings_appearance_dark.png" alt="DiS — Settings / Appearance" width="100%"></td>
  </tr>
  <tr>
    <td align="center"><sub>Library — local download history</sub></td>
    <td align="center"><sub>Settings → Appearance — theme cards and live preview</sub></td>
  </tr>
</table>

<sub>Screenshots were captured from the app with neutral demo data and no signed-in account.</sub>

## Highlights

- **Every quality YouTube exposes to your session** — 144p up to 4K/8K, 60 fps, HDR and AV1/VP9/H.264. Video-only streams are paired with the best matching audio and merged with FFmpeg into MP4 (WebM/MKV when required).
- **Five audio formats** — MP3 at 320 / 192 / 128 kbps with cover art and metadata, original M4A (AAC, no re-encode) and lossless WAV.
- **Honestly free** — no trial clock, watermark, quota, quality cap, ads, telemetry, license server or update pings.
- **Optional own session** — import the YouTube session already saved by MediaHuman once, or bring a Netscape `cookies.txt`. Nothing is uploaded anywhere.
- **Focused interface** — Home, Library, Settings and About in a frameless rounded window; fully painted **Dark** and **Light** themes switch live and persist between launches.
- **Clean cancellation** — cancelling or a failed download removes every `.part`, fragment and `.ytdl` temp file yt-dlp leaves behind.
- **Portable build** — `DiS.exe` plus a folder; Node.js and FFmpeg/FFprobe are bundled, nothing to install.
- **Local library** — history with thumbnails, search, date grouping, open file / open folder / remove. History never leaves the PC.

## How it works

```text
Paste link ──► normalize_url() ──► yt-dlp extract_info(download=False)
                                        │  (metadata, thumbnail, format list)
                                        ▼
                                _build_options()
                video: best video + best audio ─┐
                audio: MP3 320/192/128, M4A, WAV ┴─► DownloadWorker (QThread)
                                                          │ yt-dlp + FFmpeg + Node.js
                                                          ▼
                          output folder  +  %LOCALAPPDATA%\DiS\history.json + thumbs\
```

- `dis_app/engine.py` is the only module that touches the network. It reads metadata with yt-dlp, turns raw formats into a short list of `QualityOption`s (no storyboards, no duplicate heights), and downloads on a background `QThread`.
- `yt-dlp-ejs` challenge solving runs on a bundled Node.js; merging and audio conversion run on bundled FFmpeg/FFprobe.
- `dis_app/store.py` keeps settings, history and account info in plain JSON under `%LOCALAPPDATA%\DiS`. The UI never blocks on I/O from the network.

## Features at a glance

| Area | What you get |
| --- | --- |
| Video | All available heights/fps up to 8K; AV1, VP9 or H.264 selected by preference; MP4 by default, WebM/MKV when the codecs require it |
| Audio | MP3 · 320 / 192 / 128 kbps (cover art + tags), M4A · AAC (original stream), WAV · Lossless (PCM) |
| Interface | shadcn/ui preset `b56mLA` — style `nova`, base `neutral`, theme `teal`, Lucide icons, Inter font, 0.625 rem radius; Dark & Light themes |
| Pages | Home (fetch, quality picker, progress, success card), Library, Settings → General / Appearance / Account / About |
| Account | Optional MediaHuman session import, `cookies.txt` import, replace, sign out; signed-out downloads work for public videos |
| Errors | Friendly cards for sign-in walls, private/deleted/members-only/region-blocked videos, unsupported links, missing formats and network failures |
| Storage | `settings.json`, `history.json`, `account.json`, `cookies.txt`, `thumbs/`, `cache/yt-dlp/`, optional `error.log` |
| Packaging | PyInstaller onedir build `dist\DiS\DiS.exe` with bundled Node.js and FFmpeg |

## Measured performance

Measured on a Windows 11 x64 PC (Python 3.12.10, PySide6 6.12.1, yt-dlp 2026.12.12), network through a local proxy. Numbers are single runs, not averages.

| Scenario | Result |
| --- | --- |
| Fetch metadata — *Me at the zoo* (`jNQXAC9IVRw`), dev run | 5.24 s → 2 video options (240p, 144p) + 5 audio options |
| Fetch metadata — same video, frozen `DiS.exe` | 5.17 s → 2 video + 5 audio options |
| Live download — 144p MP4 (video+audio merged) | 506,017 bytes saved |
| Live download — MP3 320 kbps | 970,571 bytes saved |
| Offline format fixture — 4K 60 fps source (42 formats) | 8 video options (2160p60 → 144p) + 5 audio options; storyboards filtered out |
| Offline end-to-end downloads (local HLS) | MP4 360p 148,195 B · MP3 192 kbps 122,664 B · M4A 62,498 B · WAV 444,570 B |
| Cancel during download (throttled local HLS) | No leftover files (`[]`), engine settled ≈ 4 s after cancel signal — dev and frozen |
| Idle window | ≈ 160 MB working set |
| Portable build on disk | 295 files, ≈ 417 MB (includes Node.js 24.13.1 and FFmpeg 9.0.1) |
| yt-dlp extractor registry in frozen build | 1,755 extractors registered (1,748 loaded) |
| Offline test suite | 97 tests passed in 11.84 s |

Not measured: 4K/8K download speed and merge time on real videos (the 4K option list comes from a saved metadata fixture; the live tests used a small 19-second video), behaviour on metered/slow connections, and anything outside Windows.

## Requirements

| | Requirement |
| --- | --- |
| OS | Windows 10 or 11 (x64). The UI is PySide6, but only Windows is tested and packaged. |
| Packaged build | Nothing else — Node.js 24 and FFmpeg/FFprobe (gyan.dev essentials) are bundled inside `dist\DiS\_internal\runtime\`. |
| From source | Python 3.12+, `pip install -r requirements.txt`. Node.js and FFmpeg/FFprobe must be on `PATH` (or in `runtime\`) for real downloads. |
| Network | Needed only for fetching metadata, thumbnails and downloads. A working connection/VPN/proxy to YouTube is required; DiS uses the system proxy. |
| Disk | ≈ 420 MB for the portable build; downloaded media as needed. |

## Installation

Prebuilt executables are not attached to this repository yet. Build the portable folder from source:

```powershell
git clone https://github.com/Taha-Kelley/DiS-.git
cd DiS-
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-dev.txt
```

### Run from source

```powershell
.\.venv\Scripts\python.exe main.py
```

FFmpeg and Node.js must be installed on the machine for real downloads when running from source. `tools\make_runtime.py` can stage them into `runtime\` first (see [Building the portable build](#building-the-portable-build)).

### Building the portable build

```powershell
# 1. Copy Node.js + FFmpeg/FFprobe from this PC into runtime\ (no downloads)
.\.venv\Scripts\python.exe tools\make_runtime.py

# 2. Generate build\DiS.ico and build\version_info.txt from the logo
.\.venv\Scripts\python.exe tools\make_assets.py

# 3. Package the app
.\.venv\Scripts\pyinstaller.exe --noconfirm DiS.spec
```

The result is the portable folder `dist\DiS\` — run `dist\DiS\DiS.exe`. Copy the whole folder to move it; `PyInstaller` prints a harmless hook warning for `urllib3.contrib.emscripten` and may return exit code 1 even when it reports `Build complete!`.

## Running

- **Packaged:** double-click `dist\DiS\DiS.exe`.
- **From source:** `.\.venv\Scripts\python.exe main.py`.
- There are no command-line flags. `DIS_SCRIPT` is a developer/QA hook for running a local script inside the frozen process (see [Architecture](docs/ARCHITECTURE.md)).

### First run

1. If MediaHuman YouTube Downloader has a saved session on this PC, DiS imports it **once** into `%LOCALAPPDATA%\DiS\cookies.txt` (read-only for MediaHuman's registry key). Without MediaHuman, DiS starts signed out and can still download public videos.
2. Paste a YouTube link into the Home box and press **Enter** or **Fetch**.
3. Choose **Video** or **Audio**, pick a row and press **Download** in the floating bar. When it finishes, use **Open file** or **Show in folder**.

## Using the app

| Page / tab | What you can do |
| --- | --- |
| **Home** | Paste a link (the clipboard button fills it), **Fetch**, switch **Video** / **Audio**, pick a quality, **Download**, **Cancel** while running, **Open file** / **Show in folder** after completion, **Open on YouTube**. Recent downloads appear under *How it works* when there is history. **Change** opens the download-folder setting. |
| **Library** | Search history, see summary counts and size, open file / open folder / remove per item (trash icon), **Clear all**. Grouped by Today / date. |
| **Settings → General** | Output folder field with **Browse…**, **Save** and open-folder button; storage summary; **Clear history**, **Clear thumbnail cache**, **Open data folder**. |
| **Settings → Appearance** | **Dark** and **Light** theme cards with a live preview and palette swatches; preset summary and **Copy preset code** (`--preset b56mLA`). |
| **Settings → Account** | Signed-in card (email, source, cookie count, update time) or signed-out card; **Import cookies.txt** / **Replace cookies.txt**, **Import from MediaHuman** / **Re-import from MediaHuman**, **Sign out**, **Open data folder**. |
| **Settings → About** | Version, feature cards, environment diagnostics (yt-dlp, Node.js, FFmpeg, Python, bundled badges), **Copy diagnostics**, **Copy preset code**, credits. |
| **Sidebar account card** | Shows the signed-in email or *Not signed in*; opens Settings → Account. |

The full walkthrough lives in [docs/USER_GUIDE.md](docs/USER_GUIDE.md).

## Configuration and data layout

```text
%LOCALAPPDATA%\DiS\
├─ settings.json      output_dir, theme_mode ("dark" / "light"), legacy_import_done, accent (legacy)
├─ history.json       local download history — safe to delete; "Clear history" does this for you
├─ account.json       email + source ("legacy" / "file") shown in the account card
├─ cookies.txt        optional YouTube session — sensitive; "Sign out" or delete it to remove
├─ thumbs\            cached video thumbnails (JPEG)
├─ cache\yt-dlp\      yt-dlp cache
└─ error.log          written only when an unexpected exception occurs
```

- The default output folder is `%USERPROFILE%\Downloads\DiS` (or `DiS Downloads` if `Downloads` does not exist); change it in Settings → General (the **Change** link on Home opens that tab).
- File names follow yt-dlp's Windows-safe template: `Title [Quality].ext` (for example `Me at the zoo [144p].mp4`, `Me at the zoo [MP3 320kbps].mp3`).
- Deleting `settings.json`, `history.json` or `thumbs\` is always safe. Deleting `cookies.txt` signs you out.

Application data is separate from the program folder; moving `dist\DiS` keeps your settings.

## DiS for Android

The Android app lives in [`android/`](android/README.md) — a native Kotlin app for **Android 10 and newer** (`minSdk 29`, `targetSdk 35`) with the same local-only design:

- **On-device engine** — `youtubedl-android` 0.18.1 provides Python 3.12, FFmpeg and a JS runtime; the vendored `yt-dlp` 2026.12.12 zipapp is copied into private storage on first launch (the library's bundled copy stays as a fallback).
- **Same options** — every video height/fps YouTube offers (merged to MP4/WebM/MKV), plus MP3 320/192/128 kbps, original M4A and lossless WAV.
- **Library and share target** — history stays on the phone; sharing a YouTube link from any app opens DiS and fetches it immediately.
- **Optional YouTube session** — Settings → *YouTube session* imports a Netscape `cookies.txt` when YouTube asks anonymous requests to prove they are human; nothing is uploaded anywhere.
- **Saves to `Movies/DiS`** through MediaStore (folder name configurable in Settings) and posts download notifications.

Build with JDK 17 and Android SDK platform 35:

```powershell
cd android
.\gradlew.bat :app:assembleDebug      # debug APK (com.tahakelley.dis.debug)
.\gradlew.bat :app:assembleRelease    # signed release, needs keystore.properties
.\gradlew.bat :app:assembleRelease -Pdis.abis=arm64-v8a   # smaller, single-ABI APK
```

See [`android/README.md`](android/README.md) for signing setup, ABI selection and the engine asset pipeline.

## Privacy and ethics

- **No DiS servers.** There are no accounts, analytics, ads, crash uploads, update checks or license validation anywhere in the code.
- **Network use is explicit.** Connections happen only after you press Fetch or Download: yt-dlp talks to YouTube and its thumbnail CDN (`i.ytimg.com`), and loads the page assets/API endpoints needed to extract and download media. Nothing else is contacted.
- **Your session stays local.** `cookies.txt` lives in `%LOCALAPPDATA%\DiS` and is sent only to YouTube. The MediaHuman import reads that app's registry value without modifying it.
- **Download responsibly.** Download only content you own or are allowed to save, and respect YouTube's Terms of Service and local copyright law. DiS is not affiliated with YouTube, Google or MediaHuman.

## Testing and quality

```powershell
$env:QT_QPA_PLATFORM = "offscreen"
.\.venv\Scripts\python.exe -m pytest -q
```

Observed on Windows 11, Python 3.12.10: **97 passed in 11.84 s**.

| Test file | Covers |
| --- | --- |
| `tests/test_engine_helpers.py` | `human_size`, `human_duration`, `format_views`, `format_date`, `friendly_error` mapping, `normalize_url`, `_build_options` on the sanitised 4K fixture (8 video + 5 audio options, storyboard/URL filtering, progressive fallback, merged extensions) |
| `tests/test_partial_cleanup.py` | Temp-name normalisation, detection and deletion of `.part`, `-FragN`, `.ytdl`, bare fragment files; finished files and unrelated files survive |
| `tests/test_store.py` | First-run defaults, corrupt JSON recovery, theme persistence, output folder, history add/remove/clear, account/session flags |
| `tests/test_cookies.py` | Synthetic cookie conversion, email extraction, Netscape import validation, sign-out — no real credentials |
| `tests/test_theme_icons.py` | Preset metadata, Dark/Light token sets, QSS generation (no unresolved placeholders), Lucide data and rendering, Inter registration |
| `tests/test_ui_smoke.py` | Offscreen `DiSApp`: starts on Home in Dark, navigation, live theme toggle persisted to store, Settings appearance cards, invalid-link error card |

**Not covered by the offline suite:** live YouTube requests, real cookies, the frozen build, and FFmpeg/Node.js downloads (these were verified manually — see [Measured performance](#measured-performance) and [CHANGELOG.md](CHANGELOG.md)). GitHub Actions runs the same suite on Ubuntu with Qt's offscreen platform on every push and pull request.

## Project structure

```text
.
├─ main.py                  Entry point: QApplication, fonts, error dialog/log, DIS_SCRIPT hook
├─ DiS.spec                 PyInstaller spec (onedir, windowed, icon, version info)
├─ requirements.txt         Runtime dependencies (pinned)
├─ requirements-dev.txt     pytest + PyInstaller
├─ dis_app/
│  ├─ app.py                Frameless main window, theme switching, navigation, history helpers
│  ├─ home.py               Home page, fetch thread, quality rows, progress/success cards, footer bar
│  ├─ pages.py              Library page, Settings (General/Appearance/Account/About)
│  ├─ widgets.py            Title bar, nav rail, segmented control, switch, spinner, toast, shadow bar
│  ├─ theme.py              shadcn preset b56mLA tokens (Dark/Light), Inter fonts, QSS generator
│  ├─ icons.py              Lucide SVG icons rendered with QSvgRenderer
│  ├─ lucide_data.py        Generated Lucide icon bodies (lucide-static 1.96.0)
│  ├─ engine.py             yt-dlp metadata fetch, option builder, DownloadWorker, error mapping
│  ├─ cookies.py            MediaHuman registry import, Netscape cookies.txt import, sign-out
│  ├─ store.py              JSON store for settings, history and account
│  ├─ paths.py              Local data paths and asset resolution (dev + frozen)
│  └─ assets/               logo.svg, Inter fonts, license texts
├─ tools/
│  ├─ make_assets.py        Logo → build/DiS.ico + version_info.txt
│  ├─ make_icons.py         Regenerates lucide_data.py from lucide-static
│  └─ make_runtime.py       Stages local node.exe + ffmpeg/ffprobe into runtime/
├─ tests/                   Offline pytest suite + sanitised metadata fixture
├─ docs/                    User guide, architecture, screenshots
├─ android/                 DiS for Android — Kotlin app, Gradle build, vendored yt-dlp
└─ .github/                 CI workflow, issue forms, PR template, Dependabot
```

## Documentation

- [User guide](docs/USER_GUIDE.md) — every page, account handling, storage and troubleshooting
- [Architecture](docs/ARCHITECTURE.md) — modules, data flow, threading, packaging and testing
- [Changelog](CHANGELOG.md) — what is in 1.0.0 and what was verified
- [Contributing](CONTRIBUTING.md) — setup, tests, build, review rules
- [Security policy](SECURITY.md) — private vulnerability reporting
- [Notice](NOTICE) — project origin and third-party components
- [License](LICENSE) — Apache License 2.0

## Troubleshooting

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| *YouTube asked for a signed-in session.* | Expired cookies, age/bot check | Settings → Account → **Replace cookies.txt** or **Re-import from MediaHuman**, then retry |
| *Couldn't reach YouTube.* | No connection, VPN/proxy off, DNS blocked | Turn on your VPN/proxy (DiS uses the system proxy) and retry |
| *This video is private.* / *This video is for channel members.* | The signed-in account has no access | Sign in with an account that can watch the video, or choose another link |
| *No downloadable formats were found.* | YouTube returned no playable streams | Refresh the session in Settings → Account and retry |
| *That doesn't look like a link.* | Text is not a URL or 11-character video id | Paste a full `https://www.youtube.com/watch?v=…`, `youtu.be/…` or `youtube.com/shorts/…` link |
| Fetch works from source but downloads fail | FFmpeg or Node.js missing on `PATH` | Install FFmpeg and Node.js 24+, or run `tools\make_runtime.py` and rebuild |
| App closes at launch with an error dialog | Unexpected exception | Read `%LOCALAPPDATA%\DiS\error.log` and include it in a bug report (redact private data) |
| Antivirus/SmartScreen warns about `DiS.exe` | Unsigned PyInstaller executable | Verify you built it from this source tree or allow it manually |

## How DiS was built

DiS was built by **Taha Kelley** working with a **custom-built AI coding agent**. The agent drafted the architecture, the Python/PySide6 code and the redesigned user interface from scratch. Taha directed the project and did the hands-on work that turned it into a finished, trustworthy app: bug fixing, testing (including live YouTube downloads, cancellation and the frozen Windows build), code corrections and review, UX decisions and release packaging.

The project is open source so that the design, code and tests can be inspected, reused and improved by anyone.

## Roadmap and limitations

- Windows 10/11 (x64) and Android 10+ are built from this repository; the Android app is tested on Android 17 (arm64-v8a).
- One download runs at a time; a playlist link downloads the single video it points to (`noplaylist`).
- The 4K/8K option list is verified from saved metadata and offline end-to-end tests, not from a live 4K download.
- Live YouTube extraction depends on yt-dlp; keeping `yt-dlp`, `yt-dlp-ejs` and FFmpeg current is the best fix when YouTube changes.

## License and credits

Released under the [Apache License 2.0](LICENSE). Third-party components and their licenses are listed in [NOTICE](NOTICE):

- [yt-dlp](https://github.com/yt-dlp/yt-dlp) (Unlicense) and [yt-dlp-ejs](https://github.com/yt-dlp/yt-dlp-ejs) (Unlicense / MIT / ISC)
- [PySide6 / Qt 6](https://doc.qt.io/qtforpython-6/) (LGPL-3.0 / GPL-2.0 / GPL-3.0)
- [Node.js](https://nodejs.org/) (MIT) and [FFmpeg](https://ffmpeg.org/) (gyan.dev essentials build)
- [Inter](https://rsms.me/inter/) (SIL OFL 1.1) and [Lucide](https://lucide.dev/) (ISC)
- [shadcn/ui](https://ui.shadcn.com/) preset `b56mLA` — token values and design language only; no shadcn/ui code is shipped

DiS is an independent project and is not affiliated with, endorsed by, or connected to YouTube, Google, or MediaHuman.
