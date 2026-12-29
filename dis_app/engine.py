"""yt-dlp powered fetch + download engine for DiS.

All network access happens here and only after the user asks for a video:
one request to read the video's metadata/thumbnails and formats, and one
when a download starts. No telemetry, no background checks.
"""

from __future__ import annotations

import datetime as _dt
import gc
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

import yt_dlp
from yt_dlp.utils import DownloadCancelled, DownloadError

try:  # Fully local: never load yt-dlp plugins from user folders or sys.path.
    from yt_dlp.globals import plugin_dirs as _ytdlp_plugin_dirs
    _ytdlp_plugin_dirs.value = []
except Exception:  # pragma: no cover
    pass

from . import paths

URL_RE = re.compile(r"https?://[^\s<>\"']+", re.I)
ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------
def human_size(n: Optional[float]) -> str:
    if not n or n <= 0:
        return "—"
    n = float(n)
    if n >= 1024 ** 3:
        return f"{n / 1024 ** 3:.2f} GB"
    if n >= 1024 ** 2:
        return f"{n / 1024 ** 2:.1f} MB"
    if n >= 1024:
        return f"{n / 1024:.0f} KB"
    return f"{int(n)} B"


def human_duration(sec: Optional[float]) -> str:
    try:
        sec = int(round(float(sec or 0)))
    except Exception:
        return "0:00"
    if sec < 0:
        sec = 0
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m}:{s:02d}"


def format_views(n: Optional[int]) -> str:
    if not n:
        return ""
    n = int(n)
    if n >= 1_000_000_000:
        return f"{n / 1_000_000_000:.1f}B views"
    if n >= 1_000_000:
        v = n / 1_000_000
        return f"{v:.1f}M views" if v < 100 else f"{v:.0f}M views"
    if n >= 1_000:
        v = n / 1_000
        return f"{v:.1f}K views" if v < 100 else f"{v:.0f}K views"
    return f"{n} views"


def format_date(yyyymmdd: Optional[str]) -> str:
    if not yyyymmdd:
        return ""
    try:
        d = _dt.datetime.strptime(str(yyyymmdd), "%Y%m%d")
        return d.strftime("%b %d, %Y").replace(" 0", " ")
    except Exception:
        return ""


# ---------------------------------------------------------------------------
# errors
# ---------------------------------------------------------------------------
class EngineError(Exception):
    def __init__(self, kind: str, title: str, detail: str = ""):
        super().__init__(title)
        self.kind = kind
        self.title = title
        self.detail = detail or ""


def friendly_error(raw: str) -> tuple[str, str, str]:
    """Turn a yt-dlp error string into (kind, title, friendly detail)."""
    text = ANSI_RE.sub("", str(raw or "")).strip()
    text = re.sub(r"^ERROR:\s*", "", text)
    low = text.lower()
    if any(k in low for k in (
        "sign in to confirm", "not a bot", "login_required", "use --cookies",
        "cookies for the authentication", "confirm your age", "age-restricted",
        "this video is age", "inappropriate for some users",
    )):
        return (
            "session",
            "YouTube asked for a signed-in session.",
            "Your session may have expired or YouTube wants a quick verification. "
            "Open Settings → Account and refresh your session, then try again.",
        )
    if "private video" in low or "this video is private" in low:
        return ("private", "This video is private.",
                "Only videos shared with your account can be downloaded.")
    if "members-only" in low or "join this channel" in low:
        return ("members", "This video is for channel members.",
                "Your account doesn't have access to this members-only video.")
    if "video unavailable" in low or "this video is unavailable" in low:
        return ("unavailable", "This video is unavailable.",
                "It may have been removed, made private, or blocked in your region.")
    if "unsupported url" in low:
        return ("url", "That link isn't supported.",
                "Paste a direct link to a single YouTube video.")
    if "no video formats found" in low or "requested format is not available" in low:
        return ("formats", "No downloadable formats were found.",
                "YouTube didn't return any playable streams. Refresh your session in "
                "Settings → Account and try again.")
    if any(k in low for k in (
        "timed out", "timeout", "getaddrinfo", "failed to resolve", "name or service not known",
        "connection refused", "connection reset", "network is unreachable", "unable to download webpage",
        "ssl", "proxy", "connectionerror", "remotedisconnected", "max retries exceeded",
    )):
        return ("network", "Couldn't reach YouTube.",
                "Check your internet connection and try again.")
    detail = re.sub(r"\s+", " ", text)[:320]
    return ("generic", "Download failed.", detail or "Something went wrong. Please try again.")


