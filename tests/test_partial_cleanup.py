"""Cancellation clean-up helpers of DownloadWorker (no network, no threads)."""

from __future__ import annotations

import os

import pytest

from dis_app import engine


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("clip.mp4", "clip.mp4"),
        ("clip.mp4.part", "clip.mp4"),
        ("clip.mp4.part-Frag12.part", "clip.mp4"),
        ("clip.mp4.part-Frag0", "clip.mp4"),
        ("clip.mp4.ytdl", "clip.mp4"),
        ("clip.mp4.tmp", "clip.mp4"),
        ("clip.f137.mp4.part", "clip.f137.mp4"),
        ("clip [1080p60].mp4.part", "clip [1080p60].mp4"),
    ],
)
def test_strip_partial_suffix(name, expected):
    assert engine.DownloadWorker._strip_partial_suffix(name) == expected


def test_partial_files_finds_every_temp_flavour(tmp_path):
    final = tmp_path / "clip [1080p60].mp4"
    final.write_bytes(b"finished")
    partials = [
        tmp_path / "clip [1080p60].mp4.part",
        tmp_path / "clip [1080p60].mp4.part-Frag3.part",
        tmp_path / "clip [1080p60].mp4.part-Frag9",
        tmp_path / "clip [1080p60].mp4.ytdl",
        tmp_path / "clip [1080p60].f137.mp4.part",
        tmp_path / "clip [1080p60].f137.mp4",
        tmp_path / "clip [1080p60].f140.m4a",
        tmp_path / "clip [1080p60].mp4.temp",
    ]
    for p in partials:
        p.write_bytes(b"partial")
    unrelated = tmp_path / "other video.mp4"
    unrelated.write_bytes(b"keep me")
    nested = tmp_path / "subdir"
    nested.mkdir()
    (nested / "clip [1080p60].mp4.part").write_bytes(b"not in this folder")

    targets = {tmp_path: {
        "clip [1080p60].mp4", "clip [1080p60].f137.mp4", "clip [1080p60].f140.m4a",
    }}
    found = set(engine.DownloadWorker._partial_files(targets))

    assert final not in found
    assert unrelated not in found
    assert (nested / "clip [1080p60].mp4.part") not in found
    # Temp files, bare video/audio fragments and the finished-but-unmuxed
    # fragment sources are partials of this run; other files must survive.
    for expected in (
        tmp_path / "clip [1080p60].mp4.part",
        tmp_path / "clip [1080p60].mp4.part-Frag3.part",
        tmp_path / "clip [1080p60].mp4.part-Frag9",
        tmp_path / "clip [1080p60].mp4.ytdl",
        tmp_path / "clip [1080p60].f137.mp4.part",
        tmp_path / "clip [1080p60].f137.mp4",
        tmp_path / "clip [1080p60].f140.m4a",
        tmp_path / "clip [1080p60].mp4.temp",
    ):
        assert expected in found, expected


def test_remove_partials_deletes_only_partials(tmp_path):
    keep_final = tmp_path / "video.mp4"
    keep_other = tmp_path / "notes.txt"
    junk = [
        tmp_path / "video.mp4.part",
        tmp_path / "video.mp4.part-Frag2.part",
        tmp_path / "video.f137.mp4.part",
        tmp_path / "video.mp4.ytdl",
    ]
    for p in [keep_final, keep_other, *junk]:
        p.write_bytes(b"x")

    leftovers = engine.DownloadWorker._remove_partials(
        {tmp_path: {"video.mp4", "video.f137.mp4"}}
    )

    assert leftovers == []
    assert keep_final.read_bytes() == b"x"
    assert keep_other.read_bytes() == b"x"
    assert all(not p.exists() for p in junk)


def test_remove_partials_ignores_missing_folders(tmp_path):
    missing = tmp_path / "does-not-exist"
    assert engine.DownloadWorker._remove_partials({missing: {"video.mp4"}}) == []


def test_cleanup_partial_uses_seen_files(tmp_path):
    """_cleanup_partial maps yt-dlp's temp names back to finished target names."""
    worker = engine.DownloadWorker.__new__(engine.DownloadWorker)  # no QThread needed
    worker.option = engine.QualityOption(kind="video", title="1080p", sub="", ext="mp4")
    worker._seen_files = []
    final = tmp_path / "My Clip [1080p].mp4"
    final.write_bytes(b"done")
    part = tmp_path / "My Clip [1080p].mp4.part"
    part.write_bytes(b"wip")
    frag = tmp_path / "My Clip [1080p].f137.mp4.part"
    frag.write_bytes(b"wip")
    worker._seen_files = [str(part), str(frag)]

    engine.DownloadWorker._cleanup_partial(worker)

    assert final.read_bytes() == b"done"
    assert not part.exists()
    assert not frag.exists()
