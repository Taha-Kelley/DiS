"""Session handling with synthetic cookie data (no real credentials)."""

from __future__ import annotations

from dis_app import cookies, paths
from dis_app.store import Store

SYNTHETIC_NETSCAPE = """# Netscape HTTP Cookie File
.youtube.com\tTRUE\t/\tTRUE\t2145916800\tSID\tfake-sid-value
.youtube.com\tTRUE\t/\tTRUE\t2145916800\tHSID\tfake-hsid-value
#HttpOnly_.youtube.com\tTRUE\t/\tTRUE\t2145916800\tLOGIN_INFO\tfake-login-info
"""


def test_record_to_netscape_formats_http_only_cookie():
    rec = ("SID=fake-value; Domain=.youtube.com; Path=/; Secure; HttpOnly; "
           "Expires=Wed, 21 Oct 2037 07:28:00 GMT")
    line = cookies._record_to_netscape(rec, now=1_700_000_000)
    assert line is not None
    parts = line.split("\t")
    assert line.startswith("#HttpOnly_.youtube.com\tTRUE\t/\tTRUE\t")
    assert parts[-2:] == ["SID", "fake-value"]
    assert int(parts[4]) == 2139722880  # 2037-10-21 07:28:00 UTC


def test_record_to_netscape_rejects_invalid_or_expired():
    assert cookies._record_to_netscape("no-equals-sign; Domain=.youtube.com", now=1_700_000_000) is None
    assert cookies._record_to_netscape("SID=abc; Path=/", now=1_700_000_000) is None  # no domain
    expired = "SID=abc; Domain=.youtube.com; Expires=Thu, 01 Jan 1970 00:00:00 GMT"
    assert cookies._record_to_netscape(expired, now=1_700_000_000) is None


def test_extract_email_from_synthetic_userinfo():
    blob = b"\x00\x00\x00\x08email=demo@example.com\x00\x00\x00\x04name=Demo"
    assert cookies._extract_email(blob) == "demo@example.com"
    assert cookies._extract_email(b"") == ""
    assert cookies._extract_email(b"no address in here") == ""


def test_import_cookie_file_accepts_netscape_export(isolated_appdata, tmp_path):
    src = tmp_path / "cookies.txt"
    src.write_text(SYNTHETIC_NETSCAPE, encoding="utf-8")
    store = Store()

    ok, email = cookies.import_cookie_file(str(src), store)

    assert ok is True
    assert email == ""
    saved = paths.cookies_path().read_text(encoding="utf-8")
    assert saved.startswith("# Netscape HTTP Cookie File")
    assert "SID\tfake-sid-value" in saved
    assert "LOGIN_INFO" in saved
    # Header plus the three cookie rows (including the #HttpOnly_ row);
    # blank lines and ordinary comments are dropped.
    rows = [ln for ln in saved.splitlines()[1:] if ln.strip()]
    assert len(rows) == 3
    assert saved.count("#HttpOnly_.youtube.com") == 1
    assert store.has_session() is True
    assert store.account["source"] == "file"


def test_import_cookie_file_keeps_existing_email(isolated_appdata, tmp_path):
    store = Store()
    store.set_account("demo@example.com", "legacy")
    src = tmp_path / "export.txt"
    src.write_text(SYNTHETIC_NETSCAPE, encoding="utf-8")

    ok, email = cookies.import_cookie_file(str(src), store)

    assert ok is True and email == "demo@example.com"
    assert store.account_email() == "demo@example.com"


def test_import_cookie_file_rejects_garbage(isolated_appdata, tmp_path):
    store = Store()
    bad = tmp_path / "bad.txt"
    bad.write_text("this is not a cookie export\njust text\n", encoding="utf-8")

    ok, message = cookies.import_cookie_file(str(bad), store)

    assert ok is False
    assert "cookies.txt" in message
    assert not paths.cookies_path().exists()
    assert store.has_session() is False


def test_sign_out_removes_cookies_and_account(isolated_appdata, tmp_path):
    store = Store()
    src = tmp_path / "cookies.txt"
    src.write_text(SYNTHETIC_NETSCAPE, encoding="utf-8")
    cookies.import_cookie_file(str(src), store)
    store.set_account("demo@example.com", "file")
    assert paths.cookies_path().exists()

    cookies.sign_out(store)

    assert not paths.cookies_path().exists()
    assert not paths.account_path().exists()
    assert Store().has_session() is False
    # Signing out twice must not raise.
    cookies.sign_out(store)