def normalize_url(text: str) -> str:
    text = (text or "").strip()
    if not text:
        raise EngineError("input", "Paste a link first.",
                          "Copy a YouTube video URL and paste it in the box above.")
    m = URL_RE.search(text)
    if m:
        return m.group(0).rstrip(".,);]}")
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", text):
        return f"https://www.youtube.com/watch?v={text}"
    if re.match(r"^(www\.|m\.|music\.)?(youtube\.com|youtu\.be)/", text, re.I):
        return "https://" + text
    raise EngineError("input", "That doesn't look like a link.",
                      "Paste a YouTube video URL, for example https://www.youtube.com/watch?v=…")


# ---------------------------------------------------------------------------
# environment (node + ffmpeg)
# ---------------------------------------------------------------------------
_ENV_CACHE: dict = {}


def find_node() -> Optional[str]:
    if "node" in _ENV_CACHE:
        return _ENV_CACHE["node"]
    cands = []
    if getattr(sys, "frozen", False):
        bases = [Path(sys.executable).parent]
        if getattr(sys, "_MEIPASS", None):
            bases.append(Path(sys._MEIPASS))
        for b in bases:
            cands.append(b / "runtime" / "node.exe")
            cands.append(b / "runtime" / "node" / "node.exe")
            cands.append(b / "node.exe")
    w = shutil.which("node")
    if w:
        cands.append(Path(w))
    for env in ("ProgramFiles", "ProgramFiles(x86)"):
        base = os.environ.get(env)
        if base:
            cands.append(Path(base) / "nodejs" / "node.exe")
    local = os.environ.get("LOCALAPPDATA")
    if local:
        cands.append(Path(local) / "Programs" / "nodejs" / "node.exe")
    found = None
    for c in cands:
        try:
            if c.exists() and c.is_file():
                found = str(c)
                break
        except OSError:
            continue
    _ENV_CACHE["node"] = found
    return found


def find_ffmpeg_dir() -> Optional[str]:
    if "ffmpeg" in _ENV_CACHE:
        return _ENV_CACHE["ffmpeg"]
    found = None
    if getattr(sys, "frozen", False):
        bases = [Path(sys.executable).parent]
        if getattr(sys, "_MEIPASS", None):
            bases.append(Path(sys._MEIPASS))
        for b in bases:
            for rel in ("runtime/ffmpeg", "runtime", "ffmpeg"):
                c = b / rel
                if (c / "ffmpeg.exe").exists() or (c / "ffmpeg").exists():
                    found = str(c)
                    break
            if found:
                break
    if not found:
        w = shutil.which("ffmpeg")
        if w:
            found = str(Path(w).parent)
    if not found:
        env_dir = os.environ.get("FFMPEG_DIR") or os.environ.get("FFMPEG_PATH")
        if env_dir and Path(env_dir).exists():
            found = env_dir
    _ENV_CACHE["ffmpeg"] = found
    return found


def _run_quiet(cmd: list[str], timeout: float = 4.0) -> str:
    try:
        flags = 0
        if os.name == "nt":
            flags = 0x08000000  # CREATE_NO_WINDOW
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                             creationflags=flags, errors="replace")
        return (out.stdout or out.stderr or "").strip()
    except Exception:
        return ""


def environment_info() -> dict:
    node = find_node()
    node_ver = ""
    if node:
        line = _run_quiet([node, "--version"]).splitlines()
        node_ver = line[0].strip() if line else ""
    ff = find_ffmpeg_dir()
    ff_ver = ""
    if ff:
        exe = os.path.join(ff, "ffmpeg.exe") if os.name == "nt" else os.path.join(ff, "ffmpeg")
        line = _run_quiet([exe, "-version"]).splitlines()
        if line:
            m = re.search(r"ffmpeg version (\S+)", line[0])
            ff_ver = m.group(1) if m else line[0][:24]
    return {
        "ytdlp": getattr(yt_dlp.version, "__version__", ""),
        "node": node_ver,
        "node_path": node or "",
        "ffmpeg": ff_ver,
        "ffmpeg_path": ff or "",
    }


