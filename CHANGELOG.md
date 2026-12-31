# Changelog

All notable changes to DiS are documented in this file. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- **DiS for Android** (`android/`) — native Kotlin app for Android 10+ (`minSdk 29`, `targetSdk 35`) with a fully on-device engine (Python 3.12 + FFmpeg via youtubedl-android 0.18.1, vendored yt-dlp 2026.12.12):
  - video quality picker (up to 4K/8K, merged with FFmpeg), MP3 320/192/128 kbps, original M4A and lossless WAV;
  - Home / Library / Settings with System, Light and Dark themes;
  - share-to-DiS intent for YouTube links, download notifications, MediaStore publishing to `Movies/DiS`;
  - Settings → *YouTube session* with `cookies.txt` import/remove for YouTube's bot check;
  - Gradle wrapper, signed release build, arm64-v8a and universal APKs.

## [1.0.0] — 2026-12-29

First public release.

### Added

- **Home** — paste a YouTube link, fetch it and pick from every available video quality
  (up to 4K/8K, 60 fps, AV1/VP9/H.264) or audio format: MP3 320/192/128 kbps with cover art,
  original M4A (AAC) and lossless WAV.
- **yt-dlp engine** with bundled Node.js + FFmpeg/FFprobe; no system installation required in
  the packaged Windows build. Streams are merged to MP4 (or WebM/MKV when needed).
- **Optional YouTube session** — imported automatically once from an existing MediaHuman
  install on the PC, or via *Settings → Account → Import cookies.txt*; stored only in
  `%LOCALAPPDATA%\DiS\cookies.txt`. Signing out deletes it.
- **Library** — local download history with thumbnails, search, grouping by date and
  open-file / open-folder / remove actions. History never leaves the machine.
- **Settings** — download folder picker, cache/history management, Account and About tabs with
  environment diagnostics and one-click copy.
- **New interface** built from scratch on shadcn/ui preset `b56mLA` (style nova, base neutral,
  theme teal, Lucide icons, Inter typeface, 0.625 rem radius) with fully painted **Dark** and
  **Light** themes that switch live and persist in `settings.json`.
- **Download progress card** with stage labels, speed, ETA and byte counters; cancellation
  removes every partial, fragment and temp file left by yt-dlp.
- **Friendly error cards** for sign-in walls, private/deleted/members-only/region-blocked
  videos and network problems, with contextual hints.
- **Tests and CI** — offline pytest suite (engine helpers, format selection, cancellation
  clean-up, store, cookies, theme tokens, offscreen UI smoke tests) and a GitHub Actions
  workflow.
- Apache-2.0 license, documentation (`docs/USER_GUIDE.md`, `docs/ARCHITECTURE.md`) and
  third-party notices.

### Verified

- Live YouTube fetch and downloads of *Me at the zoo* (`jNQXAC9IVRw`) in the development and
  frozen builds: 2 video + 5 audio options; MP4 144p and MP3 320 kbps downloaded successfully.
- Offline end-to-end download of MP4, MP3 192, M4A and WAV through the real engine, plus
  cancellation cleanup (`leftover_files: []`).
- Frozen build self-checks: bundled Node.js/FFmpeg, 1,755 yt-dlp extractors, window launch,
  clean exit without `error.log`.

[1.0.0]: https://github.com/Taha-Kelley/DiS-/releases/tag/v1.0.0
