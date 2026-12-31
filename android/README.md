# DiS for Android

**Free, local YouTube downloader for Android 10 and newer** — the same local-only design as the Windows app, rebuilt natively in Kotlin.

- **Min SDK 29 (Android 10)**, target SDK 35, package `com.tahakelley.dis`, version 1.0.0.
- **Fully on-device engine** — [youtubedl-android](https://github.com/yausername/youtubedl-android) 0.18.1 ships Python 3.12, FFmpeg and a JS runtime (QuickJS); the vendored `yt-dlp` **2026.12.12** zipapp in `vendor/yt-dlp/yt-dlp` is packaged into the APK and copied into private storage on first launch. The library's bundled yt-dlp (2025.11.12) is kept only as a fallback.
- **No servers, accounts, ads or telemetry.** The app only talks to YouTube when you fetch or download, and to GitHub when you tap *Check for engine update*.

## Features

| Area | What you get |
| --- | --- |
| Video | Every height/fps YouTube offers (up to 4K/8K); video-only streams are paired with the best matching audio and merged to MP4/WebM/MKV with FFmpeg |
| Audio | MP3 · 320 / 192 / 128 kbps with cover art, original M4A (AAC, no re-encode), lossless WAV |
| Home | Paste a link, clipboard button, Fetch, quality picker, selected-format card, progress with speed/ETA, cancel, success card with Open/Share |
| Library | Local history with size, format, date, open/share/remove, configurable save folder |
| Settings | System/Light/Dark theme, save folder, engine versions and optional yt-dlp update check, **YouTube session** (`cookies.txt` import/remove), history and cache management, licenses |
| Integration | Share a YouTube link from any app to open DiS and fetch it; download progress and completion notifications |
| Storage | Files are published to `Movies/<folder>` (default `Movies/DiS`) through MediaStore so they appear in Gallery and file managers |

### YouTube session (cookies.txt)

YouTube often answers anonymous requests with *Sign in to confirm you're not a bot*. When that happens, open **Settings → YouTube session → Import cookies.txt** and pick a Netscape-format `cookies.txt` exported from a browser where you are signed in to YouTube. The file is copied into the app's private storage and passed to yt-dlp as `--cookies`; **Remove cookies** deletes it. The Windows app's `%LOCALAPPDATA%\DiS\cookies.txt` works as-is.

## Project layout

```text
android/
├─ app/
│  ├─ build.gradle.kts        Compile/target SDK, ABIs, signing, yt-dlp asset task, dependencies
│  └─ src/main/
│     ├─ AndroidManifest.xml  Permissions, launcher + share intent, FileProvider
│     ├─ java/com/tahakelley/dis/
│     │  ├─ MainActivity.kt   Bottom navigation, share-intent handling, insets, permissions
│     │  ├─ DisApp.kt         Application, theme manager, notification channel
│     │  ├─ data/             Models, FormatMatcher, Storage (MediaStore), HistoryStore, AppPrefs
│     │  ├─ engine/           LibEngine (yt-dlp calls), EnginePaths, EngineUpdater, ProgressParser
│     │  ├─ ui/               Home / Library / Settings fragments, MainViewModel, adapters, notifier
│     │  └─ util/             ErrorMapper, Formatters, UrlNormalizer
│     └─ res/                 Layouts, strings, themes, icons, Inter fonts, licenses
├─ gradle/wrapper/            Gradle 8.11.1 wrapper (gradlew / gradlew.bat)
├─ vendor/yt-dlp/yt-dlp       Vendored yt-dlp zipapp (2026.12.12)
└─ tools/make_android_icons.py
```

## Building

Requirements: **JDK 17**, **Android SDK platform 35** and **build-tools 35.0.0**. Point Gradle at the SDK with `ANDROID_HOME` or a local `local.properties` file (`sdk.dir=...`, not committed).

```powershell
cd android

# Debug APK (applicationId com.tahakelley.dis.debug)
.\gradlew.bat :app:assembleDebug

# Release APK — arm64-v8a only (about 73 MB)
.\gradlew.bat :app:assembleRelease -Pdis.abis=arm64-v8a

# Universal release APK — arm64-v8a + armeabi-v7a + x86_64 (about 170 MB)
.\gradlew.bat :app:assembleRelease -Pdis.abis=arm64-v8a,armeabi-v7a,x86_64
```

Outputs land in `app/build/outputs/apk/debug/` and `app/build/outputs/apk/release/`.

### Signing a release build

Create `android/keystore.properties` (ignored by git) and keep the keystore outside version control:

```properties
storeFile=keystore/dis-release.jks
storePassword=...
keyAlias=dis
keyPassword=...
```

Without that file the release build is produced unsigned.

### Engine assets

The `bundleYtDlp` Gradle task builds `app/build/generated/ytdlpAssets/yt-dlp/` at build time and registers it as a generated asset directory for every variant:

- `yt-dlp` — the vendored zipapp from `vendor/yt-dlp/yt-dlp` (preferred by `EnginePaths.bundledAssetPath`);
- `library-ytdlp` + `engine-library.version.txt` — the copy extracted from youtubedl-android's `res/raw/ytdlp` as a fallback.

`-Pdis.ytdlp.bundled=false` skips the library copy for smaller experimental builds.

## Verified

Tested on a Samsung Galaxy A36 (SM-A366B, Android 17, arm64-v8a) with a VPN active:

- share a YouTube link into DiS → metadata fetch → quality list (video + audio options);
- 240p MP4 download (744,412 bytes) published to `Movies/DiS`, listed in Library, record path matches the MediaStore-renamed file;
- `cookies.txt` import through the system file picker (42 cookies) and fetch/download with the imported session;
- APK signature verified with `apksigner` (v2 scheme); `minSdkVersion 29`, `targetSdkVersion 35`.

## Licenses

The app source is covered by the repository's [Apache License 2.0](../LICENSE). Bundled components keep their own licenses: yt-dlp (Unlicense), youtubedl-android and FFmpeg (GPL-3.0), Python 3.12 (PSF), Inter (SIL OFL 1.1), Lucide icons (ISC), AndroidX and Material Components (Apache-2.0). In-app license texts are under **Settings → About → Open-source licenses**.