# ---------------------------------------------------------------------------
# logging bridge
# ---------------------------------------------------------------------------
class _Logger:
    def __init__(self, status_cb: Optional[Callable[[str], None]] = None):
        self.status_cb = status_cb
        self._last = ""

    def _status(self, text: str) -> None:
        if self.status_cb and text != self._last:
            self._last = text
            try:
                self.status_cb(text)
            except Exception:
                pass

    def debug(self, msg: str) -> None:
        if not isinstance(msg, str) or not msg.startswith("["):
            return
        low = msg.lower()
        if "downloading webpage" in low:
            self._status("Connecting to YouTube…")
        elif "solving js challenges" in low:
            self._status("Preparing video formats…")
        elif "initial data" in low:
            self._status("Reading video details…")
        elif "downloading player" in low or "player api" in low or "client config" in low:
            self._status("Preparing video formats…")

    def info(self, msg: str) -> None:
        pass

    def warning(self, msg: str) -> None:
        pass

    def error(self, msg: str) -> None:
        pass


# ---------------------------------------------------------------------------
# data model
# ---------------------------------------------------------------------------
@dataclass
class QualityOption:
    kind: str                       # 'video' or 'audio'
    title: str
    sub: str
    badge: str = ""
    selector: str = ""
    ext: str = "mp4"
    tag: str = ""
    estimated_size: Optional[int] = None
    height: Optional[int] = None
    fps: Optional[float] = None
    codec: str = ""
    video_id: Optional[str] = None
    audio_id: Optional[str] = None
    postprocessors: list = field(default_factory=list)
    writethumbnail: bool = False
    merge_format: Optional[str] = None


@dataclass
class VideoInfo:
    id: str
    title: str
    uploader: str
    duration: int
    view_count: Optional[int]
    upload_date: str
    thumbnail_url: str
    webpage_url: str
    qualities: list = field(default_factory=list)
    audio: list = field(default_factory=list)
    thumb_path: Optional[str] = None


# ---------------------------------------------------------------------------
# format analysis
# ---------------------------------------------------------------------------
def _vc(f) -> str:
    v = (f.get("vcodec") or "").strip().lower()
    return "" if v == "none" else v


def _ac(f) -> str:
    v = (f.get("acodec") or "").strip().lower()
    return "" if v == "none" else v


def _abr(f) -> float:
    try:
        return float(f.get("abr") or f.get("tbr") or 0)
    except Exception:
        return 0.0


def _tbr(f) -> float:
    try:
        return float(f.get("tbr") or 0)
    except Exception:
        return 0.0


def _fsize(f, duration: float = 0) -> Optional[int]:
    for key in ("filesize", "filesize_approx"):
        try:
            v = f.get(key)
            if v and float(v) > 0:
                return int(float(v))
        except Exception:
            continue
    tbr = _tbr(f)
    if tbr > 0 and duration and duration > 0:
        return int(tbr * 1000 / 8 * duration)
    return None


def _usable(f) -> bool:
    if f.get("format_note") == "storyboard":
        return False
    if (f.get("ext") or "") == "mhtml":
        return False
    proto = (f.get("protocol") or "").lower()
    if proto and not (proto.startswith("http") or proto in ("https", "m3u8_native", "m3u8")):
        return False
    if not (f.get("url") or f.get("fragments")):
        return False
    return True


def _codec_name(codec: str) -> str:
    c = codec.lower()
    if c.startswith("avc") or "h264" in c or "avc1" in c:
        return "H.264"
    if c.startswith("av01") or c.startswith("av1"):
        return "AV1"
    if c.startswith("vp9") or c.startswith("vp09"):
        return "VP9"
    if c.startswith("vp8"):
        return "VP8"
    if c.startswith("hev") or c.startswith("hvc") or c.startswith("h265"):
        return "H.265"
    return "Video"


def _codec_rank(codec: str) -> int:
    c = codec.lower()
    if c.startswith("avc") or "avc1" in c:
        return 3
    if c.startswith("av01") or c.startswith("av1"):
        return 2
    if c.startswith("vp9") or c.startswith("vp09"):
        return 1
    return 0


def _pick_audio_for_video(audio_only: list, video_ext: str):
    if not audio_only:
        return None
    aac = [a for a in audio_only if a.get("ext") == "m4a" and _ac(a).startswith("mp4a")]
    opus = [a for a in audio_only if a.get("ext") == "webm" and "opus" in _ac(a)]
    if video_ext == "mp4":
        pool = aac or [a for a in audio_only if a.get("ext") == "m4a"] or opus or list(audio_only)
        if pool is aac or any(_ac(a).startswith("mp4a") for a in pool):
            return max(pool, key=lambda a: (1 if _ac(a).startswith("mp4a.40.2") else 0, _abr(a)))
        return max(pool, key=_abr)
    if video_ext == "webm":
        pool = opus or [a for a in audio_only if a.get("ext") == "webm"] or aac or list(audio_only)
        return max(pool, key=_abr)
    return max(audio_only, key=_abr)


