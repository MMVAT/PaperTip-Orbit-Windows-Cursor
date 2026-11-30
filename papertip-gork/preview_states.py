"""Draw the public README illustration using PaperTip artwork and original shapes."""

from math import cos, pi, sin
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from compose import BADGES, CURSORS, ROOT, main_glyph, render, resize


ROWS = (
    ("Arrow", "Hand", "IBeam"),
    ("AppStarting", "Wait", "Help"),
    ("Crosshair", "NWPen", "No"),
    ("SizeNS", "SizeWE", "SizeAll"),
    ("SizeNWSE", "SizeNESW", "UpArrow"),
    ("Pin", "Person"),
)
SIZE = 82
FRAMES = 28


def companion(role, phase):
    if role == "IBeam":
        dots = []
        for i, x in enumerate((21, 25.2, 29.4)):
            light = (1 + cos(phase - i * 2*pi/3)) / 2
            shade = round(123 + 119 * light)
            dots.append(f'<circle cx="{x}" cy="26" r="{1.15 + .32 * light}" fill="#{shade:02x}{shade:02x}{shade:02x}"/>')
        return "".join(dots)

    x, y = (13.1, 24.2) if role in ("Arrow", "AppStarting", *BADGES) else (26.3, 26.3)
    if role == "Wait":
        x, y = 16, 16
    radius = 2.2 if role == "Wait" else 4
    parts = [f'<circle cx="{x}" cy="{y}" r="{radius}" fill="#222524" stroke="#c5c6bd" stroke-width=".55"/>']
    if role != "Wait":
        blink = max(.18, min(1, 4 * (1 + cos(phase))))
        for dx in (-1.25, 1.25):
            parts.append(f'<ellipse cx="{x + dx}" cy="{y - .35}" rx=".57" ry="{1.08 * blink}" fill="#fffdf4"/>')
    if role in ("Wait", "AppStarting"):
        width = 10 if role == "Wait" else 5.8
        parts.append(f'<g transform="translate({x} {y}) rotate(-32)">')
        for i, color in enumerate(("#9bdabb", "#9fbdf2", "#ceaae4")):
            start = phase + i * 2*pi/3
            end = start + 1.65
            h = width * .41
            parts.append(f'<path d="M{width*cos(start)} {h*sin(start)} A{width} {h} 0 0 1 '
                         f'{width*cos(end)} {h*sin(end)}" fill="none" stroke="{color}" '
                         'stroke-width="1.55" stroke-linecap="round"/>')
        parts.append("</g>")
    return "".join(parts)


def main():
    cursors = {c.role: c for c in CURSORS}
    roles = [role for row in ROWS for role in row]
    assert len(roles) == len(set(roles)) and set(roles) == set(cursors)
    cell_w, cell_h, margin = 328, 100, 16
    canvas = Image.new("RGB", (3 * cell_w + 2 * margin, len(ROWS) * cell_h + 2 * margin), "#252a2c")
    draw = ImageDraw.Draw(canvas)
    fonts = Path("C:/Windows/Fonts")
    label = ImageFont.truetype(str(fonts / "msyh.ttc"), 23)
    code = ImageFont.truetype(str(fonts / "consola.ttf"), 16)
    positions = {}
    glyphs = {}
    for row, group in enumerate(ROWS):
        for col, role in enumerate(group):
            x, y = margin + col * cell_w, margin + row * cell_h
            positions[role] = x + 11, y + (cell_h - SIZE) // 2
            cursor = cursors[role]
            glyphs[role] = main_glyph(cursor, size=SIZE, outline_percent=0 if role == "IBeam" else 100)
            draw.text((x + 108, y + 38), cursor.name, font=label, anchor="lm", fill="#f4f2e9")
            draw.text((x + 109, y + 66), role, font=code, anchor="lm", fill="#acb9b5")
            if row:
                draw.line((x + 12, y, x + cell_w - 12, y), fill="#444c4d")

    frames = []
    for step in range(FRAMES):
        frame = canvas.copy()
        for index, role in enumerate(roles):
            # Stagger the occasional blinks without changing the ellipsis period.
            offset = 0 if role == "IBeam" else index * .59
            tile = resize(render(companion(role, 2*pi*step/FRAMES + offset)), SIZE)
            if glyphs[role] is not None:
                tile.alpha_composite(glyphs[role])
            frame.paste(tile, positions[role], tile)
        if step == 0:
            palette = frame.quantize(colors=256)
        frames.append(frame.quantize(palette=palette, dither=Image.Dither.NONE))
    dest = ROOT.parent / "docs" / "images" / "cursor-states.gif"
    dest.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(dest, save_all=True, append_images=frames[1:], duration=50, loop=0, optimize=True)


if __name__ == "__main__":
    main()
