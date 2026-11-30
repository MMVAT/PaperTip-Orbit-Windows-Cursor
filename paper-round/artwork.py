"""Editable 32-unit drawings for the Paper Round Windows cursor family."""

from dataclasses import dataclass
from math import cos, radians, sin


PAPER = "#FAFAF5"
GRAPHITE = "#303637"


def silhouette(path, weight=1.7):
    return (f'<path d="{path}" fill="{PAPER}" stroke="{GRAPHITE}" '
            f'stroke-width="{weight}" stroke-linejoin="round" stroke-linecap="round"/>')


def stroke(path, outer=3.55, inner=1.6):
    return "".join(
        f'<path d="{path}" fill="none" stroke="{color}" stroke-width="{width}" '
        'stroke-linejoin="round" stroke-linecap="round"/>'
        for color, width in ((GRAPHITE, outer), (PAPER, inner))
    )


def disk(x, y, radius, edge=0):
    return (f'<circle cx="{x}" cy="{y}" r="{radius}" fill="{PAPER if edge else GRAPHITE}" '
            f'stroke="{GRAPHITE}" stroke-width="{edge}"/>')


def turn(drawing, angle):
    return f'<g transform="rotate({angle} 16 16)">{drawing}</g>'


def arc(x, y, radius):
    start, stop = radians(-52), radians(232)
    return (f'M{x + radius * cos(start):.5f} {y + radius * sin(start):.5f} '
            f'A{radius} {radius} 0 1 1 {x + radius * cos(stop):.5f} {y + radius * sin(stop):.5f}')


# The concave lower edge connects two round shoulders. The nose stays fixed in
# all four pointer-plus-symbol states so a change of role cannot move the tip.
POINTER_OUTLINE = """
    M5.36 3.28 L15.72 13.72
    C16.42 14.44 16.68 15.17 16.43 15.95
    C16.17 16.76 15.47 17.10 14.59 17.20
    C10.84 17.54 8.45 18.78 5.61 21.42
    C4.24 22.73 2.09 22.00 2.09 20.14
    V4.90 C2.09 2.84 3.92 1.91 5.36 3.28 Z
"""
POINTER = (
    f'<path d="{POINTER_OUTLINE}" transform="translate(.55 .75)" fill="{GRAPHITE}" '
    f'stroke="{GRAPHITE}" stroke-width="2.25" stroke-linejoin="round" opacity=".12"/>'
    + silhouette(POINTER_OUTLINE, 1.58)
)


def with_badge(badge):
    return POINTER + f'<g transform="translate(22.2 20.9) scale(.80) translate(-24 -24)">{badge}</g>'

HAND = silhouette("""
    M11.05 17.13 V6.13 C11.05 3.03 15.48 3.03 15.48 6.13 V12.76
    C15.5 9.87 19.63 9.87 19.66 12.8 V13.89
    C19.74 11.16 23.62 11.22 23.68 14.02 V15.12
    C23.87 12.70 27.45 12.77 27.45 15.53 V19.33
    C27.45 22.47 25.93 24.94 24.56 26.88
    Q24.16 27.49 24.14 28.15 Q24.11 28.80 23.42 28.80
    H13.99 Q13.3 28.80 13.16 28.12 Q13.00 27.27 12.42 26.57
    L5.01 17.98 C3.27 15.86 5.76 13.27 7.87 14.82 Z
""", 1.62)

TEXT = silhouette("""
    M11.0 4.4 H13.27 Q15.0 4.4 16 5.72 Q17 4.4 18.73 4.4 H21 V6.39
    H18.85 Q17.13 6.39 17.13 8.16 V23.84 Q17.13 25.61 18.85 25.61
    H21 V27.6 H18.73 Q17 27.6 16 26.28 Q15 27.6 13.27 27.6 H11
    V25.61 H13.15 Q14.87 25.61 14.87 23.84 V8.16 Q14.87 6.39 13.15 6.39 H11 Z
""", 1.15)

RESIZE = silhouette("""
    M16 3.2 L21.1 9.30 Q21.47 9.78 20.86 9.78 H17.50 V22.22 H20.86
    Q21.47 22.22 21.1 22.70 L16 28.8 L10.9 22.70 Q10.53 22.22 11.14 22.22
    H14.50 V9.78 H11.14 Q10.53 9.78 10.9 9.30 Z
""", 1.56)