def _pick_best_audio(audio_only: list, prefer_m4a: bool = False):
    if not audio_only:
        return None
    pool = [a for a in audio_only if _ac(a) not in ("ac-3", "ec-3", "eac3")] or list(audio_only)
    if prefer_m4a:
        m4a = [a for a in pool if a.get("ext") == "m4a" and _ac(a).startswith("mp4a")]
        if m4a:
            return max(m4a, key=lambda a: (1 if _ac(a).startswith("mp4a.40.2") else 0, _abr(a)))
    # Prefer well-supported codecs, then highest bitrate.
    def score(a):
        ac = _ac(a)
        pref = 2 if ac.startswith("mp4a.40.2") else 1 if (ac.startswith("mp4a") or "opus" in ac) else 0
        return (pref if prefer_m4a else 0, _abr(a))
    return max(pool, key=score)


def _merged_ext(video_ext: str, audio_ext: str) -> str:
    ve, ae = (video_ext or "").lower(), (audio_ext or "").lower()
    if ve == "mp4" and ae in ("m4a", "mp4"):
        return "mp4"
    if ve == "webm" and ae == "webm":
        return "webm"
    if ve in ("mp4", "m4a") and ae in ("mp4", "m4a"):
        return "mp4"
    return "mkv"


def _audio_pps(codec: str, quality, embed: bool) -> list:
    pps = [{"key": "FFmpegExtractAudio", "preferredcodec": codec,
            "preferredquality": None if quality is None else str(quality)}]
    pps.append({"key": "FFmpegMetadata", "add_metadata": True})
    if embed:
        pps.append({"key": "EmbedThumbnail", "already_have_thumbnail": False})
    return pps


def _build_options(info: dict) -> tuple[list, list]:
    duration = 0.0
    try:
        duration = float(info.get("duration") or 0)
    except Exception:
        duration = 0.0

    formats = [f for f in (info.get("formats") or []) if isinstance(f, dict) and _usable(f)]
    audio_only = [f for f in formats if not _vc(f) and _ac(f) and f.get("format_id")]
    video_only = [f for f in formats if _vc(f) and not _ac(f) and f.get("format_id")]
    progressive = [f for f in formats if _vc(f) and _ac(f) and f.get("format_id")]

    video_opts: list[QualityOption] = []
    audio_cache = {}

    def get_audio(video_ext: str):
        if video_ext not in audio_cache:
            audio_cache[video_ext] = _pick_audio_for_video(audio_only, video_ext)
        return audio_cache[video_ext]

    # Group candidates by height (video-only + progressive fallback).
    heights = sorted({int(f["height"]) for f in (video_only + progressive) if f.get("height")}, reverse=True)
    for h in heights:
        if h < 120:
            continue
        vo = [f for f in video_only if int(f.get("height") or 0) == h]
        if vo:
            vo.sort(key=lambda f: (
                float(f.get("fps") or 0), _codec_rank(_vc(f)), _tbr(f)
            ), reverse=True)
            vfmt = vo[0]
            afmt = get_audio((vfmt.get("ext") or "mp4").lower())
            vid = str(vfmt.get("format_id"))
            if afmt:
                aid = str(afmt.get("format_id"))
                selector = f"{vid}+{aid}"
                ext = _merged_ext(vfmt.get("ext") or "mp4", afmt.get("ext") or "m4a")
                est = None
                vs, as_ = _fsize(vfmt, duration), _fsize(afmt, duration)
                if vs or as_:
                    est = (vs or 0) + (as_ or 0)
            else:
                aid = None
                selector = vid
                ext = (vfmt.get("ext") or "mp4").lower()
                est = _fsize(vfmt, duration)
        else:
            # Only a combined (progressive) stream exists at this height.
            progressive.sort(key=lambda f: (_codec_rank(_vc(f)), _tbr(f)), reverse=True)
            vfmt = next(f for f in progressive if int(f.get("height") or 0) == h)
            vid = str(vfmt.get("format_id"))
            aid = None
            selector = vid
            ext = (vfmt.get("ext") or "mp4").lower()
            est = _fsize(vfmt, duration)

        fps = float(vfmt.get("fps") or 0)
        fps_i = int(round(fps))
        vcodec = _vc(vfmt)
        codec_name = _codec_name(vcodec)
        title = f"{h}p" + (f"{fps_i}" if fps_i >= 50 else "")
        parts = [ext.upper(), codec_name]
        if est:
            parts.append("≈ " + human_size(est))
        badge = ""
        if h >= 2160:
            badge = "4K"
        elif h >= 1440:
            badge = "2K"
        dyn = str(vfmt.get("dynamic_range") or "").upper()
        if dyn and dyn not in ("SDR", "NONE", "UNKNOWN"):
            badge = (badge + " HDR").strip()
        merge_fmt = ext if (aid and ext in ("mp4", "webm")) else None
        video_opts.append(QualityOption(
            kind="video",
            title=title,
            sub=" · ".join(parts),
            badge=badge,
            selector=selector,
            ext=ext,
            tag=title,
            estimated_size=est,
            height=h,
            fps=fps,
            codec=codec_name,
            video_id=vid,
            audio_id=aid,
            merge_format=merge_fmt,
        ))

    video_opts.sort(key=lambda o: (o.height or 0, o.fps or 0), reverse=True)

    # --- audio-only options -------------------------------------------------
    audio_opts: list[QualityOption] = []
    best_audio = _pick_best_audio(audio_only, prefer_m4a=False)
    m4a_audio = _pick_best_audio(audio_only, prefer_m4a=True)
    if best_audio:
        bid = str(best_audio.get("format_id"))
        for kbps, sub in (
            (320, "Maximum quality · cover art"),
            (192, "Balanced quality · cover art"),
            (128, "Compact size · cover art"),
        ):
            est = int(kbps * 1000 / 8 * duration) if duration else None
            audio_opts.append(QualityOption(
                kind="audio",
                title=f"MP3 · {kbps} kbps",
                sub=sub,
                selector=bid,
                ext="mp3",
                tag=f"MP3 {kbps}kbps",
                estimated_size=est,
                codec="MP3",
                audio_id=bid,
                postprocessors=_audio_pps("mp3", str(kbps), embed=True),
                writethumbnail=True,
            ))
        if m4a_audio:
            mid = str(m4a_audio.get("format_id"))
            est = _fsize(m4a_audio, duration)
            audio_opts.append(QualityOption(
                kind="audio",
                title="M4A · AAC",
                sub="Original quality · no re-encode",
                selector=mid,
                ext="m4a",
                tag="M4A",
                estimated_size=est,
                codec="AAC",
                audio_id=mid,
                postprocessors=_audio_pps("m4a", "0", embed=False),
            ))
        est_wav = int(duration * 44100 * 2 * 2) if duration else None  # 16-bit stereo PCM
        audio_opts.append(QualityOption(
            kind="audio",
            title="WAV · Lossless",
            sub="Uncompressed PCM · large file",
            selector=bid,
            ext="wav",
            tag="WAV",
            estimated_size=est_wav,
            codec="PCM",
            audio_id=bid,
            postprocessors=_audio_pps("wav", "0", embed=False),
        ))
    return video_opts, audio_opts


