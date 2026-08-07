"""Ace Studio design system: tokens + a dark and a light "sunset" palette + QSS.

Token + primitive discipline: every colour, radius, and space comes from here, so
the whole app is restyled by editing this one file and nothing drifts. The look is
deliberately warm — plum-charcoal surfaces, a coral->amber accent — to set it
apart from HARMAN's cool blue.
"""

from . import config

# Spacing scale (px) and radii — the only values widgets should use.
SPACE = {"xs": 4, "sm": 8, "md": 12, "lg": 16, "xl": 24, "xxl": 32}
RADIUS = {"sm": 8, "md": 12, "lg": 16, "pill": 999}

# Type scale: named roles as (pt-delta-from-base, weight). Widgets use these
# instead of raw font sizes.
TYPE = {
    "display": (13, 700), "title": (4, 700), "cardtitle": (1, 600),
    "body": (0, 400), "caption": (-1, 400), "meta": (-1.5, 500),
}
MONO = config.MONO_FAMILIES[0]  # primary mono family (full stack in config.MONO_CSS)
MOTION = {"fast": 120, "normal": 180, "slow": 240}  # ms

THEMES = {
    "dark": {
        "bg":         "#151119",   # deep plum-charcoal
        "sidebar":    "#1B1622",
        "panel":      "#221B2B",
        "panel_alt":  "#2C2337",
        "border":     "#372B45",
        "text":       "#F1EAF4",
        "text_dim":   "#A498B0",
        "accent":     "#FF7A59",   # coral (primary)
        "accent_2":   "#FFB454",   # amber (rare secondary only)
        "accent_hi":  "#FF6A45",   # coral hover/pressed
        "on_accent":  "#1A0E0A",
        "user_bubble":"#33263F",
        "gauge_safe": "#5BD6A0",   # 0-50%  (mint)
        "gauge_warn": "#FFB454",   # 51-85% (amber)
        "gauge_hot":  "#FF6B6B",   # 85-99% (red)
        "track":      "#372B45",
    },
    "light": {
        "bg":         "#FBF7F2",   # warm cream
        "sidebar":    "#FFFFFF",
        "panel":      "#FFFFFF",
        "panel_alt":  "#F2EBE1",
        "border":     "#E6DBCC",
        "text":       "#2A2230",
        "text_dim":   "#6E6373",
        "accent":     "#E8613C",   # deeper coral for contrast on cream
        "accent_2":   "#DE9327",
        "accent_hi":  "#D8542F",
        "on_accent":  "#FFFFFF",
        "user_bubble":"#FCE7DD",
        "gauge_safe": "#2FA97B",
        "gauge_warn": "#C67E1E",
        "gauge_hot":  "#D64545",
        "track":      "#E6DBCC",
    },
}


def gauge_color(theme, fraction):
    """Band colour for the context gauge (green -> amber -> red)."""
    if fraction >= 0.85:
        return theme["gauge_hot"]
    if fraction >= 0.51:
        return theme["gauge_warn"]
    return theme["gauge_safe"]


