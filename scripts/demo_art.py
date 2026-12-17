"""Line drawings for the demo town: guideline illustrations and building facades.

Run ``python scripts/render_demo_art.py`` to turn these SVGs into the PNGs that
``manage.py seed_demo`` loads. The drawings are original and generic; replace
them with your own commission's photographs and drawings.
"""

from __future__ import annotations

W, H = 480, 360
INK = "#2b3436"
GLASS = "#dbe6e9"
GROUND = 322

# ---------------------------------------------------------------------------
# primitives
# ---------------------------------------------------------------------------


def svg(body: str, w: int = W, h: int = H, bg: str = "#fffdf8") -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
        f'font-family="Helvetica, Arial, sans-serif">'
        f'<rect width="{w}" height="{h}" fill="{bg}"/>{body}</svg>'
    )


def rect(x, y, w, h, fill="none", stroke=INK, sw=1.6, rx=0, extra=""):
    return (
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" '
        f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}" {extra}/>'
    )


def line(x1, y1, x2, y2, stroke=INK, sw=1.4, extra=""):
    return f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{stroke}" stroke-width="{sw}" {extra}/>'


def path(d, fill="none", stroke=INK, sw=1.6, extra=""):
    return (
        f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" stroke-linejoin="round" {extra}/>'
    )


def text(x, y, s, size=13, fill=INK, anchor="middle", weight="normal", extra=""):
    return (
        f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" '
        f'font-weight="{weight}" {extra}>{s}</text>'
    )


def ground(y=GROUND, x1=0, x2=W):
    return line(x1, y, x2, y, sw=2.2) + "".join(
        line(x, y + 3, x - 8, y + 11, sw=0.8, stroke="#8b8f86") for x in range(int(x1) + 12, int(x2), 18)
    )


def badge(ok: bool, label: str):
    color = "#2f5d50" if ok else "#a8322a"
    mark = (
        path("M20 31 l6 6 l12 -13", stroke="#fff", sw=3.6)
        if ok
        else path("M22 22 L36 36 M36 22 L22 36", stroke="#fff", sw=3.6)
    )
    return f'<circle cx="29" cy="29" r="17" fill="{color}"/>{mark}' + text(
        54, 34, label, size=15, fill=color, anchor="start", weight="bold"
    )


def caption(s):
    return text(W / 2, H - 12, s, size=12, fill="#6f7b7c")


# ---------------------------------------------------------------------------
# building elements
# ---------------------------------------------------------------------------


def sash(x, y, w, h, cols, rows, fill=GLASS, frame="#fffdf8", sw=1.4, muntin=True, flat=False):
    out = rect(x, y, w, h, fill=frame, sw=sw)
    m = 4.5
    gx, gy, gw, gh = x + m, y + m, w - 2 * m, h - 2 * m
    out += rect(gx, gy, gw, gh, fill=fill, sw=1)
    out += line(
        gx + gw * 0.15,
        gy + gh * 0.85,
        gx + gw * 0.45,
        gy + gh * 0.2,
        stroke="#ffffff",
        sw=2.2,
        extra='opacity="0.7"',
    )
    if muntin:
        stroke = "#c6ccc9" if flat else frame
        width = 1.2 if flat else 2.6
        for c in range(1, cols):
            xx = gx + gw * c / cols
            out += line(xx, gy, xx, gy + gh, stroke=stroke, sw=width)
            if not flat:
                out += line(xx, gy, xx, gy + gh, stroke=INK, sw=0.5)
        for r in range(1, rows):
            yy = gy + gh * r / rows
            out += line(gx, yy, gx + gw, yy, stroke=stroke, sw=width)
            if not flat:
                out += line(gx, yy, gx + gw, yy, stroke=INK, sw=0.5)
    return out


