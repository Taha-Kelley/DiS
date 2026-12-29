"""Pure-Python tests for the formatting helpers and the option builder."""

from __future__ import annotations

import json

import pytest

from conftest import FIXTURES
from dis_app import engine


# ---------------------------------------------------------------------------
# formatting helpers
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, "—"),
        (0, "—"),
        (-10, "—"),
        (512, "512 B"),
        (1536, "2 KB"),
        (5 * 1024 ** 2, "5.0 MB"),
        (int(2.5 * 1024 ** 3), "2.50 GB"),
    ],
)
def test_human_size(value, expected):
    assert engine.human_size(value) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, "0:00"),
        (0, "0:00"),
        (-5, "0:00"),
        (59, "0:59"),
        (60, "1:00"),
        (635, "10:35"),
        (3661, "1:01:01"),
    ],
)
def test_human_duration(value, expected):
    assert engine.human_duration(value) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, ""),
        (0, ""),
        (999, "999 views"),
        (1500, "1.5K views"),
        (250_000, "250K views"),
        (1_200_000, "1.2M views"),
        (150_000_000, "150M views"),
        (2_100_000_000, "2.1B views"),
    ],
)
def test_format_views(value, expected):
    assert engine.format_views(value) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, ""),
        ("", ""),
        ("20141110", "Nov 10, 2014"),
        ("20240105", "Jan 5, 2024"),
        ("not-a-date", ""),
    ],
)
def test_format_date(value, expected):
    assert engine.format_date(value) == expected


# ---------------------------------------------------------------------------
# error translation
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("raw", "kind"),
    [
        ("ERROR: Sign in to confirm you're not a bot", "session"),
        ("This video is age-restricted", "session"),
        ("Private video. Sign in if you've been granted access", "private"),
        ("Join this channel to get access to members-only content", "members"),
        ("ERROR: Video unavailable", "unavailable"),
        ("Unsupported URL: https://example.invalid/page", "url"),
        ("Requested format is not available", "formats"),
        ("Unable to download webpage: timed out", "network"),
        ("getaddrinfo failed", "network"),
        ("something entirely unexpected happened", "generic"),
    ],
)
def test_friendly_error_kinds(raw, kind):
    got_kind, title, detail = engine.friendly_error(raw)
    assert got_kind == kind
    assert title
    assert detail


def test_friendly_error_strips_ansi_and_limits_length():
    raw = "\x1b[31mERROR:\x1b[0m " + ("x" * 600)
    kind, title, detail = engine.friendly_error(raw)
    assert kind == "generic"
    assert len(detail) <= 320
    assert "\x1b[" not in detail


def test_friendly_error_generic_fallback_text():
    kind, title, detail = engine.friendly_error("")
    assert kind == "generic"
    assert title == "Download failed."
    assert "went wrong" in detail


# ---------------------------------------------------------------------------
# URL normalisation
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("https://www.youtube.com/watch?v=jNQXAC9IVRw",
         "https://www.youtube.com/watch?v=jNQXAC9IVRw"),
        ("  https://youtu.be/jNQXAC9IVRw?t=3  ", "https://youtu.be/jNQXAC9IVRw?t=3"),
        ("watch this: https://www.youtube.com/shorts/jNQXAC9IVRw.",
         "https://www.youtube.com/shorts/jNQXAC9IVRw"),
        ("jNQXAC9IVRw", "https://www.youtube.com/watch?v=jNQXAC9IVRw"),
        ("youtube.com/watch?v=jNQXAC9IVRw", "https://youtube.com/watch?v=jNQXAC9IVRw"),
        ("music.youtube.com/watch?v=jNQXAC9IVRw",
         "https://music.youtube.com/watch?v=jNQXAC9IVRw"),
    ],
)
def test_normalize_url_valid(raw, expected):
    assert engine.normalize_url(raw) == expected


@pytest.mark.parametrize("raw", ["", "   ", "hello world", "example.invalid/nope"])
def test_normalize_url_rejects_bad_input(raw):
    with pytest.raises(engine.EngineError) as excinfo:
        engine.normalize_url(raw)
    assert excinfo.value.kind == "input"


# ---------------------------------------------------------------------------
# format selection
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def info_4k():
    return json.loads((FIXTURES / "info_4k.json").read_text(encoding="utf-8"))


