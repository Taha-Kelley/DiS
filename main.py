"""Entry point for DiS."""

from __future__ import annotations

import os
import sys
import traceback


def _set_windows_app_id() -> None:
    if os.name != "nt":
        return
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("DiS.Downloader.1")
    except Exception:
        pass


def _run_script_hook() -> int | None:
    """Developer/QA hook: run a local Python script inside the DiS process.

    Only active when the DIS_SCRIPT environment variable points to a file.
    Lets automated checks drive the real engine or UI of a frozen build.
    """
    path = os.environ.get("DIS_SCRIPT")
    if not path:
        return None
    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            code = compile(f.read(), path, "exec")
        ns = {"__name__": "__main__", "__file__": path}
        exec(code, ns)
        return 0
    except SystemExit as exc:
        return int(exc.code or 0)
    except Exception:
        try:
            log = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "DiS", "script_error.log")
            os.makedirs(os.path.dirname(log), exist_ok=True)
            with open(log, "a", encoding="utf-8") as f:
                f.write(traceback.format_exc() + "\n")
        except Exception:
            pass
        return 1


def main() -> int:
    _set_windows_app_id()
    rc = _run_script_hook()
    if rc is not None:
        return rc
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QFont, QFontDatabase
    from PySide6.QtWidgets import QApplication

    from dis_app import __version__, icons, theme
    from dis_app.app import DiSApp

    QApplication.setApplicationName("DiS")
    QApplication.setApplicationVersion(__version__)
    QApplication.setOrganizationName("DiS")
    # High-DPI friendly rendering; Fusion is the base style shadcn-like QSS is tuned for.
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    theme.ensure_fonts()
    app.setFont(theme.app_font())
    app.setWindowIcon(icons.app_icon())

    def _hook(exc_type, exc, tb):
        text = "".join(traceback.format_exception(exc_type, exc, tb))
        try:
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.critical(None, "DiS", "An unexpected error occurred:\n\n" + str(exc))
        except Exception:
            pass
        try:
            log = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "DiS", "error.log")
            os.makedirs(os.path.dirname(log), exist_ok=True)
            with open(log, "a", encoding="utf-8") as f:
                f.write(text + "\n")
        except Exception:
            pass

    sys.excepthook = _hook

    win = DiSApp()
    win.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