# ---------------------------------------------------------------------------
# fetch
# ---------------------------------------------------------------------------
def _base_opts(status_cb: Optional[Callable[[str], None]] = None, with_cookies: bool = True) -> dict:
    opts: dict = {
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "noplaylist": True,
        "windowsfilenames": True,
        "cachedir": str(paths.cache_dir()),
        "socket_timeout": 25,
        "retries": 5,
        "logger": _Logger(status_cb),
        "color": "no_color",
    }
    ck = paths.cookies_path()
    if with_cookies and ck.exists():
        opts["cookiefile"] = str(ck)
    node = find_node()
    if node:
        opts["js_runtimes"] = {"node": {"path": node}}
    else:
        opts["js_runtimes"] = {}
    ff = find_ffmpeg_dir()
    if ff:
        opts["ffmpeg_location"] = ff
    return opts


def _download_thumbnail(url: str, vid: str) -> Optional[str]:
    if not url or not re.fullmatch(r"[A-Za-z0-9_-]{1,32}", vid or ""):
        return None
    dest = paths.thumbs_dir() / f"{vid}.jpg"
    if dest.exists() and dest.stat().st_size > 500:
        return str(dest)
    try:
        import requests
        r = requests.get(url, timeout=12, headers={
            "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                           "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")
        })
        if r.ok and len(r.content) > 500:
            dest.write_bytes(r.content)
            return str(dest)
    except Exception:
        pass
    return str(dest) if dest.exists() else None


