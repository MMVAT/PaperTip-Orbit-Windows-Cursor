"""Generate the public illustration from PaperTip art and original companion drawings.

The companion and trails are illustrative; no reference motion pixels are exported.
A fixed representative editor configuration makes public builds reproducible.
"""
from math import cos, pi, sin
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from compose import CURSORS, ROOT
from studio import Layout, Settings

ROWS = (("Arrow", "Hand", "IBeam"), ("AppStarting", "Wait", "Help"),
        ("Crosshair", "NWPen", "No"), ("SizeNS", "SizeWE", "SizeAll"),
        ("SizeNWSE", "SizeNESW", "UpArrow"), ("Pin", "Person"))
ROLES = tuple(role for row in ROWS for role in row)
FRAMES = 112
DURATION_MS = 100


def illustrative_source(role, step):
    """Draw neutral source artwork, independently of the restricted ANI pixels."""
    scale = 4
    image = Image.new("RGBA", (64 * scale, 64 * scale))
    draw = ImageDraw.Draw(image)
    def ellipse(box, fill):
        draw.ellipse(tuple(round(v * scale) for v in box), fill=fill)
    if role == "IBeam":
        # A complete three-dot cycle takes 1.4 seconds, as in the editor.
        for i in range(3):
            strength = (1 + cos(2 * pi * step / 14 - i * 2 * pi / 3)) / 2
            r = 3.0 + .5 * strength
            x = 30 + i * 10
            shade = round(170 * (1-strength))
            ellipse((x-r, 41-r, x+r, 41+r), (shade, shade, shade, 255))
    else:
        x, y, r = (32, 32, 5.5) if role == "Wait" else (42, 41, 14)
        if role == "Arrow":
            y += .8 * sin(2*pi*step/56)
            x += .45 * sin(2*pi*step/28)
        if role in ("Wait", "AppStarting"):
            # Curved hand-drawn ribbons: one moving diagonal crescent for Wait,
            # two fine crossing loops around the background-running companion.
            phase = 2*pi*step / (112/3)
            colors = ((89, 206, 141, 245), (95, 176, 230, 235),
                      (193, 112, 222, 235), (239, 152, 128, 235), (207, 214, 104, 235))
            if role == "Wait":
                for j in range(34):
                    t = j/33
                    a = phase + .85 + 2.05*t
                    px = x + 23*cos(a)
                    py = y + 10*sin(a) + .28*(px-x)
                    rr = 2.6 * (0.5 + .5*sin(pi*t))
                    ellipse((px-rr, py-rr, px+rr, py+rr), colors[min(4, int(t*5))])
            else:
                for strand in range(2):
                    for j in range(38):
                        t = j/37
                        a = phase + strand*pi + t*2*pi
                        px = x + 16*cos(a)
                        py = y + 6*sin(a + strand*.8) + (px-x)*(.5 if strand else -.5)
                        rr = .7
                        ellipse((px-rr, py-rr, px+rr, py+rr), colors[(j//8 + strand) % 5])
        squash = .6 * sin(2*pi*step/56) if role == "Arrow" else 0
        ellipse((x-r-squash, y-r+squash, x+r+squash, y+r-squash), (0, 0, 0, 255))
        if role == "AppStarting":
            for j in range(18):
                a = phase + .8 + j*.08
                px = x + 13*cos(a)
                py = y + 5*sin(a) + (px-x)*.48
                ellipse((px-.75, py-.75, px+.75, py+.75), colors[(j//4) % 5])
        if role != "Wait":
            blink = max(.12, min(1, abs(step % 56 - 28) / 2))
            # Link and move look down and sideways, like distinct gestures.
            angled = role in ("Hand", "SizeAll", "SizeNS", "SizeWE", "SizeNWSE", "SizeNESW")
            for dx in (-4.3, 4.3):
                ey = y + (4 if angled else -1) + (dx*.12 if angled else 0)
                gaze = 1.2*sin(2*pi*step/56) if role == "Arrow" else 0
                ellipse((x+dx+gaze-1.5, ey-3.3*blink, x+dx+gaze+1.5, ey+3.3*blink), (255, 255, 255, 255))
    return image.resize((64, 64), Image.Resampling.LANCZOS)


def render_plate(tiles, destination, duration_ms=100, logical_size=64):
    """Render role -> RGBA frame lists on a common plate; source may be high resolution."""
    if set(tiles) != set(ROLES):
        raise ValueError("Expected exactly the 17 Windows cursor roles")
    count = len(tiles[ROLES[0]])
    if not count or any(len(tiles[role]) != count for role in ROLES):
        raise ValueError("Every role must contain the same nonzero frame count")
    width, hero_h, cell_w, cell_h = 1020, 238, 164, 128
    canvas = Image.new("RGB", (width, hero_h+3*cell_h+35), "#f1f0e9")
    draw = ImageDraw.Draw(canvas)
    fonts = Path("C:/Windows/Fonts")
    title = ImageFont.truetype(str(fonts / "msyhbd.ttc"), 26)
    label = ImageFont.truetype(str(fonts / "msyh.ttc"), 18)
    small = ImageFont.truetype(str(fonts / "msyh.ttc"), 14)
    draw.text((25, 17), "纸尖 · 星轨", font=title, fill="#252e2c")
    draw.text((178, 27), "PAPERTIP ORBIT   /   17 种指针状态", font=small, fill="#65746e")
    draw.rounded_rectangle((20, 61, 499, 225), radius=12, fill="#fffef9")
    draw.rounded_rectangle((521, 61, 1000, 225), radius=12, fill="#283431")
    for x, color in ((39, "#667770"), (540, "#b5c8bf")):
        draw.text((x, 76), "正常选择", font=label, fill=color)
        draw.text((x, 103), "放大预览", font=small, fill=color)
        draw.text((x+340, 177), "原寸", font=small, fill=color)
    draw.text((25, 246), "全部状态", font=small, fill="#667770")
    cursors = {c.role: c for c in CURSORS}
    positions = {}
    for i, role in enumerate(ROLES):
        row, col = divmod(i, 6)
        x, y = 18 + col*cell_w, 270 + row*cell_h
        positions[role] = (x, y)
        draw.rounded_rectangle((x, y, x+154, y+117), radius=9, fill="#ffffff")
        draw.text((x+77, y+97), cursors[role].name, font=label, anchor="mm", fill="#35413d")
    def stamp(frame, source, x, y, size):
        size = max(1, round(size))
        im = source.resize((size, size), Image.Resampling.LANCZOS)
        frame.paste(im, (round(x-size/2), round(y-size/2)), im)
    # Preserve saturated trail colors from the entire animation in both public
    # and installed previews, even when the first frame contains little color.
    samples = set()
    for role in ("Wait", "AppStarting"):
        for source in tiles[role]:
            for _, (red, green, blue, alpha) in source.getcolors(source.width * source.height):
                if alpha >= 220 and max(red, green, blue)-min(red, green, blue) >= 45:
                    samples.add((red, green, blue))
    colors = sorted(samples, key=lambda c: (max(c)-min(c), c))
    reserved = [colors[round(i*(len(colors)-1)/47)] for i in range(48)] if colors else []
    frames = []
    for index in range(count):
        frame = canvas.copy()
        for base in (20, 521):
            stamp(frame, tiles["Arrow"][index], base+275, 156, 150)
            stamp(frame, tiles["Arrow"][index], base+391, 146, logical_size)
        for role in ROLES:
            x, y = positions[role]
            stamp(frame, tiles[role][index], x+77, y+44, 82)
        if index == 0:
            palette = frame.quantize(colors=208)
            entries = palette.getpalette()
            for i, color in enumerate(reserved):
                entries[3*(208+i):3*(209+i)] = color
            palette.putpalette(entries)
        frames.append(frame.quantize(palette=palette, dither=Image.Dither.NONE))
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(destination, save_all=True, append_images=frames[1:], duration=duration_ms,
                   loop=0, optimize=True, disposal=1)


def main():
    settings = Settings(pointer_size=80, bot_x=1, bot_y=1, text_outline=True, bot_inner_width=0,
                        pointer_edge="#000000", bot_edge="#000000", eyes="#000000")
    tiles = {}
    for cursor in CURSORS:
        role = cursor.role
        layout = Layout(cursor, settings, None)
        period = {"IBeam": 14, "Wait": FRAMES, "AppStarting": FRAMES}.get(role, 56)
        poses = [layout.frame(illustrative_source(role, step)) for step in range(period)]
        offset = 0 if period == FRAMES else ROLES.index(role) * 7
        tiles[role] = [poses[(step + offset) % period] for step in range(FRAMES)]
    render_plate(tiles, ROOT.parent / "docs/images/cursor-states.gif", DURATION_MS, settings.base)


if __name__ == "__main__":
    main()