def window(
    x, y, w, h, top=(1, 2), bottom=(1, 2), trim="#fffdf8", hood=True, sill=True, flat=False, arched=False
):
    """Double-hung window. ``top``/``bottom`` are (cols, rows) of lites."""
    out = ""
    c = 6
    if hood:
        if arched:
            out += path(
                f"M{x - c - 3} {y + 4} Q{x + w / 2} {y - h * 0.32} {x + w + c + 3} {y + 4}",
                sw=3.2,
                stroke=trim,
            )
            out += path(f"M{x - c - 3} {y + 4} Q{x + w / 2} {y - h * 0.32} {x + w + c + 3} {y + 4}", sw=1)
        else:
            out += rect(x - c - 3, y - c - 7, w + 2 * c + 6, 7, fill=trim)
    out += rect(x - c, y - c, w + 2 * c, h + 2 * c, fill=trim)
    half = h / 2
    out += sash(x, y, w, half + 1, *top, flat=flat)
    out += sash(x, y + half - 1, w, half + 1, *bottom, flat=flat)
    out += rect(x, y + half - 2.5, w, 5, fill=trim, sw=1)
    if sill:
        out += rect(x - c - 5, y + h + c, w + 2 * c + 10, 6, fill=trim)
    return out


def door(x, y, w, h, panels=4, fill="#6d3b2e", transom=True, flush=False, fanlight=False, trim="#fffdf8"):
    out = rect(x - 8, y - (22 if transom else 0) - 8, w + 16, h + (22 if transom else 0) + 8, fill=trim)
    if transom:
        out += sash(x, y - 22, w, 20, 3, 1)
    out += rect(x, y, w, h, fill=fill)
    if flush:
        out += line(x + w - 10, y + h * 0.5, x + w - 6, y + h * 0.5, stroke="#d9d9d9", sw=3)
        if fanlight:
            out += path(
                f"M{x + w * 0.25} {y + 34} A{w * 0.25} {w * 0.25} 0 0 1 {x + w * 0.75} {y + 34} Z",
                fill=GLASS,
                sw=1,
            )
        return out
    rows = panels // 2
    pw, ph = (w - 18) / 2, (h - 10 - 6 * rows) / rows
    for r in range(rows):
        for cidx in range(2):
            px = x + 6 + cidx * (pw + 6)
            py = y + 6 + r * (ph + 6)
            out += rect(px, py, pw, ph, fill="none", stroke="#3c1f18", sw=1.2)
            out += rect(px + 3, py + 3, pw - 6, ph - 6, fill="none", stroke="#a0675a", sw=0.8)
    out += f'<circle cx="{x + w - 9}" cy="{y + h * 0.52}" r="2.6" fill="#d8b25a"/>'
    return out


def clapboard(x, y, w, h, spacing=7, color="#e9e1cf", sw=0.6):
    out = rect(x, y, w, h, fill=color, sw=0)
    yy = y + spacing
    while yy < y + h:
        out += line(x, yy, x + w, yy, stroke="#7c7766", sw=sw)
        yy += spacing
    return out


def brick(x, y, w, h, color="#b45a42"):
    out = rect(x, y, w, h, fill=color, sw=0)
    row = 0
    yy = y + 6
    while yy < y + h:
        out += line(x, yy, x + w, yy, stroke="#e7c9b9", sw=0.7)
        offset = 0 if row % 2 else 9
        xx = x + offset
        while xx < x + w:
            out += line(xx, yy - 6, xx, yy, stroke="#e7c9b9", sw=0.6)
            xx += 18
        yy += 6
        row += 1
    return out


def shingles(points, color="#5b6466"):
    return path(points, fill=color, stroke=INK, sw=1.6)


# ---------------------------------------------------------------------------
# facades (property "photographs")
# ---------------------------------------------------------------------------


