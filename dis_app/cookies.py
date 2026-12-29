"""YouTube session (cookie) handling.

DiS keeps the user's own YouTube session in its private local data folder.
On first launch it can read the session that already exists on this PC
(MediaHuman's local registry entry), and it can also import a standard
Netscape cookies.txt file. Nothing is ever uploaded anywhere.
"""

from __future__ import annotations

import email.utils
import re
import struct
import time
from pathlib import Path
from typing import Optional

from . import paths

LEGACY_KEY = r"Software\MediaHuman\YouTube Downloader\youtubeAuth"
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")


def _parse_legacy_cookie_blob(blob: bytes) -> list[str]:
    """Extract the Set-Cookie style strings from MediaHuman's Qt-serialized list."""
    records: list[str] = []
    if not blob or len(blob) < 20:
        return records
    n = len(blob)

    def looks_valid(at: int):
        if at + 2 > n:
            return None
        ln = struct.unpack_from("<H", blob, at)[0]
        if not (16 <= ln <= 4096):
            return None
        end = at + 2 + 2 * ln
        if end > n:
            return None
        try:
            s = blob[at + 2:end].decode("utf-16le")
        except Exception:
            return None
        if "=" not in s or "domain=" not in s or "path=" not in s or ";" not in s:
            return None
        if any(ord(c) < 32 for c in s):
            return None
        return ln, s

    # Find the first record (the Qt QVariant header precedes the data).
    pos = None
    for p in range(0, min(n - 2, 512), 2):
        if looks_valid(p):
            pos = p
            break
    if pos is None:
        return records

    guard = 0
    while pos is not None and pos + 2 <= n and guard < 2000:
        guard += 1
        hit = looks_valid(pos)
        if hit:
            records.append(hit[1])
            pos = pos + 2 + 2 * hit[0] + 6
            continue
        # Sometimes the tail is truncated by a few bytes, or padding differs:
        # scan a short distance forward for the next plausible record.
        nxt = None
        for off in range(2, 48, 2):
            if looks_valid(pos + off):
                nxt = pos + off
                break
        if nxt is None:
            break
        pos = nxt
    return records


def _record_to_netscape(rec: str, now: float) -> Optional[str]:
    parts = [p.strip() for p in rec.split(";") if p.strip()]
    if not parts or "=" not in parts[0]:
        return None
    name, value = parts[0].split("=", 1)
    name = name.strip()
    if not name:
        return None
    attrs: dict = {}
    for p in parts[1:]:
        if "=" in p:
            k, v = p.split("=", 1)
            attrs[k.strip().lower()] = v.strip()
        else:
            attrs[p.lower()] = True
    domain = str(attrs.get("domain") or "").strip()
    if not domain:
        return None
    path = str(attrs.get("path") or "/").strip() or "/"
    exp_raw = attrs.get("expires")
    ts = int(now + 365 * 86400)
    if isinstance(exp_raw, str) and exp_raw:
        try:
            dt = email.utils.parsedate_to_datetime(exp_raw)
            if dt is not None:
                ts = int(dt.timestamp())
        except Exception:
            pass
    if ts < now + 30:
        return None
    secure = "TRUE" if "secure" in attrs else "FALSE"
    http_only = "httponly" in attrs
    prefix = "#HttpOnly_" if http_only else ""
    flag = "TRUE" if domain.startswith(".") else "FALSE"
    return f"{prefix}{domain}\t{flag}\t{path}\t{secure}\t{ts}\t{name}\t{value}"


def _extract_email(userinfo: bytes) -> str:
    if not userinfo:
        return ""
    # MediaHuman stores a Qt-serialized variant whose inner text is itself
    # UTF-16, so the decoded string can contain interleaved NUL bytes.
    for enc in ("utf-16le", "utf-8", "latin-1"):
        try:
            s = userinfo.decode(enc, errors="ignore")
        except Exception:
            continue
        for variant in (s, s.replace("\x00", "")):
            m = _EMAIL_RE.search(variant)
            if m:
                return m.group(0)
    return ""


def import_from_legacy(store) -> tuple[bool, str]:
    """Copy the session saved by the previous app on this PC into DiS.

    Read-only with respect to the legacy registry key; only DiS's own
    cookies.txt is written.
    """
    try:
        import winreg
    except Exception:
        return False, "Windows registry is not available."
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, LEGACY_KEY) as key:
            blob, _ = winreg.QueryValueEx(key, "cookies")
            try:
                userinfo, _ = winreg.QueryValueEx(key, "userInfo")
            except FileNotFoundError:
                userinfo = b""
    except FileNotFoundError:
        return False, "No saved session was found on this PC."
    except OSError as exc:
        return False, f"Could not read the saved session ({exc})."

    if not isinstance(blob, (bytes, bytearray)):
        return False, "The saved session has an unexpected format."
    now = time.time()
    records = _parse_legacy_cookie_blob(bytes(blob))
    lines = []
    seen = {}
    for rec in records:
        line = _record_to_netscape(rec, now)
        if not line:
            continue
        # Deduplicate by (domain, path, name); later records win.
        bare = line[len("#HttpOnly_"):] if line.startswith("#HttpOnly_") else line
        fields = bare.split("\t")
        if len(fields) < 7:
            continue
        key = (fields[0], fields[2], fields[5])
        seen[key] = line
    lines = list(seen.values())
    if not lines:
        return False, "No valid YouTube cookies were found in the saved session."

    text = "# Netscape HTTP Cookie File\n" + "\n".join(lines) + "\n"
    paths.cookies_path().write_text(text, encoding="utf-8")
    email_addr = _extract_email(userinfo)
    store.set_account(email_addr, "local")
    return True, email_addr


def import_cookie_file(src: str, store) -> tuple[bool, str]:
    """Import a Netscape-format cookies.txt exported from a browser."""
    try:
        raw = Path(src).read_text(encoding="utf-8", errors="replace")
    except Exception as exc:
        return False, f"Could not read the file ({exc})."
    out_lines = []
    valid = 0
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        probe = line[len("#HttpOnly_"):] if line.startswith("#HttpOnly_") else line
        if probe.startswith("#"):
            continue
        fields = probe.split("\t")
        if len(fields) >= 7 and fields[0] and fields[5] and "=" in fields[5] + "=":
            out_lines.append(line)
            valid += 1
    if valid == 0:
        return False, "That file doesn't look like a Netscape cookies.txt export."
    existing = store.account_email()
    paths.cookies_path().write_text(
        "# Netscape HTTP Cookie File\n" + "\n".join(out_lines) + "\n", encoding="utf-8"
    )
    store.set_account(existing, "file")
    return True, existing


def sign_out(store) -> None:
    try:
        paths.cookies_path().unlink()
    except FileNotFoundError:
        pass
    store.clear_account()
