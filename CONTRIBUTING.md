# Contributing to DiS

Thanks for taking the time to improve DiS. Contributions of every size are welcome: bug reports,
translations, UI polish, tests, documentation and code.

## Ground rules

- **Fully local.** DiS must never add telemetry, ads, accounts, license checks or calls to
  servers other than YouTube (and the CDN endpoints needed to download a video or thumbnail).
- **Small and readable.** Prefer the standard library and the existing helpers in `dis_app/`
  over new dependencies. Keep changes focused; one pull request per topic.
- **Respect the design.** The interface follows shadcn/ui preset `b56mLA` (nova · neutral ·
  teal · Lucide · Inter). UI changes should work in both the Dark and Light themes.
- **Never commit private data.** No cookies, tokens, `%LOCALAPPDATA%` dumps, personal paths,
  downloaded media, `runtime/`, `build/`, `dist/`, `.venv/` or screenshots containing personal
  information.

## Development setup

```powershell
git clone https://github.com/Taha-Kelley/DiS-.git
cd DiS-
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-dev.txt
.\.venv\Scripts\python.exe main.py
```

FFmpeg and Node.js are only required for real downloads; the unit tests and the app window run
without them.

## Tests

```powershell
$env:QT_QPA_PLATFORM = "offscreen"
.\.venv\Scripts\python.exe -m pytest -q
```

- The suite is offline and deterministic: it uses synthetic cookies, temporary folders and a
  sanitised metadata fixture (`tests/fixtures/info_4k.json`), and never touches the real user
  profile.
- Use `tmp_path` + the `isolated_appdata` fixture whenever code reads or writes `%LOCALAPPDATA%`.
- Add tests for new helpers and bug fixes. UI tests should run with the `qapp` fixture.

CI runs the same suite on Python 3.12 with an offscreen Qt platform.

## Building the Windows executable

```powershell
.\.venv\Scripts\python.exe tools\make_runtime.py      # copies local node.exe + ffmpeg/ffprobe to runtime/
.\.venv\Scripts\python.exe tools\make_assets.py       # regenerates build/DiS.ico and version_info.txt
.\.venv\Scripts\pyinstaller.exe --noconfirm DiS.spec  # output: dist\DiS\
```

`tools\make_runtime.py` looks for Node.js and FFmpeg on the machine; it does not download them.
See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the module map.

## Submitting changes

1. Fork the repository and create a topic branch (`fix/mp3-cover`, `feat/...`).
2. Keep commits focused and describe *why* in the message.
3. Update docs and `CHANGELOG.md` when behaviour changes.
4. For visual changes, attach Dark and Light screenshots (use neutral demo data).
5. Open a pull request and fill in the template; CI must be green.

## Reporting bugs and requesting features

Use the issue templates on GitHub. Include the diagnostics from **Settings → About → Copy
diagnostics**. Redact cookie values, tokens, email addresses and personal links before posting.

## Code of conduct

Be respectful and constructive. Harassment, insults or discrimination are not tolerated. Assume
good intent, critique ideas rather than people, and help newcomers.