def _gable_house(
    body_color, trim, stories=2, porch=True, lites=(1, 2), roof_color="#4d5658", bays=3, width=250
):
    x0 = (W - width) / 2
    story_h = 92
    top = GROUND - stories * story_h
    out = clapboard(x0, top, width, stories * story_h, color=body_color)
    out += rect(x0, top, width, stories * story_h, sw=1.8)
    out += rect(x0 - 4, top, 8, stories * story_h, fill=trim, sw=1)
    out += rect(x0 + width - 4, top, 8, stories * story_h, fill=trim, sw=1)
    peak = top - 92
    out += path(f"M{x0 - 14} {top + 2} L{W / 2} {peak} L{x0 + width + 14} {top + 2} Z", fill=roof_color)
    out += path(f"M{x0 + 10} {top - 2} L{W / 2} {peak + 16} L{x0 + width - 10} {top - 2} Z", fill=body_color)
    out += window(W / 2 - 13, top - 52, 26, 38, (1, 1), (1, 1), trim=trim, hood=False, sill=False)
    bay_w = width / bays
    for s in range(stories):
        yy = GROUND - (s + 1) * story_h + 22
        for b in range(bays):
            cx = x0 + bay_w * (b + 0.5)
            if s == 0 and b == bays // 2:
                out += door(cx - 17, GROUND - 74, 34, 74, trim=trim)
            else:
                out += window(cx - 17, yy, 34, 56, lites, lites, trim=trim)
    if porch:
        py = GROUND - story_h + 4
        out += rect(x0 - 10, py - 10, width + 20, 12, fill=trim)
        out += path(
            f"M{x0 - 16} {py - 10} L{x0 + width + 16} {py - 10} L{x0 + width + 4} {py - 26} L{x0 - 4} {py - 26} Z",
            fill=roof_color,
        )
        for i in range(6):
            px = x0 - 4 + i * (width + 8) / 5
            out += rect(px - 4, py, 8, GROUND - py - 14, fill=trim, sw=1.2)
        out += rect(x0 - 10, GROUND - 16, width + 20, 16, fill="#d8d0bd", sw=1.2)
        rail_y = GROUND - 44
        out += line(x0 - 4, rail_y, x0 + width + 4, rail_y, sw=2)
        xx = x0
        while xx < x0 + width:
            if abs(xx - W / 2) > 24:
                out += line(xx, rail_y, xx, GROUND - 16, sw=1)
            xx += 9
    return out