def qss(t):
    """Build the application stylesheet from a palette."""
    fam, size = config.FONT_CSS, config.FONT_SIZE
    s = SPACE
    return f"""
* {{ font-family: {fam}; font-size: {size}pt; color: {t['text']}; }}
QWidget#Root, QMainWindow {{ background: {t['bg']}; }}

QFrame#Sidebar {{ background: {t['sidebar']}; border-right: 1px solid {t['border']}; }}
QLabel#Brand {{ font-size: {size+4}pt; font-weight: 700; letter-spacing: 0.5px; }}
QLineEdit#Search {{
    background: {t['panel']}; border: 1px solid {t['border']};
    border-radius: {RADIUS['md']}px; padding: {s['sm']}px {s['md']}px;
}}
QLineEdit#Search:focus {{ border: 1px solid {t['accent']}; }}

QListWidget#Threads {{ background: transparent; border: none; outline: none; }}
QListWidget#Threads::item {{ border-radius: {RADIUS['sm']}px; padding: {s['sm']}px {s['md']}px; margin: 1px {s['xs']}px; }}
QListWidget#Threads::item:hover {{ background: {t['panel']}; }}
QListWidget#Threads::item:selected {{ background: {t['panel_alt']}; }}

QPushButton#Account {{
    background: transparent; border: 1px solid {t['border']};
    border-radius: {RADIUS['md']}px; padding: {s['sm']}px {s['md']}px; text-align: left;
}}
QPushButton#Account:hover {{ background: {t['panel']}; }}

QFrame#TopBar {{ background: {t['bg']}; border-bottom: 1px solid {t['border']}; }}
QLabel#Title {{ color: {t['text_dim']}; }}

QLabel#GreetTitle {{ font-size: {size+13}pt; font-weight: 700; letter-spacing: 0.3px; }}
QLabel#GreetSub {{ color: {t['text_dim']}; font-size: {size+2}pt; }}

QPushButton.suggest {{
    background: {t['panel']}; border: 1px solid {t['border']};
    border-radius: {RADIUS['md']}px; text-align: left;
}}
QPushButton.suggest:hover {{ background: {t['panel_alt']}; border-color: {t['accent']}; }}
QPushButton.suggest:pressed {{ background: {t['panel_alt']}; }}
QLabel.suggestTitle {{ font-weight: 600; font-size: {size+1}pt; }}
QLabel.suggestSub {{ color: {t['text_dim']}; font-size: {size-1}pt; }}

QScrollArea#Chat, QWidget#ChatInner {{ background: {t['bg']}; border: none; }}
QLabel.bubbleUser {{ background: {t['user_bubble']}; border-radius: {RADIUS['lg']}px; padding: {s['md']}px {s['lg']}px; }}
QLabel.assistant {{ padding: {s['xs']}px 2px; }}
QTextBrowser.msg {{ background: transparent; border: none; color: {t['text']}; padding: {s['xs']}px 0; }}
QFrame.toolCard {{ background: {t['panel']}; border: 1px solid {t['border']}; border-radius: {RADIUS['md']}px; }}
QPushButton.toolHead {{ background: transparent; border: none; text-align: left; padding: 0; color: {t['accent']}; font-weight: 600; font-size: {size+1}pt; }}
QPushButton.toolHead:hover {{ color: {t['accent_2']}; }}
QLabel.toolBody {{ color: {t['text_dim']}; }}
QFrame.errorCard {{ background: {t['panel']}; border: 1px solid {t['gauge_hot']}; border-radius: {RADIUS['md']}px; }}

QFrame#PromptBox {{ background: {t['panel']}; border: 1px solid {t['border']}; border-radius: {RADIUS['lg']}px; }}
QTextEdit#Prompt {{ background: transparent; border: none; }}

QComboBox {{ background: {t['panel']}; border: 1px solid {t['border']}; border-radius: {RADIUS['sm']}px; padding: {s['xs']}px {s['sm']}px; }}
QComboBox:hover {{ background: {t['panel_alt']}; }}
QComboBox QAbstractItemView {{ background: {t['panel']}; border: 1px solid {t['border']}; selection-background-color: {t['panel_alt']}; }}
QMenu {{ background: {t['panel']}; border: 1px solid {t['border']}; }}
QMenu::item:selected {{ background: {t['panel_alt']}; }}

QPushButton.pill {{ background: {t['panel']}; border: 1px solid {t['border']}; border-radius: {RADIUS['sm']}px; padding: {s['xs']}px {s['md']}px; }}
QPushButton.pill:hover {{ background: {t['panel_alt']}; }}
QPushButton.iconbtn {{ background: transparent; border: 1px solid {t['border']}; border-radius: {RADIUS['sm']}px; padding: {s['xs']}px {s['md']}px; }}
QPushButton.iconbtn:hover {{ background: {t['panel']}; }}

QPushButton.seg {{ background: {t['panel']}; border: 1px solid {t['border']}; padding: {s['xs']}px {s['md']}px; }}
QPushButton.seg:checked {{ background: {t['accent']}; color: {t['on_accent']}; border-color: {t['accent']}; }}

QPushButton#Send {{
    background: {t['accent']}; color: {t['on_accent']}; border: none;
    border-radius: {RADIUS['sm']}px; padding: {s['sm']}px {s['lg']}px; font-weight: 700;
}}
QPushButton#Send:hover {{ background: {t['accent_hi']}; }}
QPushButton#Send:disabled {{ background: {t['border']}; color: {t['text_dim']}; }}
/* Press feedback (part of the motion vocabulary) */
QPushButton.pill:pressed, QPushButton.iconbtn:pressed {{ background: {t['panel_alt']}; }}
QPushButton.seg:pressed {{ background: {t['accent_hi']}; color: {t['on_accent']}; }}
QPushButton#Send:pressed {{ background: {t['accent_hi']}; }}

/* Focus: a single visible accent ring on every interactive control */
QLineEdit:focus, QTextEdit:focus, QComboBox:focus,
QPushButton.pill:focus, QPushButton.iconbtn:focus, QPushButton.seg:focus,
QPushButton#Send:focus, QPushButton#Account:focus {{ border: 1px solid {t['accent']}; }}
QListWidget#Threads:focus {{ outline: none; }}
QFrame.errorCard {{ background: {t['panel']}; border: 1px solid {t['gauge_hot']}; border-radius: {RADIUS['md']}px; }}
QLabel.mono {{ font-family: {config.MONO_CSS}; color: {t['text_dim']}; }}
QPushButton#Stop {{ background: {t['panel']}; border: 1px solid {t['gauge_hot']}; color: {t['gauge_hot']}; border-radius: {RADIUS['sm']}px; padding: {s['xs']}px {s['md']}px; }}

QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {t['border']}; border-radius: 5px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QToolTip {{ background: {t['panel']}; color: {t['text']}; border: 1px solid {t['border']}; }}
"""