def fetch_video_info(url_or_text: str, status_cb: Optional[Callable[[str], None]] = None) -> VideoInfo:
    url = normalize_url(url_or_text)
    node = find_node()
    if not node:
        raise EngineError(
            "runtime", "A required component is missing.",
            "DiS needs Node.js 22 or newer to unlock YouTube formats. "
            "Install Node.js, restart DiS and try again.",
        )
    opts = _base_opts(status_cb)
    opts["skip_download"] = True
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
    except EngineError:
        raise
    except DownloadError as exc:
        kind, title, detail = friendly_error(str(exc))
        raise EngineError(kind, title, detail)
    except Exception as exc:
        kind, title, detail = friendly_error(str(exc))
        raise EngineError(kind, title, detail)

    if not isinstance(info, dict):
        raise EngineError("generic", "Couldn't read this video.", "YouTube returned an empty response.")
    if info.get("_type") == "playlist" or (info.get("entries") is not None and not info.get("formats")):
        raise EngineError("playlist", "Playlists aren't supported.",
                          "Paste a link to a single video instead of a playlist or channel.")
    if info.get("is_live"):
        raise EngineError("live", "Live streams aren't supported.",
                          "Wait until the stream ends, or paste a link to a regular video.")
    if info.get("_type") == "url" or not info.get("formats"):
        # Some URLs (e.g. generic redirects) need a second pass.
        if info.get("webpage_url") and info.get("webpage_url") != url:
            opts2 = dict(opts)
            with yt_dlp.YoutubeDL(opts2) as ydl:
                info = ydl.extract_info(info["webpage_url"], download=False)

    if not info.get("formats"):
        raise EngineError("formats", "No downloadable formats were found.",
                          "Refresh your session in Settings → Account and try again.")

    video_opts, audio_opts = _build_options(info)
    if not video_opts and not audio_opts:
        raise EngineError("formats", "No downloadable formats were found.",
                          "Refresh your session in Settings → Account and try again.")

    vid = str(info.get("id") or "")
    thumb_url = str(info.get("thumbnail") or "")
    thumb_path = _download_thumbnail(thumb_url, vid)

    return VideoInfo(
        id=vid,
        title=str(info.get("title") or "Untitled video"),
        uploader=str(info.get("uploader") or info.get("channel") or ""),
        duration=int(info.get("duration") or 0),
        view_count=info.get("view_count"),
        upload_date=str(info.get("upload_date") or ""),
        thumbnail_url=thumb_url,
        webpage_url=str(info.get("webpage_url") or url),
        qualities=video_opts,
        audio=audio_opts,
        thumb_path=thumb_path,
    )


# ---------------------------------------------------------------------------
# download worker
# ---------------------------------------------------------------------------
try:
    from PySide6.QtCore import QThread, Signal
except Exception:  # pragma: no cover - allows engine import without Qt
    QThread = object  # type: ignore
    class Signal:  # type: ignore
        def __init__(self, *a, **k):
            pass


_PP_LABELS = {
    "Merger": "Merging video & audio…",
    "ExtractAudio": "Converting audio…",
    "Metadata": "Adding metadata…",
    "EmbedThumbnail": "Embedding cover art…",
    "FixupM4a": "Finalizing audio…",
    "FixupM3u8": "Finalizing…",
    "MoveFiles": "Finishing up…",
    "FFmpegVideoRemuxer": "Remuxing…",
    "FFmpegVideoConvertor": "Converting…",
    "FFmpegMetadata": "Adding metadata…",
}


