# DiS user guide

This guide walks through every screen of DiS, where files are stored and what to do when
something goes wrong. For how the code is put together, see [ARCHITECTURE.md](ARCHITECTURE.md).

## Contents

- [Install and launch](#install-and-launch)
- [First run and your YouTube session](#first-run-and-your-youtube-session)
- [Home: fetch and download](#home-fetch-and-download)
- [Library](#library)
- [Settings](#settings)
- [Where files are stored](#where-files-are-stored)
- [Window and keyboard behaviour](#window-and-keyboard-behaviour)
- [Troubleshooting](#troubleshooting)
- [Uninstalling and removing data](#uninstalling-and-removing-data)

## Install and launch

### Packaged Windows build

The portable build is a folder: `DiS.exe` next to an `_internal` folder. Node.js, FFmpeg and
FFprobe are bundled inside `_internal\runtime`, so nothing else has to be installed.

```text
dist\DiS\
├─ DiS.exe
└─ _internal\        (Python runtime, Qt, yt-dlp, Node.js, FFmpeg, fonts, icons)
```

- Double-click `DiS.exe` to start DiS.
- Keep the whole folder together; moving `DiS.exe` alone will not work.
- You can copy the folder anywhere (another disk or PC) — settings live in your user profile,
  not in the program folder.
- Build the folder yourself with the steps in the main [README](../README.md#building-the-portable-build).

### From source

Requires Python 3.12+ on Windows 10/11 x64:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

Real downloads from source need Node.js 24+ and FFmpeg/FFprobe on `PATH` (or staged into
`runtime\` with `tools\make_runtime.py`). Without them the window opens, but fetching or
downloading reports the missing tool.

## First run and your YouTube session

DiS works with or without a signed-in session. Public videos download fine while signed out;
a session helps with age-restricted, private-to-you or "confirm you're not a bot" checks.

On the very first launch, if MediaHuman YouTube Downloader has a saved YouTube session in the
Windows registry on this PC, DiS copies it **once** into its own private folder
(`%LOCALAPPDATA%\DiS\cookies.txt`). The registry entry is only read, never modified. This
automatic import never runs again, so signing out in DiS really stays signed out.

You can also manage the session yourself in **Settings → Account**:

| Action | What it does |
| --- | --- |
| **Import cookies.txt** | Loads a Netscape-format `cookies.txt` exported from a browser for `youtube.com` and stores it as `%LOCALAPPDATA%\DiS\cookies.txt`. The file replaces any previous session. |
| **Replace cookies.txt** | Same as import, shown when a session already exists. |
| **Import from MediaHuman** / **Re-import from MediaHuman** | Reads MediaHuman's saved registry cookies again and writes them to DiS's `cookies.txt`. |
| **Sign out** | Deletes `cookies.txt` and clears the account card. Downloaded files and history are not touched. |

The Account tab also explains how a session is used and how to export cookies with a browser
extension. Cookies are only ever sent to YouTube when you fetch or download.

## Home: fetch and download

Home has three states: the link box, a loading view while metadata is fetched, and the video
detail view with the quality picker. A floating bar at the bottom of the page holds the
**Download** button.

### 1. Paste a link

Accepted inputs:

- `https://www.youtube.com/watch?v=VIDEO_ID` (also `m.`, `music.`, `youtu.be/…`,
  `youtube.com/shorts/…`)
- A bare 11-character video ID
- Any text containing a YouTube link (for example a shared message) — the first URL is used
- Single videos only: a watch link that also contains a playlist parameter downloads just that
  video (`noplaylist`); pure playlist/channel links are rejected with a friendly message, and
  live streams are not supported

Use the clipboard button inside the box to paste from the clipboard, or type/paste directly.
Press **Enter** or click **Fetch**.

If the text does not look like a link, the box flashes and an inline error card appears; fix
the link and press **Try again** (or dismiss it with the small ×).

### 2. Fetching

DiS asks YouTube for the video's metadata and every format offered to your session (this is
usually a few seconds). The loading view shows a spinner; Fetch is disabled until it finishes.
If YouTube refuses (sign-in wall, private video, network error, …), a friendly error card
explains the cause and the next step.

### 3. Pick a format

The detail view shows the thumbnail, title, channel, duration, views and upload date, followed
by two tabs:

**Video**

- One row per available height, sorted highest first — from 144p up to 4K/8K when YouTube
  offers them, with 60 fps variants when present.
- Each row shows the container, codec (AV1, VP9 or H.264), frame rate and an estimated size.
- The top row carries a `4K` or `2K` badge when it reaches those heights.
- Video-only streams are paired automatically with the best matching audio stream; FFmpeg
  merges them into MP4 by default, or WebM/MKV when the codecs require it.
- When a height only exists as a progressive stream (video + audio together), that stream is
  used as-is.

**Audio**

| Row | Format | Notes |
| --- | --- | --- |
| MP3 · 320 kbps | MP3 | Maximum quality, cover art and tags embedded |
| MP3 · 192 kbps | MP3 | Balanced quality, cover art and tags embedded |
| MP3 · 128 kbps | MP3 | Compact size, cover art and tags embedded |
| M4A · AAC | M4A | Original AAC stream, no re-encode |
| WAV · Lossless | WAV | Uncompressed PCM |

Sizes shown next to each row are estimates from YouTube's bitrate, not guarantees.

### 4. Download

1. Select a row. The floating bar shows the chosen format and estimated size; **Download**
   becomes available.
2. Click **Download**. The progress card appears with a stage label (*Downloading…*,
   *Merging audio and video…*, *Converting audio…*, *Embedding cover art…*, and so on), a
   progress bar with percentage, speed and ETA.
3. When it finishes, the success card shows the saved file name, size and final path, with
   **Open file** and **Show in folder** buttons.

While a download is running you can press **Cancel** on the progress card. DiS stops yt-dlp and
removes every partial file (`.part`, `-FragN`, `.ytdl`, fragment and temp files) created by
that run; already finished files are never touched. Closing the window during a download asks
for confirmation and cancels the download cleanly if you accept.

### 5. After the download

- The file is saved in the output folder shown under the link box. Click **Change** to open
  Settings → General and pick a different folder.
- Finished downloads are added to **Library** and to **Recent downloads** on Home.
- Use **Open on YouTube** in the detail header to open the source video in your browser.
- Use the back arrow next to *Video ready* to return to Home and paste another link.

## Library

Library lists every download recorded on this device, newest first, grouped by day. A summary
line shows the number of entries, how many files still exist on disk and their combined size.

- **Search** filters entries by title, channel or quality as you type.
- **Open file** (play icon) opens the file with its default app if it still exists; if it was
  moved or deleted, a toast says so and the list refreshes.
- **Open folder** (folder icon) opens the containing folder.
- **Remove** (trash icon) removes that entry from history only — the file stays on disk.
- **Clear all** removes the whole history after a confirmation dialog; files are not deleted.

Removing the program or clearing history never deletes the downloaded media files themselves.

## Settings

Settings is split into four tabs: **General**, **Appearance**, **Account** and **About**.

### General

- **Download folder** — edit the path or click **Browse…** to fill it from a folder picker,
  then click **Save**. Saving creates the folder if it does not exist and stores the path. The
  folder icon to the right of **Save** opens the current folder in Explorer. Pick an absolute
  path; relative paths are not supported.
- **Storage** — shows where history and thumbnails live, with **Clear history**, **Clear
  thumbnail cache** and **Open data folder**.
- **Privacy** — a reminder that DiS runs locally and only contacts YouTube when you ask it to.

### Appearance

- Two theme cards, **Dark** and **Light**, each with a miniature preview. Clicking a card (or
  the theme toggle in the title bar) switches the whole app live.
- The choice is stored as `theme_mode` in `settings.json` and restored on the next launch;
  Dark is the default.
- **Live preview** shows primary, secondary, outline, badge and progress controls in the
  active theme.
- **Design preset** lists the shadcn/ui preset tokens: style `nova`, base `neutral`, theme
  `teal`, icons `lucide`, font `Inter`, radius `0.625rem`. **Copy preset code** copies
  `--preset b56mLA` to the clipboard.

### Account

Shows either a signed-in card (email, source of the session, cookie count and last update) or
a signed-out card. Buttons: **Import cookies.txt** / **Replace cookies.txt**, **Import from
MediaHuman** / **Re-import from MediaHuman**, **Sign out** and **Open data folder**. Two help
cards explain how the session is used and how to export a `cookies.txt` from a browser.

### About

- Version badge and feature summary cards.
- **Environment** table: yt-dlp, Node.js, FFmpeg and Python versions with their paths, plus
  whether runtime pieces are bundled.
- **Copy diagnostics** copies a plain-text block (version, yt-dlp, Node.js, FFmpeg, Python) to
  the clipboard for bug reports. Review it before posting.
- Credits for the design preset, yt-dlp, FFmpeg, Node.js, PySide6/Qt and Python.

## Where files are stored

### Application data — `%LOCALAPPDATA%\DiS`

| File / folder | Purpose | Safe to delete? |
| --- | --- | --- |
| `settings.json` | Output folder (`output_dir`), theme (`theme_mode`), one-time import flag (`legacy_import_done`) | Yes, resets to defaults |
| `history.json` | Library entries (title, channel, quality, size, path, thumbnail path, timestamp) | Yes, empties Library |
| `account.json` | Email and source (`legacy` / `file`) shown in the account card | Yes, card becomes blank |
| `cookies.txt` | Your YouTube session — **sensitive** | Yes, signs you out |
| `thumbs\` | Cached thumbnails (JPEG) | Yes, regenerated on next fetch |
| `cache\yt-dlp\` | yt-dlp's own cache | Yes |
| `error.log` | Only written if an unexpected exception occurs | Yes |

### Downloaded files

- Default output folder: `%USERPROFILE%\Downloads\DiS` (or `DiS Downloads` when `Downloads`
  does not exist). You can change it in Settings → General or with **Change** on Home.
- File names follow the pattern `Title [Quality].ext`, for example
  `Me at the zoo [144p].mp4`, `Me at the zoo [MP3 320kbps].mp3`, `Clip [M4A].m4a` or
  `Clip [WAV].wav`. Characters that are invalid on Windows are replaced.
- If a file with the same name already exists, DiS does not overwrite it (`overwrites: False`);
  the existing file stays as it is. Rename or move the old file first to keep both versions.

Application data stays separate from the program folder, so updating or moving the `DiS`
folder keeps your settings, history and session.

## Window and keyboard behaviour

- The window is frameless with a custom title bar: drag the top bar to move, use the
  minimise / maximise / close buttons on the right, or double-click the title bar to
  maximise. The minimum size is 1040 × 700 (default 1280 × 820).
- **Enter** in the link box starts a fetch; the fetch button is disabled while fetching.
- The theme toggle in the title bar switches Dark ↔ Light instantly.
- The sidebar shows Home, Library, Settings and About, plus an account card at the bottom that
  opens Settings → Account.

## Troubleshooting

| What you see | Likely cause | What to do |
| --- | --- | --- |
| *YouTube asked for a signed-in session.* | Cookies expired, or YouTube wants a bot/age check | Settings → Account → **Replace cookies.txt** or **Re-import from MediaHuman**, then retry |
| *Couldn't reach YouTube.* | No connection, VPN/proxy off, DNS blocked | Turn on your connection/VPN (DiS uses the system proxy) and retry |
| *This video is private.* / *This video is for channel members.* | Your account has no access | Use an account that can watch it, or another link |
| *This video is unavailable.* | Removed, region-blocked or otherwise not offered | Check the link in a browser signed in with the same account |
| *No downloadable formats were found.* | YouTube returned no playable streams for this session | Refresh the session in Settings → Account and try again |
| *That doesn't look like a link.* | Text is not a YouTube URL or 11-character ID | Paste a full video URL |
| Fetching works from source but downloads fail | FFmpeg or Node.js missing from `PATH` | Install Node.js 24+ and FFmpeg/FFprobe, or build with `tools\make_runtime.py` |
| A download stops with an error | Network interruption, disk full or YouTube changed something | Check free disk space, retry; if it persists update `yt-dlp` / `yt-dlp-ejs` and rebuild |
| SmartScreen or antivirus warns about `DiS.exe` | The executable is unsigned | Only run builds you made from this source, or allow it manually |
| App closes at launch with an error dialog | Unexpected exception | Read `%LOCALAPPDATA%\DiS\error.log` and attach it to a bug report (redact private data) |

Nothing in the interface phones home. If you are unsure whether a problem is DiS or the
network, open the same link in a browser on the same machine; if the browser also fails, fix
the connection or session first.

## Uninstalling and removing data

DiS has no installer and writes no registry keys of its own. To remove it completely:

1. Delete the `DiS` program folder (`DiS.exe` and `_internal`).
2. Delete `%LOCALAPPDATA%\DiS` to remove settings, history, cached thumbnails and the stored
   session.
3. Delete downloaded media from your output folder if you no longer want them.

Nothing else is left behind. MediaHuman's own registry entry is never modified by DiS.