MOVE = silhouette("""
    M16 2.85 L20.28 8.10 H17.43 V14.57 H23.90 V11.72 L29.15 16
    L23.90 20.28 V17.43 H17.43 V23.90 H20.28 L16 29.15
    L11.72 23.90 H14.57 V17.43 H8.10 V20.28 L2.85 16
    L8.10 11.72 V14.57 H14.57 V8.10 H11.72 Z
""", 1.52)

ALTERNATE = silhouette("""
    M16 3.35 L24.43 13.07 Q25.07 13.91 24.02 13.78 L18.16 12.97
    V26.08 Q18.16 27.12 17.12 27.12 H14.88 Q13.84 27.12 13.84 26.08
    V12.97 L7.98 13.78 Q6.93 13.91 7.57 13.07 Z
""", 1.65)

PEN = silhouette("""
    M4.05 27.92 L5.80 20.64 L20.89 5.55 Q22.43 4.02 23.96 5.55
    L26.35 7.94 Q27.89 9.47 26.35 11.01 L11.26 26.10 Z
""", 1.66) + f'<path d="M5.80 20.64 L11.26 26.10" fill="none" stroke="{GRAPHITE}" stroke-width="1.35"/>'

HELP = stroke("M20.92 21.52 C21.16 17.92 27.42 17.85 27.54 21.30 C27.57 23.49 24.28 23.72 24.28 26.12",
              3.12, 1.34) + disk(24.28, 29.18, 1.05, 1.1)
LOCATION = silhouette("""
    M24.05 28.63 C23.43 27.84 19.63 24.06 19.63 21.68
    C19.63 16.34 28.47 16.34 28.47 21.68 C28.47 24.06 24.67 27.84 24.05 28.63 Z
""", 1.48) + disk(24.05, 21.41, 1.3)
PERSON = silhouette("""
    M19.39 28.14 V27.14 C19.39 22.61 28.95 22.61 28.95 27.14 V28.14
    Q28.95 28.72 28.37 28.72 H19.97 Q19.39 28.72 19.39 28.14 Z
""", 1.42) + disk(24.17, 20.39, 2.42, 1.44)
WAIT = stroke(arc(16, 16, 8.55), 4.05, 1.88)
BUSY_BADGE = stroke(arc(24.13, 24.10, 3.91), 3.05, 1.30)
CROSS = stroke("M16 3.95 V12.55 M16 19.45 V28.05 M3.95 16 H12.55 M19.45 16 H28.05", 2.95, 1.15)
BLOCKED = stroke("M26.08 16 A10.08 10.08 0 1 1 5.92 16 A10.08 10.08 0 1 1 26.08 16 Z M8.88 8.88 L23.12 23.12", 3.92, 1.80)


@dataclass(frozen=True)
class Cursor:
    role: str
    name: str
    file: str
    hotspot: tuple[int, int]
    art: str


TIP = (3, 3)
CENTER = (16, 16)
# Windows stores this sequence as a comma-delimited cursor scheme value.
CURSORS = (
    Cursor("Arrow", "正常选择", "arrow.cur", TIP, POINTER),
    Cursor("Help", "帮助选择", "help.cur", TIP, with_badge(HELP)),
    Cursor("AppStarting", "后台运行", "working.cur", TIP, with_badge(BUSY_BADGE)),
    Cursor("Wait", "忙碌", "busy.ani", CENTER, WAIT),
    Cursor("Crosshair", "精确选择", "precision.cur", CENTER, CROSS),
    Cursor("IBeam", "文本选择", "text.cur", CENTER, TEXT),
    Cursor("NWPen", "手写", "pen.cur", (4, 27), PEN),
    Cursor("No", "不可用", "unavailable.cur", CENTER, BLOCKED),
    Cursor("SizeNS", "垂直调整大小", "resize-vertical.cur", CENTER, RESIZE),
    Cursor("SizeWE", "水平调整大小", "resize-horizontal.cur", CENTER, turn(RESIZE, 90)),
    Cursor("SizeNWSE", "西北–东南调整", "resize-nwse.cur", CENTER, turn(RESIZE, -45)),
    Cursor("SizeNESW", "东北–西南调整", "resize-nesw.cur", CENTER, turn(RESIZE, 45)),
    Cursor("SizeAll", "移动", "move.cur", CENTER, MOVE),
    Cursor("UpArrow", "候选选择", "alternate.cur", (16, 3), ALTERNATE),
    Cursor("Hand", "链接选择", "link.cur", (13, 4), HAND),
    Cursor("Pin", "位置选择", "location.cur", TIP, with_badge(LOCATION)),
    Cursor("Person", "人员选择", "person.cur", TIP, with_badge(PERSON)),
)