def test_fixture_is_sanitised(info_4k):
    """The committed fixture must contain no real media URLs or signed tokens."""
    assert info_4k["id"] == "aqz-KE-bpKQ"
    for fmt in info_4k["formats"]:
        url = fmt.get("url")
        if url:
            assert url.startswith("https://example.invalid/")


def test_build_options_video_qualities(info_4k):
    videos, audios = engine._build_options(info_4k)
    assert [o.title for o in videos] == [
        "2160p60", "1440p60", "1080p60", "720p60", "480p", "360p", "240p", "144p",
    ]
    assert [o.badge for o in videos[:2]] == ["4K", "2K"]
    top = videos[0]
    assert top.kind == "video"
    assert top.selector == "401+258"          # AV1 4K video + AAC audio
    assert top.ext == "mp4" and top.merge_format == "mp4"
    assert top.height == 2160 and top.fps == 60
    assert top.codec == "AV1"
    assert top.estimated_size and top.estimated_size > 0
    # Storyboards (mhtml) must never become quality rows.
    assert all("storyboard" not in o.sub.lower() for o in videos)


def test_build_options_audio_formats(info_4k):
    _, audios = engine._build_options(info_4k)
    assert [a.title for a in audios] == [
        "MP3 · 320 kbps", "MP3 · 192 kbps", "MP3 · 128 kbps", "M4A · AAC", "WAV · Lossless",
    ]
    mp3_320, _, _, m4a, wav = audios
    assert mp3_320.ext == "mp3" and mp3_320.tag == "MP3 320kbps"
    assert mp3_320.writethumbnail is True
    assert [p["key"] for p in mp3_320.postprocessors] == [
        "FFmpegExtractAudio", "FFmpegMetadata", "EmbedThumbnail",
    ]
    assert mp3_320.postprocessors[0]["preferredquality"] == "320"
    assert mp3_320.estimated_size == int(320 * 1000 / 8 * info_4k["duration"])
    assert m4a.ext == "m4a" and m4a.tag == "M4A"
    assert m4a.writethumbnail is False
    assert [p["key"] for p in m4a.postprocessors] == ["FFmpegExtractAudio", "FFmpegMetadata"]
    assert wav.ext == "wav" and wav.tag == "WAV"
    assert wav.postprocessors[0]["preferredcodec"] == "wav"


def test_build_options_filters_storyboards_and_missing_urls():
    data = {
        "duration": 60,
        "formats": [
            {"format_id": "sb0", "ext": "mhtml", "format_note": "storyboard",
             "vcodec": "none", "acodec": "none", "url": "https://example.invalid/sb"},
            {"format_id": "nourl", "ext": "mp4", "vcodec": "avc1", "height": 1080},
            {"format_id": "hls", "ext": "mp4", "protocol": "m3u8",
             "vcodec": "avc1", "acodec": "none", "height": 720, "fps": 30,
             "url": "https://example.invalid/hls"},
        ],
    }
    videos, audios = engine._build_options(data)
    assert [v.title for v in videos] == ["720p"]
    assert videos[0].selector == "hls"
    assert audios == []  # no audio-only stream was offered


def test_build_options_without_formats_returns_audio_only_nothing():
    videos, audios = engine._build_options({"duration": 10, "formats": []})
    assert videos == [] and audios == []


def test_build_options_progressive_fallback():
    data = {
        "duration": 100,
        "formats": [
            {"format_id": "18", "ext": "mp4", "vcodec": "avc1.42001E", "acodec": "mp4a.40.2",
             "height": 360, "fps": 30, "tbr": 500, "url": "https://example.invalid/18"},
            {"format_id": "140", "ext": "m4a", "vcodec": "none", "acodec": "mp4a.40.2",
             "abr": 129, "filesize": 1_600_000, "url": "https://example.invalid/140"},
        ],
    }
    videos, audios = engine._build_options(data)
    assert len(videos) == 1
    assert videos[0].title == "360p"
    assert videos[0].selector == "18"
    assert videos[0].audio_id is None
    assert [a.title for a in audios] == [
        "MP3 · 320 kbps", "MP3 · 192 kbps", "MP3 · 128 kbps", "M4A · AAC", "WAV · Lossless",
    ]


def test_merged_ext_rules():
    assert engine._merged_ext("mp4", "m4a") == "mp4"
    assert engine._merged_ext("webm", "webm") == "webm"
    assert engine._merged_ext("mp4", "webm") == "mkv"