class DownloadWorker(QThread):
    progress = Signal(dict)
    stage = Signal(str)
    done = Signal(dict)
    failed = Signal(str, str, str)
    canceled = Signal()

    def __init__(self, url: str, option: QualityOption, output_dir: str, parent=None):
        super().__init__(parent)
        self.url = url
        self.option = option
        self.output_dir = output_dir
        self._cancel = threading.Event()
        self._seen_files: list[str] = []
        self._done_bytes = 0
        self._cur_file: Optional[str] = None
        self._cur_downloaded = 0
        self._last_emit = 0.0
        self._last_stage = ""
        self._last_percent = 0.0

    def cancel(self) -> None:
        self._cancel.set()

    # -- helpers used inside the worker thread ---------------------------
    def _emit_progress(self, percent: Optional[float], label: str, speed=None, eta=None, force=False):
        now = time.monotonic()
        if not force and (now - self._last_emit) < 0.08 and label == self._last_label:
            return
        self._last_emit = now
        self._last_label = label
        if percent is not None:
            self._last_percent = max(self._last_percent, min(99.0, max(0.0, percent)))
        self.progress.emit({
            "percent": percent,
            "label": label,
            "speed": speed,
            "eta": eta,
            "downloaded": self._done_bytes + self._cur_downloaded,
        })

    def _total_estimate(self, d: dict) -> float:
        est = self.option.estimated_size or 0
        if not est:
            cur_total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            est = self._done_bytes + float(cur_total or 0)
        return float(est or 0)

    def _hook(self, d: dict) -> None:
        if self._cancel.is_set():
            raise DownloadCancelled("Canceled by user")
        try:
            status = d.get("status")
            if status == "downloading":
                fn = d.get("filename") or ""
                if fn and fn not in self._seen_files:
                    self._seen_files.append(fn)
                if self._cur_file is None:
                    self._cur_file = fn
                elif fn != self._cur_file:
                    self._done_bytes += self._cur_downloaded
                    self._cur_file = fn
                    self._cur_downloaded = 0
                    self._last_percent = 0.0
                self._cur_downloaded = int(d.get("downloaded_bytes") or 0)
                total_est = self._total_estimate(d)
                percent = None
                if total_est > 0:
                    percent = min(99.0, (self._done_bytes + self._cur_downloaded) / total_est * 100.0)
                elif d.get("total_bytes"):
                    percent = self._cur_downloaded / float(d["total_bytes"]) * 100.0
                fmt = str((d.get("info_dict") or {}).get("format_id") or "")
                if self.option.kind == "audio":
                    label = "Downloading audio…"
                elif self.option.audio_id and fmt == self.option.audio_id:
                    label = "Downloading audio…"
                elif self.option.video_id and fmt == self.option.video_id:
                    label = "Downloading video…"
                else:
                    label = "Downloading…"
                speed = d.get("speed")
                eta = d.get("eta")
                self._emit_progress(percent, label, speed, eta)
            elif status == "finished":
                got = d.get("downloaded_bytes")
                if got is None:
                    got = self._cur_downloaded
                self._done_bytes += int(got or 0)
                self._cur_file = None
                self._cur_downloaded = 0
                total_est = self._total_estimate(d)
                if total_est > 0:
                    pct = min(98.5, self._done_bytes / total_est * 100.0)
                else:
                    pct = 95.0
                self._last_percent = max(self._last_percent, pct)
                self._emit_progress(pct, "Preparing…", None, None, force=True)
        except DownloadCancelled:
            raise
        except Exception:
            # Never let a UI progress bug break a download.
            pass

    def _pp_hook(self, d: dict) -> None:
        try:
            pp = str(d.get("postprocessor") or "")
            if d.get("status") == "started":
                label = _PP_LABELS.get(pp, "Processing…")
                if label != self._last_stage:
                    self._last_stage = label
                    self.stage.emit(label)
                    self._last_label = label
                    self._last_emit = 0.0
                    self.progress.emit({
                        "percent": self._last_percent,
                        "label": label,
                        "speed": None,
                        "eta": None,
                        "downloaded": self._done_bytes,
                    })
        except Exception:
            pass

    @staticmethod
    def _strip_partial_suffix(name: str) -> str:
        """Reduce a yt-dlp temp name to its final target name."""
        base = re.sub(r"(\.part)?-Frag\d+.*$", "", name, flags=re.I)
        base = re.sub(r"\.(part|ytdl|temp|tmp)$", "", base, flags=re.I)
        return base

    @staticmethod
    def _partial_files(targets: dict[Path, set[str]]) -> list[Path]:
        out: list[Path] = []
        for folder, bases in targets.items():
            try:
                entries = list(folder.iterdir())
            except OSError:
                continue
            for f in entries:
                try:
                    if not f.is_file():
                        continue
                except OSError:
                    continue
                n = f.name
                for base in bases:
                    if not n.startswith(base):
                        continue
                    rest = n[len(base):]
                    low = rest.lower()
                    base_is_fragment = re.search(r"\.f[0-9a-z_-]+\.", base, re.I) is not None
                    if (
                        low.startswith(".part") or low.startswith(".ytdl")
                        or low.startswith(".temp") or low.startswith(".tmp")
                        or (base_is_fragment and low == "")
                        or re.match(r"\.f[0-9a-z_-]+\.", rest, re.I) is not None
                    ):
                        out.append(f)
                    break
        return out

    @classmethod
    def _remove_partials(cls, targets: dict[Path, set[str]]) -> list[Path]:
        left: list[Path] = []
        for f in cls._partial_files(targets):
            gone = False
            for _ in range(3):
                try:
                    f.unlink()
                    gone = True
                    break
                except FileNotFoundError:
                    gone = True
                    break
                except OSError:
                    time.sleep(0.05)
            if not gone:
                try:
                    if f.exists():
                        left.append(f)
                except OSError:
                    left.append(f)
        return left

    @classmethod
    def _deferred_cleanup(cls, targets: dict[Path, set[str]]) -> None:
        # yt-dlp fragment workers can keep the temp file locked for a moment
        # after cancellation; keep retrying quietly in the background.
        deadline = time.monotonic() + 25.0
        while time.monotonic() < deadline:
            # yt-dlp keeps temp-file handles in reference cycles; collect so
            # the OS lock is released before retrying.
            gc.collect()
            if not cls._remove_partials(targets):
                return
            time.sleep(0.25)

    def _cleanup_partial(self) -> None:
        """Delete everything this canceled/failed run left half-written."""
        targets: dict[Path, set[str]] = {}
        for fn in list(self._seen_files):
            if not fn:
                continue
            p = Path(fn)
            base = self._strip_partial_suffix(p.name)
            targets.setdefault(p.parent, set()).add(base)
        if not targets:
            return
        if self._remove_partials(targets):
            threading.Thread(target=self._deferred_cleanup, args=(targets,), daemon=True).start()

    def run(self) -> None:  # noqa: C901
        self._last_label = ""
        try:
            if not find_ffmpeg_dir():
                self.failed.emit(
                    "ffmpeg", "FFmpeg is required to finish downloads.",
                    "Install FFmpeg and make sure it is on PATH, then restart DiS."
                )
                return
            outdir = Path(self.output_dir)
            outdir.mkdir(parents=True, exist_ok=True)

            node = find_node()
            opts = _base_opts(None)
            if not node:
                opts["js_runtimes"] = {}
            opts.update({
                "outtmpl": {"default": os.path.join(str(outdir), "%(title)s [" + self.option.tag + "].%(ext)s")},
                "format": self.option.selector,
                "progress_hooks": [self._hook],
                "postprocessor_hooks": [self._pp_hook],
                "overwrites": False,
                "continuedl": True,
                "nopart": False,
                "concurrent_fragment_downloads": 4,
                "retries": 10,
                "fragment_retries": 10,
                "writethumbnail": bool(self.option.writethumbnail),
                "noplaylist": True,
            })
            if self.option.postprocessors:
                opts["postprocessors"] = self.option.postprocessors
            if self.option.merge_format:
                opts["merge_output_format"] = self.option.merge_format

            self._emit_progress(0.0, "Starting…", None, None, force=True)
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(self.url, download=True)
                if info is None:
                    raise DownloadError("Empty response from yt-dlp")

                filepath = None
                for rd in reversed(info.get("requested_downloads") or []):
                    for key in ("filepath", "_filename"):
                        fp = rd.get(key)
                        if fp and os.path.exists(fp):
                            filepath = fp
                            break
                    if filepath:
                        break
                if not filepath:
                    fp = info.get("filepath")
                    if fp and os.path.exists(fp):
                        filepath = fp
                if not filepath:
                    try:
                        base = ydl.prepare_filename(info)
                        stem = os.path.splitext(base)[0]
                        for ext in (self.option.ext, "mp4", "mkv", "webm", "mp3", "m4a", "wav"):
                            cand = f"{stem}.{ext}"
                            if os.path.exists(cand):
                                filepath = cand
                                break
                    except Exception:
                        filepath = None
                if not filepath or not os.path.exists(filepath):
                    raise DownloadError("Download finished but the output file could not be found")

                # A new file was created this run; make sure thumbnail sidecars are gone.
                stem = os.path.splitext(filepath)[0]
                for ext in (".jpg", ".jpeg", ".png", ".webp"):
                    try:
                        leftover = stem + ext
                        if leftover.lower() != filepath.lower() and os.path.exists(leftover):
                            os.remove(leftover)
                    except OSError:
                        pass

                result = {
                    "file_path": os.path.abspath(filepath),
                    "size": os.path.getsize(filepath),
                    "title": info.get("title") or os.path.splitext(os.path.basename(filepath))[0],
                    "id": str(info.get("id") or ""),
                    "uploader": info.get("uploader") or info.get("channel") or "",
                    "duration": int(info.get("duration") or 0),
                    "webpage_url": info.get("webpage_url") or self.url,
                    "ext": os.path.splitext(filepath)[1].lstrip(".").lower(),
                    "kind": self.option.kind,
                }
            self.done.emit(result)
        except DownloadCancelled:
            self._cleanup_partial()
            self.canceled.emit()
        except Exception as exc:
            if self._cancel.is_set():
                self._cleanup_partial()
                self.canceled.emit()
                return
            if isinstance(exc, EngineError):
                self.failed.emit(exc.kind, exc.title, exc.detail)
                return
            kind, title, detail = friendly_error(str(exc))
            self.failed.emit(kind, title, detail)
