"""Launch Ace Studio — the desktop GUI over the ace harness.

  python run_gui.py

Loads .env.local, routes the agent through OpenRouter (Gemini is not used here),
then opens the window. Needs PySide6 (pip install PySide6) and OPENROUTER_API_KEY.
"""

import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)


def _load_env_local():
    for base in (os.getcwd(), ROOT):
        path = os.path.join(base, ".env.local")
        if not os.path.exists(path):
            continue
        for line in open(path, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def _wire_openrouter():
    """Route the harness through OpenRouter (never Gemini). Returns True if wired."""
    if os.environ.get("OPENROUTER_API_KEY"):
        from ace import provider, openrouter
        openrouter.set_key(os.environ["OPENROUTER_API_KEY"])
        provider.complete = openrouter.complete   # redirects loop + compactor + sub-agents
        return True
    return False


def main():
    _load_env_local()
    wired = _wire_openrouter()

    from PySide6 import QtWidgets, QtGui
    from gui import config
    from gui.app import MainWindow

    app = QtWidgets.QApplication(sys.argv)
    app.setApplicationName(config.BRAND)
    app.setFont(QtGui.QFont(config.FONT_FAMILY, config.FONT_SIZE))
    win = MainWindow()
    win.show()
    if not wired:
        QtWidgets.QMessageBox.warning(
            win, "No OpenRouter key",
            "OPENROUTER_API_KEY was not found in .env.local, so the agent can't run.\n"
            "Add it to .env.local and restart Ace Studio.")
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
