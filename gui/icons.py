"""A small, consistent line-icon set (crisp SVG, tintable) — no emoji as chrome.

One visual language: 24×24 viewBox, 2px stroke, round caps/joins, currentColor.
`icon(name, color, size)` returns a QIcon tinted to `color`, so icons restyle with
the theme. `pixmap(name, color, size)` returns a QPixmap for inline use.
"""

from PySide6 import QtCore, QtGui, QtSvg

_STROKE = ('fill="none" stroke="CUR" stroke-width="2" '
           'stroke-linecap="round" stroke-linejoin="round"')

# Each entry is the inner SVG markup (paths), stroked with the shared style.
_PATHS = {
    "folder":   f'<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z" {_STROKE}/>',
    "sun":      f'<circle cx="12" cy="12" r="4" {_STROKE}/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.5 1.5M17.5 17.5L19 19M19 5l-1.5 1.5M6.5 17.5L5 19" {_STROKE}/>',
    "moon":     f'<path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z" {_STROKE}/>',
    "send":     f'<path d="M4 12l16-8-6 16-3-6-7-2z" {_STROKE}/>',
    "stop":     f'<rect x="6" y="6" width="12" height="12" rx="2" {_STROKE}/>',
    "plus":     f'<path d="M12 5v14M5 12h14" {_STROKE}/>',
    "search":   f'<circle cx="11" cy="11" r="6" {_STROKE}/><path d="M20 20l-3.5-3.5" {_STROKE}/>',
    "chev_r":   f'<path d="M9 6l6 6-6 6" {_STROKE}/>',
    "chev_d":   f'<path d="M6 9l6 6 6-6" {_STROKE}/>',
    "spark":    f'<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z" {_STROKE}/>',
    "dot":      '<circle cx="12" cy="12" r="6" fill="CUR"/>',
    "warn":     f'<path d="M12 3l9 16H3z" {_STROKE}/><path d="M12 10v4M12 17h.01" {_STROKE}/>',
    "retry":    f'<path d="M20 11a8 8 0 1 0-2 5.3M20 5v5h-5" {_STROKE}/>',
    "check":    f'<path d="M20 6L9 17l-5-5" {_STROKE}/>',
}


def _render(name, color, size):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
           f'{_PATHS[name]}</svg>').replace("CUR", color)
    renderer = QtSvg.QSvgRenderer(QtCore.QByteArray(svg.encode("utf-8")))
    pm = QtGui.QPixmap(size, size)
    pm.fill(QtCore.Qt.transparent)
    p = QtGui.QPainter(pm)
    p.setRenderHint(QtGui.QPainter.Antialiasing)
    renderer.render(p)
    p.end()
    return pm


def pixmap(name, color, size=18):
    return _render(name, color, size)


def icon(name, color, size=18):
    return QtGui.QIcon(_render(name, color, size))
