"""Ace Studio — the main window over the ace harness.

Left rail (brand, New, search, threads grouped by directory, account), a top bar
with the theme toggle, a center that greets then streams the agent's steps, and a
prompt box (directory picker, permission/auto toggle, model switcher, context
gauge, send). Every turn runs on a background worker so the window never freezes.

Lessons carried from HARMAN and baked in from the start:
- word-wrap labels enable heightForWidth (or the last line clips off-screen);
- auto-scroll sticks to the bottom via the scrollbar's rangeChanged (a timer is
  unreliable — the wrapped height isn't known yet when it fires);
- long tool output is a collapsible card, not a wall of text.
"""

import json
import os

from PySide6 import QtCore, QtGui, QtWidgets

from ace import context
from . import config, icons, store
from .theme import THEMES, SPACE, RADIUS, MOTION, gauge_color, qss
from .worker import AgentWorker

CONTENT_W = 720


def wrap_label(text, max_width):
    """A word-wrapped label that reports its true height (heightForWidth on)."""
    lbl = QtWidgets.QLabel(text)
    lbl.setWordWrap(True)
    lbl.setMaximumWidth(max_width)
    lbl.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
    sp = lbl.sizePolicy()
    sp.setHeightForWidth(True)
    sp.setVerticalPolicy(QtWidgets.QSizePolicy.Minimum)
    lbl.setSizePolicy(sp)
    return lbl


class MarkdownView(QtWidgets.QTextBrowser):
    """Renders assistant markdown (tables, code, bold, lists) and auto-sizes to it.

    A read-only browser rather than a QLabel, because QLabel does not render
    GitHub tables or fenced code blocks. Height is fixed to the document's height
    so it flows inline in the chat; a too-wide table scrolls inside the bubble.
    """

    def __init__(self, text, max_width):
        super().__init__()
        self.setProperty("class", "msg")
        self.setOpenExternalLinks(True)
        self.setFrameShape(QtWidgets.QFrame.NoFrame)
        self.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAsNeeded)
        self.setMaximumWidth(max_width)
        self._maxw = max_width
        self.setMarkdown(text)
        self._fit()

    def _fit(self):
        w = self.viewport().width() or self._maxw
        self.document().setTextWidth(w)
        self.setFixedHeight(int(self.document().size().height()) + 8)

    def set_text_live(self, text):
        """Re-render markdown in place as it streams (no end-of-turn snap)."""
        self.setMarkdown(text)
        self._fit()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._fit()


class ContextGauge(QtWidgets.QWidget):
    """A donut showing how full the model's context is, band-coloured."""

    def __init__(self):
        super().__init__()
        self._frac = 0.0
        self._pal = THEMES["dark"]
        self.setFixedSize(26, 26)
        self.setToolTip("Context used")

    def set_theme(self, pal):
        self._pal = pal
        self.update()

    def _get_frac(self):
        return self._frac

    def _set_frac(self, v):
        self._frac = v
        self.update()

    frac = QtCore.Property(float, _get_frac, _set_frac)

    def set_fraction(self, f):
        target = max(0.0, min(1.0, f))
        self.setToolTip(f"Context used: {int(target * 100)}%")
        self._anim = QtCore.QPropertyAnimation(self, b"frac")
        self._anim.setDuration(MOTION["slow"])
        self._anim.setStartValue(self._frac)
        self._anim.setEndValue(target)
        self._anim.setEasingCurve(QtCore.QEasingCurve.OutCubic)
        self._anim.start()

    def paintEvent(self, _e):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        rect = QtCore.QRectF(3, 3, self.width() - 6, self.height() - 6)
        pen = QtGui.QPen(QtGui.QColor(self._pal["track"]), 4)
        pen.setCapStyle(QtCore.Qt.FlatCap)
        p.setPen(pen)
        p.drawEllipse(rect)
        pen = QtGui.QPen(QtGui.QColor(gauge_color(self._pal, self._frac)), 4)
        pen.setCapStyle(QtCore.Qt.RoundCap)
        p.setPen(pen)
        p.drawArc(rect, 90 * 16, int(-self._frac * 360 * 16))
        p.end()