def facade(style: str) -> str:
    sky = '<rect width="480" height="322" fill="#eef1ee"/>'
    trees = (
        '<circle cx="34" cy="250" r="40" fill="#b9c8a7"/><circle cx="62" cy="270" r="30" fill="#a5b892"/>'
        '<circle cx="452" cy="256" r="36" fill="#b9c8a7"/><circle cx="430" cy="276" r="26" fill="#a5b892"/>'
    )
    if style == "italianate":
        x0, width, top = 130, 220, 98
        body = brick(x0, top, width, GROUND - top, color="#a9553f")
        body += rect(x0, top, width, GROUND - top, sw=1.8)
        body += rect(x0 - 12, top - 26, width + 24, 26, fill="#efe6d2")
        for i in range(10):
            bx = x0 - 6 + i * (width + 12) / 9
            body += path(f"M{bx} {top - 26} l6 0 l-2 12 l-2 0 Z", fill="#d8ccb2", sw=1)
        for row, yy in enumerate([top + 24, top + 120]):
            for cx in (x0 + 45, x0 + 110, x0 + 175):
                if row == 1 and cx == x0 + 110:
                    body += door(cx - 19, GROUND - 82, 38, 82, trim="#efe6d2", fill="#4a2c22")
                    continue
                body += window(cx - 15, yy, 30, 72, (1, 1), (1, 1), trim="#efe6d2", arched=True)
        return svg(sky + trees + body + ground())
    if style == "queen-anne":
        out = _gable_house("#9fb5a4", "#f4ecd8", porch=True, lites=(1, 1), roof_color="#6b4b45", width=230)
        out += clapboard(318, 72, 50, 66, color="#9fb5a4") + rect(318, 72, 50, 66, sw=1.6)
        out += path("M312 76 L343 26 L374 76 Z", fill="#6b4b45")
        out += window(331, 88, 24, 36, (1, 1), (1, 1), trim="#f4ecd8", hood=False)
        return svg(sky + trees + out + ground())
    if style == "greek-revival":
        out = _gable_house("#f3efe6", "#ffffff", porch=False, lites=(3, 2), roof_color="#59615f", width=200)
        out += path("M150 133 L240 70 L330 133", sw=5, stroke="#ffffff") + path(
            "M150 133 L240 70 L330 133", sw=1.2
        )
        for px in (148, 326):
            out += rect(px - 4, 132, 10, GROUND - 132, fill="#ffffff", sw=1.2)
        return svg(sky + trees + out + ground())
    if style == "colonial-revival":
        out = _gable_house(
            "#e9dcc0", "#ffffff", porch=False, lites=(3, 2), roof_color="#3f4b52", bays=5, width=280
        )
        out += rect(216, 214, 48, 10, fill="#ffffff") + path("M210 214 L240 196 L270 214 Z", fill="#ffffff")
        for i in range(5):
            cx = 100 + 56 * (i + 0.5)
            if i != 2:
                out += rect(cx - 27, 160, 8, 56, fill="#2f4a3f", sw=1) + rect(
                    cx + 19, 160, 8, 56, fill="#2f4a3f", sw=1
                )
        return svg(sky + trees + out + ground())
    if style == "commercial":
        x0, width, top = 110, 260, 92
        body = brick(x0, top, width, GROUND - top, color="#b8664a")
        body += rect(x0, top, width, GROUND - top, sw=1.8)
        body += rect(x0 - 8, top - 18, width + 16, 18, fill="#e8dcc4")
        for cx in (x0 + 50, x0 + 130, x0 + 210):
            body += window(cx - 18, top + 22, 36, 62, (1, 1), (1, 1), trim="#e8dcc4", arched=True)
        body += rect(x0 + 6, 196, width - 12, 26, fill="#2f4a3f")
        body += text(
            W / 2, 214, "MERCANTILE", size=13, fill="#f4e7c5", weight="bold", extra='letter-spacing="3"'
        )
        body += rect(x0 + 10, 228, width - 20, GROUND - 238, fill="#e8dcc4")
        body += sash(x0 + 18, 234, 90, 70, 2, 1) + sash(x0 + width - 108, 234, 90, 70, 2, 1)
        body += door(W / 2 - 20, GROUND - 82, 40, 82, transom=False, trim="#e8dcc4", fill="#2f4a3f")
        body += rect(x0 + 10, GROUND - 12, width - 20, 12, fill="#c9bea8")
        return svg(sky + trees + body + ground())
    if style == "bungalow":
        x0, width = 110, 260
        top = GROUND - 100
        out = clapboard(x0, top, width, 100, color="#c7b48a")
        out += rect(x0, top, width, 100, sw=1.8)
        out += path(
            f"M{x0 - 30} {top + 4} L{W / 2} {top - 70} L{x0 + width + 30} {top + 4} Z", fill="#5f5a50"
        )
        out += window(W / 2 - 22, top - 44, 44, 30, (3, 1), (1, 1), trim="#f1e9d6", hood=False)
        for cx in (x0 + 52, x0 + 208):
            out += window(cx - 26, top + 22, 52, 50, (3, 1), (1, 1), trim="#f1e9d6")
        out += door(W / 2 - 17, GROUND - 74, 34, 74, transom=False, trim="#f1e9d6", fill="#7b4a2f")
        for px in (x0 + 4, x0 + width - 30):
            out += path(
                f"M{px} {GROUND} L{px + 4} {top + 10} L{px + 22} {top + 10} L{px + 26} {GROUND} Z",
                fill="#9c8f78",
            )
        return svg(sky + trees + out + ground())
    if style == "infill":
        x0, width, top = 120, 240, 140
        out = rect(x0, top, width, GROUND - top, fill="#d9d4ca")
        for i in range(4):
            out += sash(x0 + 16 + i * 56, top + 24, 44, 60, 1, 1)
        out += rect(x0 + 16, 248, 150, GROUND - 248, fill="#8a9496")
        out += door(x0 + 186, GROUND - 74, 38, 74, transom=False, flush=True, fill="#3d4648", trim="#d9d4ca")
        out += rect(x0 - 6, top - 10, width + 12, 10, fill="#6f7779")
        return svg(sky + trees + out + ground())
    if style == "ranch":
        x0, width = 80, 320
        top = GROUND - 86
        out = rect(x0, top, width, 86, fill="#e4e0d6")
        out += path(
            f"M{x0 - 16} {top + 2} L{x0 + 60} {top - 40} L{x0 + width - 60} {top - 40} L{x0 + width + 16} {top + 2} Z",
            fill="#6a6f6c",
        )
        for cx in (x0 + 50, x0 + 120):
            out += window(cx - 26, top + 20, 52, 40, (1, 1), (1, 1), trim="#ffffff", flat=True, hood=False)
        out += door(x0 + 168, GROUND - 70, 32, 70, transom=False, flush=True, fill="#7d5a40", trim="#ffffff")
        out += rect(x0 + 220, top + 14, 90, 72, fill="#f3f1ec") + "".join(
            line(x0 + 220, top + 14 + k * 14, x0 + 310, top + 14 + k * 14, sw=0.8) for k in range(1, 5)
        )
        return svg(sky + trees + out + ground())
    raise ValueError(style)