class ToolCard(QtWidgets.QFrame):
    """A collapsible tool step: clickable header + foldable result body."""

    def __init__(self, title, accent):
        super().__init__()
        self.setProperty("class", "toolCard")
        self.setMaximumWidth(CONTENT_W)
        self._title = title
        self._accent = accent
        v = QtWidgets.QVBoxLayout(self)
        v.setContentsMargins(SPACE["md"], SPACE["sm"], SPACE["md"], SPACE["sm"])
        v.setSpacing(SPACE["xs"])
        self.head = QtWidgets.QPushButton(title)
        self.head.setProperty("class", "toolHead")
        self.head.setCursor(QtCore.Qt.PointingHandCursor)
        self.head.setIcon(icons.icon("chev_r", accent, 14))
        self.head.clicked.connect(self._toggle)
        v.addWidget(self.head)
        self.body = wrap_label("", CONTENT_W - 28)
        self.body.setProperty("class", "mono")
        mono = QtGui.QFont()
        mono.setFamilies(config.MONO_FAMILIES)
        mono.setPointSize(config.FONT_SIZE - 1)
        self.body.setFont(mono)
        self.body.hide()
        v.addWidget(self.body)

    def _toggle(self):
        show = not self.body.isVisible()
        self.body.setVisible(show)
        if show:  # fade the body in — consistent with the app's reveal motion
            eff = QtWidgets.QGraphicsOpacityEffect(self.body)
            self.body.setGraphicsEffect(eff)
            self._anim = QtCore.QPropertyAnimation(eff, b"opacity")
            self._anim.setDuration(MOTION["fast"])
            self._anim.setStartValue(0.0)
            self._anim.setEndValue(1.0)
            self._anim.finished.connect(lambda: self.body.setGraphicsEffect(None))
            self._anim.start()
        self._retitle()

    def _retitle(self, hint=""):
        shown = self.body.isVisible()
        self.head.setIcon(icons.icon("chev_d" if shown else "chev_r", self._accent, 14))
        self.head.setText(self._title + hint)

    def set_result(self, text):
        text = text if len(text) <= 6000 else text[:6000] + " …"
        self.body.setText(text)
        expand = len(text) <= 200 and text.count("\n") <= 2
        self.body.setVisible(expand)
        self._retitle("" if expand else f"  ({len(text)} chars)")


class SuggestionCard(QtWidgets.QFrame):
    """A clickable starter-prompt card. A QFrame (not a QPushButton) so its height
    tracks the two-line layout — a button ignores an internal layout's size hint
    and squeezes the labels onto one clipped row."""

    clicked = QtCore.Signal()

    WIDTH = 460

    def __init__(self, title, preview):
        super().__init__()
        self.setProperty("class", "suggest")
        self.setCursor(QtCore.Qt.PointingHandCursor)
        self.setAttribute(QtCore.Qt.WA_Hover, True)   # so :hover repaints the frame
        self.setFixedWidth(self.WIDTH)
        # Report heightForWidth so the parent reserves room for the wrapped preview
        # (without this the card sizes to a single line and clips the 2nd row).
        sp = self.sizePolicy()
        sp.setHeightForWidth(True)
        sp.setVerticalPolicy(QtWidgets.QSizePolicy.Minimum)
        self.setSizePolicy(sp)
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(SPACE["md"], SPACE["sm"], SPACE["md"], SPACE["sm"])
        lay.setSpacing(2)
        t = QtWidgets.QLabel(title)
        t.setProperty("class", "suggestTitle")
        # wrap_label enables heightForWidth so the 2nd line isn't clipped.
        s = wrap_label(preview, self.WIDTH - 2 * SPACE["md"])
        s.setProperty("class", "suggestSub")
        s.setTextInteractionFlags(QtCore.Qt.NoTextInteraction)  # clicks reach the card
        lay.addWidget(t)
        lay.addWidget(s)

    def showEvent(self, e):
        # Fix the card's height to fit the wrapped preview once real (stylesheet)
        # fonts are resolved. The parent centers each card with an alignment flag,
        # and box layouts give aligned items their single-line sizeHint — so the
        # card must claim its own two-line height rather than rely on the parent.
        super().showEvent(e)
        self.setFixedHeight(self.heightForWidth(self.WIDTH))

    def mouseReleaseEvent(self, e):
        if e.button() == QtCore.Qt.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()
        super().mouseReleaseEvent(e)


class MainWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        store.init_db()
        self.settings = self._load_settings()
        self.theme_name = self.settings.get("theme", "dark")
        self.model = self.settings.get("model", config.DEFAULT_MODEL)
        self.workdir = self.settings.get(
            "workdir", os.path.join(os.path.expanduser("~"), "AceStudio-workspace"))
        os.makedirs(self.workdir, exist_ok=True)
        self.ask_permission = self.settings.get("ask_permission", True)

        self.thread_id = None
        self.messages = []
        self.worker = None
        self._pending = []
        self._stick = True
        self._stream_view = None
        self._stream_text = ""
        self._last_task = None
        self._anims = []
        self._stream_timer = QtCore.QTimer(self)
        self._stream_timer.setSingleShot(True)
        self._stream_timer.setInterval(60)
        self._stream_timer.timeout.connect(self._flush_stream)

        self.setWindowTitle(config.BRAND)
        self.resize(1180, 800)
        self._apply_app_font()
        self._build_ui()
        self.apply_theme()
        self.refresh_threads()
        self._show_greeting()

    def _apply_app_font(self):
        """Install the crafted UI font stack app-wide (menus, native widgets too).

        QFont resolves setFamilies in order, so the first installed face wins and
        the rest are graceful fallbacks. Antialias + kerning are what make a UI
        face read as 'designed' rather than default.
        """
        app = QtWidgets.QApplication.instance()
        if app is None:
            return
        f = QtGui.QFont()
        f.setFamilies(config.UI_FAMILIES)
        f.setPointSize(config.FONT_SIZE)
        f.setStyleStrategy(QtGui.QFont.PreferAntialias)
        f.setKerning(True)
        app.setFont(f)

    # ---------- settings ----------
    def _load_settings(self):
        try:
            with open(config.SETTINGS_PATH, encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}

    def _save_settings(self):
        os.makedirs(config.DATA_DIR, exist_ok=True)
        self.settings.update({"theme": self.theme_name, "model": self.model,
                              "workdir": self.workdir, "ask_permission": self.ask_permission})
        with open(config.SETTINGS_PATH, "w", encoding="utf-8") as f:
            json.dump(self.settings, f, indent=2)

    # ---------- UI ----------
    def _build_ui(self):
        root = QtWidgets.QWidget(objectName="Root")
        self.setCentralWidget(root)
        outer = QtWidgets.QHBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(self._sidebar())
        right = QtWidgets.QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(0)
        right.addWidget(self._topbar())
        right.addWidget(self._center(), 1)
        right.addWidget(self._prompt())
        box = QtWidgets.QWidget()
        box.setLayout(right)
        outer.addWidget(box, 1)

    def _sidebar(self):
        bar = QtWidgets.QFrame(objectName="Sidebar")
        bar.setFixedWidth(292)
        v = QtWidgets.QVBoxLayout(bar)
        v.setContentsMargins(SPACE["md"], SPACE["md"], SPACE["md"], SPACE["md"])
        v.setSpacing(SPACE["sm"])
        top = QtWidgets.QHBoxLayout()
        brand = QtWidgets.QLabel(config.BRAND, objectName="Brand")
        self.new_btn = QtWidgets.QPushButton(" New")
        self.new_btn.setProperty("class", "pill")
        self.new_btn.clicked.connect(self.new_chat)
        top.addWidget(brand)
        top.addStretch(1)
        top.addWidget(self.new_btn)
        v.addLayout(top)
        self.search = QtWidgets.QLineEdit(objectName="Search")
        self.search.setPlaceholderText("Search threads and messages…")
        self.search.textChanged.connect(self.refresh_threads)
        v.addWidget(self.search)
        self.threads = QtWidgets.QListWidget(objectName="Threads")
        self.threads.itemClicked.connect(self._pick_thread)
        v.addWidget(self.threads, 1)
        self.account = QtWidgets.QPushButton("  " + self._account())
        self.account.setObjectName("Account")
        self.account.clicked.connect(self._account_menu)
        v.addWidget(self.account)
        return bar

    def _topbar(self):
        bar = QtWidgets.QFrame(objectName="TopBar")
        bar.setFixedHeight(46)
        h = QtWidgets.QHBoxLayout(bar)
        h.setContentsMargins(SPACE["lg"], SPACE["sm"], SPACE["lg"], SPACE["sm"])
        self.title = QtWidgets.QLabel("", objectName="Title")
        h.addWidget(self.title)
        h.addStretch(1)
        self.theme_btn = QtWidgets.QPushButton()
        self.theme_btn.setProperty("class", "iconbtn")
        self.theme_btn.clicked.connect(self.toggle_theme)
        h.addWidget(self.theme_btn)
        return bar

    def _center(self):
        self.stack = QtWidgets.QStackedWidget()
        greet = QtWidgets.QWidget()
        gv = QtWidgets.QVBoxLayout(greet)
        gv.setContentsMargins(SPACE["xl"], SPACE["xl"], SPACE["xl"], SPACE["xl"])
        gv.addStretch(3)
        t = QtWidgets.QLabel(config.GREETING_TITLE, objectName="GreetTitle")
        t.setAlignment(QtCore.Qt.AlignCenter)
        s = QtWidgets.QLabel(config.GREETING_SUB, objectName="GreetSub")
        s.setAlignment(QtCore.Qt.AlignCenter)
        gv.addWidget(t)
        gv.addWidget(s)
        gv.addSpacing(SPACE["xl"])
        # Starter prompts: click to load one into the composer (teaches by example).
        for item in config.SUGGESTIONS:
            gv.addWidget(self._suggestion_card(item), 0, QtCore.Qt.AlignHCenter)
        # A 'Continue' row, populated from the most recent thread in _show_greeting.
        self.resume_row = QtWidgets.QWidget()
        rr = QtWidgets.QHBoxLayout(self.resume_row)
        rr.setContentsMargins(0, SPACE["sm"], 0, 0)
        rr.setAlignment(QtCore.Qt.AlignHCenter)
        gv.addWidget(self.resume_row, 0, QtCore.Qt.AlignHCenter)
        gv.addStretch(4)
        self.stack.addWidget(greet)
        self.chat = QtWidgets.QScrollArea(objectName="Chat")
        self.chat.setWidgetResizable(True)
        self.chat.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        inner = QtWidgets.QWidget(objectName="ChatInner")
        self.chat_layout = QtWidgets.QVBoxLayout(inner)
        self.chat_layout.setContentsMargins(SPACE["xl"], SPACE["lg"], SPACE["xl"], SPACE["xl"])
        self.chat_layout.setSpacing(SPACE["md"])
        self.chat_layout.addStretch(1)
        self.chat.setWidget(inner)
        sb = self.chat.verticalScrollBar()
        sb.rangeChanged.connect(lambda _mn, mx: sb.setValue(mx) if self._stick else None)
        sb.valueChanged.connect(lambda v: setattr(self, "_stick", v >= sb.maximum() - 8))
        self.stack.addWidget(self.chat)
        return self.stack

    def _prompt(self):
        wrap = QtWidgets.QWidget()
        wv = QtWidgets.QVBoxLayout(wrap)
        wv.setContentsMargins(SPACE["xl"], SPACE["sm"], SPACE["xl"], SPACE["lg"])
        wv.setSpacing(SPACE["sm"])
        box = QtWidgets.QFrame(objectName="PromptBox")
        bv = QtWidgets.QVBoxLayout(box)
        bv.setContentsMargins(SPACE["md"], SPACE["sm"], SPACE["md"], SPACE["sm"])
        self.prompt = _PromptEdit(objectName="Prompt")
        self.prompt.setPlaceholderText("Ask Ace to build, fix, or explain…  "
                                       "(Enter to send · Shift+Enter for a new line)")
        self.prompt.submitted.connect(self.send)
        bv.addWidget(self.prompt)
        wv.addWidget(box)

        row = QtWidgets.QHBoxLayout()
        self.dir_btn = QtWidgets.QPushButton()
        self.dir_btn.setProperty("class", "pill")
        self.dir_btn.clicked.connect(self.pick_dir)
        self._refresh_dir()
        row.addWidget(self.dir_btn)
        self.perm_btn = QtWidgets.QPushButton("Ask for permission")
        self.perm_btn.setProperty("class", "seg")
        self.perm_btn.setCheckable(True)
        self.auto_btn = QtWidgets.QPushButton("Auto")
        self.auto_btn.setProperty("class", "seg")
        self.auto_btn.setCheckable(True)
        self.perm_btn.clicked.connect(lambda: self.set_mode(True))
        self.auto_btn.clicked.connect(lambda: self.set_mode(False))
        row.addWidget(self.perm_btn)
        row.addWidget(self.auto_btn)
        row.addStretch(1)
        self.model_btn = QtWidgets.QPushButton(config.model_label(self.model))
        self.model_btn.setToolTip(self.model)  # full id on hover
        self.model_btn.setProperty("class", "pill")
        self.model_btn.clicked.connect(self._model_menu)
        row.addWidget(self.model_btn)
        self.gauge = ContextGauge()
        row.addWidget(self.gauge)
        self.stop_btn = QtWidgets.QPushButton(" Stop", objectName="Stop")
        self.stop_btn.clicked.connect(self.stop)
        self.stop_btn.hide()
        row.addWidget(self.stop_btn)
        self.send_btn = QtWidgets.QPushButton("Send", objectName="Send")
        self.send_btn.clicked.connect(self.send)
        row.addWidget(self.send_btn)
        wv.addLayout(row)
        self.set_mode(self.ask_permission)
        return wrap

    # ---------- helpers ----------
    def _account(self):
        return self.settings.get("account", os.environ.get("USERNAME", "You"))

    def _refresh_dir(self):
        base = os.path.basename(self.workdir.rstrip("/\\")) or self.workdir
        self.dir_btn.setText("  " + base)
        self.dir_btn.setIcon(icons.icon("folder", THEMES[self.theme_name]["text_dim"], 16))
        self.dir_btn.setToolTip(self.workdir)

    def apply_theme(self):
        pal = THEMES[self.theme_name]
        self.setStyleSheet(qss(pal))
        self.gauge.set_theme(pal)
        self._apply_icons(pal)
        self._refresh_dir()

    def _apply_icons(self, pal):
        """Set every button's drawn icon in the current theme colour (no emoji)."""
        tx, dim, acc = pal["text"], pal["text_dim"], pal["accent"]
        dark = self.theme_name == "dark"
        self.theme_btn.setIcon(icons.icon("sun" if dark else "moon", tx, 16))
        self.theme_btn.setText("")
        self.theme_btn.setToolTip("Switch to " + ("light" if dark else "dark") + " theme")
        self.new_btn.setIcon(icons.icon("plus", tx, 15))
        self.account.setIcon(icons.icon("dot", acc, 12))
        self.send_btn.setIcon(icons.icon("send", pal["on_accent"], 16))
        self.stop_btn.setIcon(icons.icon("stop", pal["gauge_hot"], 15))
        if getattr(self, "_search_action", None):
            self.search.removeAction(self._search_action)
        self._search_action = self.search.addAction(
            icons.icon("search", dim, 16), QtWidgets.QLineEdit.LeadingPosition)

    def toggle_theme(self):
        self.theme_name = "light" if self.theme_name == "dark" else "dark"
        self.apply_theme()
        self.refresh_threads()
        self._save_settings()

    # ---------- threads ----------
    def refresh_threads(self):
        grouped = store.list_threads_grouped(self.search.text().strip())
        self.threads.clear()
        pal = THEMES[self.theme_name]
        for workdir, rows in grouped.items():
            label = (os.path.basename(workdir.rstrip("/\\")) or workdir).upper()
            head = QtWidgets.QListWidgetItem(label)
            head.setFlags(QtCore.Qt.NoItemFlags)
            f = head.font()
            f.setPointSize(config.FONT_SIZE - 2)   # metadata role
            f.setWeight(QtGui.QFont.DemiBold)
            f.setLetterSpacing(QtGui.QFont.PercentageSpacing, 108)
            head.setFont(f)
            head.setForeground(QtGui.QColor(pal["text_dim"]))
            self.threads.addItem(head)
            for r in rows:
                it = QtWidgets.QListWidgetItem("   " + r["title"])
                it.setData(QtCore.Qt.UserRole, r["id"])
                it.setToolTip(workdir)
                self.threads.addItem(it)

    def _pick_thread(self, item):
        tid = item.data(QtCore.Qt.UserRole)
        if tid is not None:
            self.load_thread(tid)

    def load_thread(self, tid):
        self.thread_id = tid
        self._clear_chat()
        self.messages = []
        for m in store.get_messages(tid):
            if m["role"] == "user":
                self.add_user(m["text"])
                self.messages.append({"role": "user", "text": m["text"]})
            elif m["role"] == "assistant":
                self.add_assistant(m["text"])
                self.messages.append({"role": "assistant", "text": m["text"], "tool_calls": []})
            elif m["role"] == "tool":
                name, _, res = m["text"].partition(": ")
                self.add_tool(name or "tool").set_result(res)
        self.stack.setCurrentIndex(1)

    def new_chat(self):
        self.thread_id = None
        self.messages = []
        self._clear_chat()
        self._show_greeting()
        self.gauge.set_fraction(0.0)
        self.threads.clearSelection()

    def _suggestion_card(self, item):
        """A clickable two-line starter-prompt card."""
        preview = item["prompt"]
        preview = preview if len(preview) <= 92 else preview[:91] + "…"
        card = SuggestionCard(item["title"], preview)
        card.clicked.connect(lambda p=item["prompt"]: self._use_suggestion(p))
        return card

    def _use_suggestion(self, prompt):
        self.prompt.setPlainText(prompt)
        cur = self.prompt.textCursor()
        cur.movePosition(QtGui.QTextCursor.End)
        self.prompt.setTextCursor(cur)
        self.prompt.setFocus()

    def _show_greeting(self):
        self.stack.setCurrentIndex(0)
        self.title.setText("")
        # Rebuild the 'Continue' row from the latest thread (may have changed).
        rr = self.resume_row.layout()
        while rr.count():
            w = rr.takeAt(0).widget()
            if w:
                w.deleteLater()
        recent = store.recent_threads(1)
        if recent:
            th = recent[0]
            btn = QtWidgets.QPushButton("  Continue “%s”" % th["title"])
            btn.setProperty("class", "pill")
            btn.setCursor(QtCore.Qt.PointingHandCursor)
            btn.setIcon(icons.icon("spark", THEMES[self.theme_name]["accent"], 14))
            btn.clicked.connect(lambda _=False, tid=th["id"]: self.load_thread(tid))
            rr.addWidget(btn)
        self.resume_row.setVisible(bool(recent))

    # ---------- chat rendering ----------
    def _clear_chat(self):
        while self.chat_layout.count() > 1:
            w = self.chat_layout.takeAt(0).widget()
            if w:
                w.deleteLater()

    def _append(self, w):
        self._stick = True
        self.chat_layout.insertWidget(self.chat_layout.count() - 1, w)
        # Subtle, consistent reveal: fade the new item in, then drop the effect.
        eff = QtWidgets.QGraphicsOpacityEffect(w)
        w.setGraphicsEffect(eff)
        anim = QtCore.QPropertyAnimation(eff, b"opacity")
        anim.setDuration(MOTION["normal"])
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QtCore.QEasingCurve.OutCubic)
        anim.finished.connect(lambda ww=w: ww.setGraphicsEffect(None))
        anim.start()
        self._anims = (self._anims + [anim])[-24:]

    def add_user(self, text):
        lbl = wrap_label(text, 520)
        lbl.setProperty("class", "bubbleUser")
        holder = QtWidgets.QWidget()
        h = QtWidgets.QHBoxLayout(holder)
        h.setContentsMargins(0, 0, 0, 0)
        h.addStretch(1)
        h.addWidget(lbl)
        self._append(holder)

    def add_assistant(self, text):
        self._append(MarkdownView(text, CONTENT_W))

    def add_tool(self, title):
        card = ToolCard(title, THEMES[self.theme_name]["accent"])
        self._append(card)
        return card

    # ---------- prompt controls ----------
    def pick_dir(self):
        d = QtWidgets.QFileDialog.getExistingDirectory(self, "Choose working directory", self.workdir)
        if d:
            self.workdir = d
            self._refresh_dir()
            self._save_settings()

    def set_mode(self, ask):
        self.ask_permission = ask
        self.perm_btn.setChecked(ask)
        self.auto_btn.setChecked(not ask)
        self._save_settings()

    def _model_menu(self):
        menu = QtWidgets.QMenu(self)
        for m in config.MODELS:
            act = menu.addAction(("●  " if m == self.model else "    ") + config.model_label(m))
            act.triggered.connect(lambda _=False, name=m: self._set_model(name))
        menu.exec(self.model_btn.mapToGlobal(QtCore.QPoint(0, -len(config.MODELS) * 28)))

    def _set_model(self, name):
        self.model = name
        self.model_btn.setText(config.model_label(name))
        self.model_btn.setToolTip(name)
        self._save_settings()

    def _account_menu(self):
        menu = QtWidgets.QMenu(self)
        menu.addAction("Signed in as " + self._account()).setEnabled(False)
        menu.addSeparator()
        menu.addAction("Rename…").triggered.connect(self._rename)
        menu.addAction("Toggle theme").triggered.connect(self.toggle_theme)
        menu.addSeparator()
        menu.addAction("Quit").triggered.connect(self.close)
        menu.exec(self.account.mapToGlobal(QtCore.QPoint(0, -120)))

    def _rename(self):
        name, ok = QtWidgets.QInputDialog.getText(self, "Name", "Display name:", text=self._account())
        if ok and name.strip():
            self.settings["account"] = name.strip()
            self.account.setText("  " + name.strip())
            self._save_settings()

    # ---------- running a turn ----------
    def send(self):
        text = self.prompt.toPlainText().strip()
        if not text or self.worker is not None:
            return
        if self.thread_id is None:
            title = (text[:40] + "…") if len(text) > 40 else text
            self.thread_id = store.create_thread(title, self.workdir)
            self.refresh_threads()
        self.stack.setCurrentIndex(1)
        self.title.setText(os.path.basename(self.workdir.rstrip("/\\")))
        self.prompt.clear()
        self.add_user(text)
        store.add_message(self.thread_id, "user", text)
        self.messages.append({"role": "user", "text": text})
        self._spawn_worker()

    def _spawn_worker(self):
        self._pending = []
        self._stream_view = None
        self._stream_text = ""
        self.send_btn.setEnabled(False)
        self.send_btn.setText("Thinking…")
        self.stop_btn.setEnabled(True)
        self.stop_btn.setText(" Stop")
        self.stop_btn.show()
        self.worker = AgentWorker(self.workdir, self.model, self.messages, self.ask_permission)
        self.worker.sig_assistant.connect(self._on_assistant)
        self.worker.sig_tool_end.connect(self._on_tool_end)
        self.worker.sig_token.connect(self._on_token)
        self.worker.sig_permission.connect(self._on_permission)
        self.worker.sig_final.connect(lambda _t: self._finish())
        self.worker.sig_error.connect(self._on_error)
        self.worker.start()

    def _on_token(self, frag):
        """Stream the reply into a live MarkdownView (renders markdown as it types)."""
        self._stream_text += frag
        if self._stream_view is None:
            self._stream_view = MarkdownView("", CONTENT_W)
            self._append(self._stream_view)
        if not self._stream_timer.isActive():
            self._stream_timer.start()          # coalesce re-renders to ~60ms
        self.send_btn.setText("Composing…")

    def _flush_stream(self):
        if self._stream_view is not None:
            self._stream_view.set_text_live(self._stream_text)

    def _finalize_stream(self, text=None):
        """Turn the streaming view into the final message in place — no snap."""
        self._stream_timer.stop()
        if self._stream_view is not None:
            final = text if text is not None else self._stream_text
            if final:
                self._stream_view.set_text_live(final)
            else:
                self._stream_view.deleteLater()  # nothing streamed (e.g. tool-only turn)
            self._stream_view = None
        self._stream_text = ""

    def _on_assistant(self, reply):
        text = reply.get("text") or ""
        if self._stream_view is not None:
            self._finalize_stream(text)
        elif text:
            self.add_assistant(text)
        if text:
            store.add_message(self.thread_id, "assistant", text)
        usage = reply.get("usage") or {}
        if usage.get("input"):
            self.gauge.set_fraction(usage["input"] / config.CONTEXT_WINDOW)
        for call in reply.get("tool_calls", []):
            self._pending.append(self.add_tool(f"{call['name']}({_short(call['args'])})"))
        if self.worker:
            self.send_btn.setText("Thinking…")

    def _on_tool_end(self, payload):
        result = str(payload["result"])
        store.add_message(self.thread_id, "tool", f"{payload['call']['name']}: {result}")
        if self._pending:
            self._pending.pop(0).set_result(result)

    def _on_permission(self, call, reason):
        box = QtWidgets.QMessageBox(self)
        box.setWindowTitle("Permission needed")
        box.setIcon(QtWidgets.QMessageBox.Question)
        box.setText(f"Ace wants to run:\n\n{call['name']}({_short(call['args'])})")
        box.setInformativeText(reason)
        box.setStandardButtons(QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No)
        box.setDefaultButton(QtWidgets.QMessageBox.No)
        allowed = box.exec() == QtWidgets.QMessageBox.Yes
        if self.worker:
            self.worker.resolve_permission(allowed)

    def stop(self):
        if self.worker:
            self.worker.cancel()
            self.stop_btn.setEnabled(False)
            self.stop_btn.setText(" Stopping…")

    def _on_error(self, msg):
        self._finalize_stream()   # keep whatever streamed so far, rendered
        hot = THEMES[self.theme_name]["gauge_hot"]
        card = QtWidgets.QFrame()
        card.setProperty("class", "errorCard")
        card.setMaximumWidth(CONTENT_W)
        cv = QtWidgets.QVBoxLayout(card)
        cv.setContentsMargins(SPACE["md"], SPACE["sm"], SPACE["md"], SPACE["sm"])
        top = QtWidgets.QHBoxLayout()
        ico = QtWidgets.QLabel()
        ico.setPixmap(icons.pixmap("warn", hot, 16))
        ico.setFixedWidth(24)
        lbl = wrap_label(_friendly_error(msg), CONTENT_W - 44)
        lbl.setToolTip(msg)  # raw error on hover
        lbl.setStyleSheet(f"color:{hot};")
        top.addWidget(ico, 0, QtCore.Qt.AlignTop)
        top.addWidget(lbl, 1)
        cv.addLayout(top)
        row = QtWidgets.QHBoxLayout()
        retry = QtWidgets.QPushButton(" Retry")
        retry.setProperty("class", "pill")
        retry.setIcon(icons.icon("retry", THEMES[self.theme_name]["accent"], 14))
        retry.clicked.connect(lambda: self._retry(card))
        row.addWidget(retry)
        row.addStretch(1)
        cv.addLayout(row)
        self._append(card)
        self._finish()

    def _retry(self, card):
        if self.worker is not None:
            return
        card.setParent(None)
        card.deleteLater()
        self._spawn_worker()  # messages already ends with the failed user turn

    def _finish(self):
        self._finalize_stream()
        self.send_btn.setEnabled(True)
        self.send_btn.setText("Send")
        self.stop_btn.hide()
        self.stop_btn.setEnabled(True)
        self.stop_btn.setText(" Stop")
        self.worker = None
        self.refresh_threads()