FACADES = [
    "italianate",
    "queen-anne",
    "greek-revival",
    "colonial-revival",
    "commercial",
    "bungalow",
    "infill",
    "ranch",
]


# ---------------------------------------------------------------------------
# guideline figures
# ---------------------------------------------------------------------------


def _wall(x=60, y=60, w=360, h=262, color="#e9e1cf"):
    return clapboard(x, y, w, h, color=color) + rect(x, y, w, h, sw=1.4)


def fig_window_anatomy():
    out = _wall(40, 50, 230, 272)
    out += window(110, 92, 90, 170, (1, 2), (1, 2))
    labels = [
        (112, 84, "Head casing"),
        (110, 130, "Upper sash"),
        (110, 177, "Meeting rail"),
        (110, 230, "Lower sash"),
        (110, 274, "Sill"),
        (155, 110, "Muntin"),
    ]
    for _, ly, lab in labels:
        out += (
            line(215, ly, 300, ly, sw=0.8, stroke="#9b3b2a")
            + f'<circle cx="215" cy="{ly}" r="2.5" fill="#9b3b2a"/>'
        )
        out += text(306, ly + 4, lab, size=13, anchor="start")
    out += text(306, 316, "Repair: reglaze, re-cord,", size=12, anchor="start", fill="#2f5d50", weight="bold")
    out += text(306, 332, "weatherstrip, paint", size=12, anchor="start", fill="#2f5d50", weight="bold")
    return svg(out + text(W / 2, 28, "Parts of a historic double-hung window", size=15, weight="bold"))


def fig_window_match():
    out = _wall()
    out += window(110, 110, 80, 150, (1, 2), (1, 2))
    out += window(290, 110, 80, 150, (1, 2), (1, 2))
    out += text(150, 300, "Existing 2/2 wood", size=12) + text(330, 300, "New 2/2 wood", size=12)
    out += path("M210 185 L262 185 M252 177 L262 185 L252 193", sw=2, stroke="#2f5d50")
    return svg(out + badge(True, "Replacement matches sash, profile and size"))


def fig_window_mismatch():
    out = _wall()
    out += window(110, 110, 80, 150, (2, 3), (2, 3))
    out += rect(276, 128, 108, 120, fill="#ffffff", sw=1.4)
    out += sash(292, 140, 76, 50, 2, 2, flat=True, frame="#ffffff") + sash(
        292, 192, 76, 50, 2, 2, flat=True, frame="#ffffff"
    )
    out += text(150, 300, "Existing 6/6 wood", size=12) + text(330, 300, "Vinyl, smaller glass,", size=12)
    out += text(330, 315, "flat snap-in grilles", size=12)
    return svg(out + badge(False, "Changes the size, material and pattern"))


def fig_storm_window():
    out = _wall()
    out += window(190, 100, 100, 170, (1, 2), (1, 2))
    out += rect(186, 96, 108, 178, fill="none", stroke="#34536d", sw=3.2)
    out += line(186, 185, 294, 185, stroke="#34536d", sw=3.2)
    out += line(300, 185, 360, 150, sw=0.8, stroke="#34536d")
    out += text(364, 148, "Storm rail aligns", size=12, anchor="start", fill="#34536d")
    out += text(364, 163, "with meeting rail", size=12, anchor="start", fill="#34536d")
    return svg(out + badge(True, "Storm windows keep the historic sash"))


def fig_door_panel():
    out = _wall(60, 40, 360, 282, color="#efe7d6")
    out += door(200, 136, 80, 186, panels=4)
    out += window(96, 150, 50, 92, (1, 2), (1, 2)) + window(334, 150, 50, 92, (1, 2), (1, 2))
    return svg(out + ground() + badge(True, "Paneled wood door with transom"))


def fig_door_flush():
    out = _wall(60, 40, 360, 282, color="#efe7d6")
    out += door(200, 136, 80, 186, flush=True, fanlight=True, fill="#b9bfc1")
    out += window(96, 150, 50, 92, (1, 2), (1, 2)) + window(334, 150, 50, 92, (1, 2), (1, 2))
    return svg(out + ground() + badge(False, "Flush steel door with a fanlight insert"))


def _porch(enclosed=False):
    out = clapboard(70, 70, 340, 252, color="#e6dcc6") + rect(70, 70, 340, 252, sw=1.4)
    out += path("M50 150 L430 150 L410 126 L70 126 Z", fill="#6b4b45")
    out += rect(56, 150, 368, 14, fill="#fffdf8")
    if enclosed:
        out += rect(62, 164, 356, 142, fill="#d7d2c6")
        for i in range(4):
            out += sash(80 + i * 86, 180, 66, 70, 1, 1)
        out += rect(56, 306, 368, 16, fill="#c9c1ad")
        return out
    for i in range(6):
        px = 66 + i * 69
        out += rect(px - 5, 164, 10, 142, fill="#fffdf8", sw=1.2)
        for k in range(4):
            out += f'<ellipse cx="{px}" cy="{180 + k * 30}" rx="7" ry="4" fill="#fffdf8" stroke="{INK}" stroke-width="1"/>'
    out += line(60, 262, 420, 262, sw=2.4) + line(60, 300, 420, 300, sw=1.6)
    x = 70
    while x < 412:
        if not 220 < x < 262:
            out += line(x, 262, x, 300, sw=1.4)
        x += 8
    out += rect(56, 306, 368, 16, fill="#c9c1ad")
    out += door(218, 196, 44, 110, transom=False)
    return out


def fig_porch_columns():
    return svg(_porch() + ground() + badge(True, "Turned posts, balustrade and open porch retained"))


def fig_porch_enclosed():
    return svg(_porch(enclosed=True) + ground() + badge(False, "Front porch enclosed with walls and windows"))


def fig_roof_slate():
    out = path("M40 290 L240 90 L440 290 Z", fill="#59656b")
    for row in range(14):
        y = 110 + row * 13
        half = y - 90
        x1, x2 = 240 - half, 240 + half
        off = 0 if row % 2 else 9
        out += line(x1 + 4, y, x2 - 4, y, stroke="#aeb8bc", sw=0.8)
        xx = x1 + off
        while xx < x2:
            out += line(xx, y, xx, y + 13, stroke="#aeb8bc", sw=0.6)
            xx += 18
    for row in range(5):
        y = 180 + row * 13
        half = y - 90
        for k in range(-3, 4):
            cx = 240 + k * 18
            if abs(cx - 240) < half - 10:
                out += path(f"M{cx - 9} {y} q9 13 18 0", stroke="#d7dfe2", sw=0.9)
    out += rect(330, 120, 26, 70, fill="#a9553f") + rect(324, 112, 38, 10, fill="#8f4634")
    return svg(out + ground(290) + badge(True, "Slate repaired or replaced in kind, pattern kept"))


def _section_house(front_panels: bool):
    out = rect(110, 200, 260, 120, fill="#e9e1cf")
    out += path("M90 202 L240 96 L390 202 Z", fill="#59615f")
    if front_panels:
        for k in range(4):
            out += path(f"M{112 + k * 30} {186 - k * 21} l30 -21 l8 6 l-30 21 Z", fill="#1f3a5a", sw=1)
        bad = True
    else:
        for k in range(4):
            out += path(f"M{258 + k * 30} {109 + k * 21} l30 21 l-6 6 l-30 -21 Z", fill="#1f3a5a", sw=1)
        bad = False
    out += line(20, 300, 20, 250, sw=2.5) + f'<circle cx="20" cy="242" r="8" fill="#fffdf8" stroke="{INK}"/>'
    out += line(
        28,
        244,
        170 if front_panels else 236,
        150 if front_panels else 98,
        stroke="#9b3b2a",
        sw=1.2,
        extra='stroke-dasharray="5 4"',
    )
    out += text(
        30, 338, "STREET", size=11, anchor="start", fill="#6f7b7c", weight="bold", extra='letter-spacing="2"'
    )
    out += text(
        420, 338, "REAR", size=11, anchor="end", fill="#6f7b7c", weight="bold", extra='letter-spacing="2"'
    )
    return out + ground(320), bad