class _PromptEdit(QtWidgets.QTextEdit):
    """The composer: Enter sends, Shift+Enter is a newline, and it grows with the
    text from one line up to a cap, then scrolls — so it never dwarfs the chat."""

    submitted = QtCore.Signal()
    MIN_H, MAX_H = 44, 168

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarAsNeeded)
        self.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        self.setLineWrapMode(QtWidgets.QTextEdit.WidgetWidth)
        self.setFixedHeight(self.MIN_H)
        self.textChanged.connect(self._autosize)

    def _autosize(self):
        doc = self.document()
        doc.setTextWidth(self.viewport().width())
        h = int(doc.size().height()) + 2 * self.frameWidth() + 10
        self.setFixedHeight(max(self.MIN_H, min(self.MAX_H, h)))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._autosize()

    def keyPressEvent(self, e):
        if e.key() in (QtCore.Qt.Key_Return, QtCore.Qt.Key_Enter):
            mods = e.modifiers()
            if mods & QtCore.Qt.ShiftModifier:
                super().keyPressEvent(e)      # Shift+Enter -> newline
                return
            self.submitted.emit()             # Enter (or Ctrl/Cmd+Enter) -> send
            return
        super().keyPressEvent(e)


def _short(args):
    s = ", ".join(f"{k}={str(v)[:40]}" for k, v in (args or {}).items())
    return s[:90]


def _friendly_error(msg):
    """Turn a raw provider error into plain-language guidance (raw kept on hover)."""
    m = msg.lower()
    if any(s in m for s in ("getaddrinfo", "name resolution", "urlerror",
                            "temporary failure", "nodename")):
        return "Couldn't reach the model — a network/DNS problem. Check your connection and press Retry."
    if "timed out" in m or "timeout" in m:
        return "The model took too long to respond (network timeout). Press Retry."
    if any(s in m for s in ("connection reset", "connection refused",
                            "connection aborted", "ssl")):
        return "The connection dropped mid-request. Check your internet and press Retry."
    if any(s in m for s in ("429", "rate", "resource_exhausted", "quota", "credit")):
        return "Rate-limited or out of quota (the free tier is limited). Wait a moment and press Retry."
    if "http 5" in m:
        return "The model service had a temporary server error. Press Retry."
    return msg