def fig_solar_rear():
    out, _ = _section_house(False)
    return svg(out + badge(True, "Panels on the rear slope, flush, out of view"))


def fig_solar_front():
    out, _ = _section_house(True)
    return svg(out + badge(False, "Panels on the street-facing slope"))


def fig_siding_clapboard():
    out = clapboard(80, 60, 320, 262, spacing=9, color="#e8dfca")
    out += rect(80, 60, 18, 262, fill="#fffdf8") + rect(382, 60, 18, 262, fill="#fffdf8")
    out += window(200, 110, 80, 140, (1, 2), (1, 2))
    out += rect(80, 60, 320, 262, sw=1.4)
    return svg(out + ground() + badge(True, "Wood clapboard, corner boards and casings kept"))


def fig_siding_vinyl():
    out = clapboard(80, 60, 320, 262, spacing=13, color="#eef0ee", sw=0.5)
    out += rect(218, 128, 44, 104, fill=GLASS, sw=1.2) + rect(
        212, 122, 56, 116, fill="none", sw=2.2, stroke="#c8cccc"
    )
    out += rect(80, 60, 320, 262, sw=1.4)
    out += line(300, 180, 360, 150, sw=0.8, stroke="#a8322a") + text(
        362, 148, "Trim covered", size=12, anchor="start", fill="#a8322a"
    )
    return svg(out + ground() + badge(False, "Vinyl siding hides trim and changes the profile"))


def fig_repointing():
    def joint(x, ok):
        o = rect(x, 90, 150, 170, fill="#fffdf8", sw=0)
        for r in range(4):
            y = 96 + r * 42
            o += rect(x + 4, y, 142, 34, fill="#b45a42", sw=1, rx=2)
        for r in range(3):
            y = 130 + r * 42
            if ok:
                o += rect(x + 4, y, 142, 8, fill="#e4dccb", sw=0.6)
                o += path(f"M{x + 4} {y + 4} Q{x + 75} {y + 8} {x + 146} {y + 4}", stroke="#b9ae97", sw=0.8)
            else:
                o += rect(x + 4, y - 3, 142, 14, fill="#9ea3a4", sw=0.8)
                o += path(f"M{x + 20} {y - 3} l6 -7 M{x + 90} {y + 11} l4 8", stroke="#6f2a1f", sw=1.2)
        return o

    out = joint(60, True) + joint(270, False)
    out += text(135, 290, "Soft lime mortar, matched", size=12, fill="#2f5d50", weight="bold")
    out += text(135, 306, "joint width and profile", size=12, fill="#2f5d50")
    out += text(345, 290, "Hard cement, wide smeared", size=12, fill="#a8322a", weight="bold")
    out += text(345, 306, "joints, spalled brick", size=12, fill="#a8322a")
    return svg(out + text(W / 2, 40, "Repointing historic brick", size=15, weight="bold"))


def fig_fence(picket: bool):
    out = ""
    if picket:
        x = 30
        while x < 410:
            out += path(
                f"M{x} 320 L{x} 228 L{x + 6} 218 L{x + 12} 228 L{x + 12} 320 Z", fill="#fffdf8", sw=1.2
            )
            x += 22
        out += rect(24, 244, 392, 8, fill="#fffdf8", sw=1.2) + rect(24, 296, 392, 8, fill="#fffdf8", sw=1.2)
        out += line(432, 218, 432, 320, sw=1, stroke="#9b3b2a") + text(
            440, 274, "3½ ft", size=12, anchor="start", fill="#9b3b2a"
        )
    else:
        out += rect(24, 150, 392, 170, fill="#b49a76", sw=1.4)
        for x in range(24, 416, 16):
            out += line(x, 150, x, 320, sw=0.8, stroke="#7f6a4f")
        out += line(432, 150, 432, 320, sw=1, stroke="#9b3b2a") + text(
            440, 240, "6 ft", size=12, anchor="start", fill="#9b3b2a"
        )
    house = clapboard(130, 118, 220, 90, color="#e6dcc6") + rect(130, 118, 220, 90, sw=1.2)
    house += path("M114 120 L240 70 L366 120 Z", fill="#59615f")
    return svg(
        house
        + out
        + ground()
        + badge(
            picket,
            "Open picket fence in the front yard" if picket else "Solid privacy fence in the front yard",
        )
    )


def fig_sign():
    out = brick(80, 64, 320, 258, color="#b8664a") + rect(80, 64, 320, 258, sw=1.4)
    out += rect(96, 150, 288, 30, fill="#2f4a3f") + text(
        240, 171, "HARROW &amp; DAUGHTERS", size=14, fill="#f4e7c5", weight="bold", extra='letter-spacing="2"'
    )
    out += (
        rect(96, 190, 288, 132, fill="#e8dcc4")
        + sash(110, 200, 110, 112, 2, 1)
        + sash(260, 200, 110, 112, 2, 1)
    )
    out += (
        line(400, 120, 446, 120, sw=3)
        + rect(410, 126, 32, 44, fill="#f4e7c5", sw=1.4)
        + text(426, 153, "B", size=18, weight="bold", fill="#2f4a3f")
    )
    out += window(130, 84, 40, 50, (1, 1), (1, 1), trim="#e8dcc4", arched=True) + window(
        310, 84, 40, 50, (1, 1), (1, 1), trim="#e8dcc4", arched=True
    )
    return svg(out + ground() + badge(True, "Sign in the sign band; small projecting blade sign"))


def fig_addition():
    out = clapboard(70, 120, 200, 200, color="#e9e1cf") + rect(70, 120, 200, 200, sw=1.6)
    out += path("M56 122 L170 40 L284 122 Z", fill="#59615f")
    out += window(110, 170, 36, 64, (1, 2), (1, 2)) + window(194, 170, 36, 64, (1, 2), (1, 2))
    out += rect(286, 200, 140, 120, fill="#d9d4c7", sw=1.4) + path(
        "M280 202 L356 160 L432 202 Z", fill="#7b8384"
    )
    out += rect(270, 200, 16, 120, fill="#fffdf8", sw=1)
    out += sash(320, 230, 70, 56, 1, 1)
    out += text(356, 344, "Smaller, set back, at the rear", size=12, fill="#2f5d50")
    return svg(out + ground() + badge(True, "Addition subordinate to the historic house"))


def fig_hvac():
    out = clapboard(60, 130, 260, 192, color="#e6dcc6") + rect(60, 130, 260, 192, sw=1.4)
    out += path("M44 132 L190 72 L336 132 Z", fill="#59615f")
    out += window(110, 180, 40, 70, (1, 2), (1, 2)) + window(230, 180, 40, 70, (1, 2), (1, 2))
    out += (
        rect(352, 262, 58, 58, fill="#c7cccd", sw=1.4)
        + f'<circle cx="381" cy="291" r="20" fill="none" stroke="{INK}"/>'
    )
    x = 334
    while x < 440:
        out += rect(x, 240, 10, 80, fill="#7f8b6a", sw=1)
        x += 14
    out += text(388, 228, "Rear yard, screened", size=12, fill="#2f5d50")
    return svg(out + ground() + badge(True, "Heat pump at the rear, screened by plantings"))


FIGURES = {
    "window-anatomy": fig_window_anatomy,
    "window-match": fig_window_match,
    "window-mismatch": fig_window_mismatch,
    "storm-window": fig_storm_window,
    "door-panel": fig_door_panel,
    "door-flush": fig_door_flush,
    "porch-open": fig_porch_columns,
    "porch-enclosed": fig_porch_enclosed,
    "roof-slate": fig_roof_slate,
    "solar-rear": fig_solar_rear,
    "solar-front": fig_solar_front,
    "siding-clapboard": fig_siding_clapboard,
    "siding-vinyl": fig_siding_vinyl,
    "repointing": fig_repointing,
    "fence-picket": lambda: fig_fence(True),
    "fence-privacy": lambda: fig_fence(False),
    "sign": fig_sign,
    "addition-rear": fig_addition,
    "hvac-rear": fig_hvac,
}
