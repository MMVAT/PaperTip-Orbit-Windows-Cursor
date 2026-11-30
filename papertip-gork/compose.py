"""Build PaperTip Orbit Windows Cursor using local Grok Bot Soft-Pointer motions."""

import argparse
import os
import re
import struct
import sys
import xml.etree.ElementTree as ET
from bisect import bisect_right
from dataclasses import dataclass
from itertools import accumulate
from io import BytesIO
from math import cos, dist, pi, sin
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "paper-round"))
from artwork import CURSORS, GRAPHITE, HELP, LOCATION, PAPER, PERSON, POINTER
from build import chunk, installation_file, png, render, resize, windows_cursor


PRODUCT = "PaperTip Orbit Windows Cursor"
SCHEME = "PaperTip-Gork"  # Stable Windows scheme name for existing installations.
SOURCES = {
    "Arrow": "normal-cycle", "Help": "role-help", "AppStarting": "role-app-starting",
    "Wait": "role-wait", "Crosshair": "role-precision", "IBeam": "thinking", "NWPen": "role-pen",
    "No": "role-unavailable", "SizeNS": "role-size-ns", "SizeWE": "role-size-we",
    "SizeNWSE": "role-size-nwse", "SizeNESW": "role-size-nesw", "SizeAll": "role-move",
    "UpArrow": "role-alternate", "Hand": "role-link", "Pin": "role-location", "Person": "role-person",
}
POINTER_MOTIONS = {"Arrow", "AppStarting", "IBeam"}
BADGES = {"Help": HELP, "Pin": LOCATION, "Person": PERSON}
DEMO_ROLES = ("Arrow", "Hand", "AppStarting", "Wait")
# Map black to a near-black graphite while keeping the eyes white.
GRAPHITE_TINT = [round(base + (255 - base) * value / 255)
                 for base in (31, 33, 34) for value in range(256)]


def chunks(data):
    pos = 0
    while pos < len(data):
        tag, length = struct.unpack_from("<4sI", data, pos)
        end = pos + 8 + length
        if end > len(data):
            raise ValueError("Truncated RIFF chunk")
        yield tag, data[pos + 8:end]
        pos = end + length % 2


def cursor_frame(icon, size):
    reserved, kind, count = struct.unpack_from("<3H", icon)
    if reserved != 0 or kind != 2:
        raise ValueError("Expected an embedded CUR")
    entries = [struct.unpack_from("<4B2H2I", icon, 6 + i * 16) for i in range(count)]
    if size is None:
        size = max(width or 256 for width, height, *_ in entries if width == height)
    entry = next((entry for entry in entries if entry[:2] == (size % 256, size % 256)), None)
    if entry is None:
        raise ValueError(f"Missing {size} px cursor image")
    _, _, _, _, _, _, length, offset = entry
    dib = icon[offset:offset + length]
    if dib.startswith(b"\x89PNG\r\n\x1a\n"):
        with Image.open(BytesIO(dib)) as image:
            if image.size != (size, size):
                raise ValueError("Embedded PNG size disagrees with the CUR directory")
            return image.convert("RGBA")
    if struct.unpack_from("<IiiHHI", dib) != (40, size, size * 2, 1, 32, 0):
        raise ValueError(f"Expected {size} px BGRA cursor artwork")
    return Image.frombytes("RGBA", (size, size), dib[40:40 + size * size * 4], "raw", "BGRA", 0, -1)


@dataclass
class Animation:
    frames: list
    sequence: tuple
    rates: tuple

    @classmethod
    def read(cls, path, size=64):
        data = path.read_bytes()
        if data[:4] != b"RIFF" or data[8:12] != b"ACON":
            raise ValueError(f"Invalid ANI: {path}")
        parts = dict(chunks(data[12:]))
        _, count, steps, _, _, _, _, default_rate, _ = struct.unpack("<9I", parts[b"anih"])
        listing = parts[b"LIST"]
        if listing[:4] != b"fram":
            raise ValueError(f"Missing frames: {path}")
        frames = [cursor_frame(body, size) for tag, body in chunks(listing[4:]) if tag == b"icon"]
        sequence = struct.unpack(f"<{steps}I", parts[b"seq "]) if b"seq " in parts else tuple(range(count))
        rates = struct.unpack(f"<{steps}I", parts[b"rate"]) if b"rate" in parts else (default_rate,) * steps
        if len(frames) != count or len(sequence) != steps or max(sequence) >= count or min(rates) < 1:
            raise ValueError(f"Invalid frame sequence: {path}")
        return cls(frames, sequence, rates)

    def encode(self, hotspot, hotspot_grid=32, sizes=(128, 96, 64, 48, 32)):
        steps = len(self.sequence)
        header = struct.pack("<9I", 36, len(self.frames), steps, 0, 0, 32, 1, self.rates[0], 3)
        icons = b"".join(chunk(b"icon", windows_cursor(f, hotspot, encode=png, sizes=sizes, hotspot_grid=hotspot_grid,
                                                       resample=Image.Resampling.HAMMING)) for f in self.frames)
        return chunk(b"RIFF", b"ACON" + chunk(b"anih", header)
                     + chunk(b"rate", struct.pack(f"<{steps}I", *self.rates))
                     + chunk(b"seq ", struct.pack(f"<{steps}I", *self.sequence))
                     + chunk(b"LIST", b"fram" + icons))

    def share_similar_frames(self, limit):
        if len(self.frames) <= limit:
            return self
        # Windows keeps decoded cursor handles for the entire scheme. Use a
        # small library of representative poses and retain the original timing.
        samples = [resize(frame, 32).convert("RGBa").tobytes() for frame in self.frames]
        chosen = [self.sequence[0]]
        nearest = [0] * len(samples)
        distances = [float("inf")] * len(samples)
        while True:
            index = len(chosen) - 1
            sample = samples[chosen[index]]
            for i, other in enumerate(samples):
                difference = dist(other, sample)
                if difference < distances[i]:
                    nearest[i] = index
                    distances[i] = difference
            if len(chosen) == limit or max(distances) == 0:
                break
            chosen.append(max(range(len(samples)), key=distances.__getitem__))
        sequence = tuple(nearest[i] for i in self.sequence)
        return Animation([self.frames[i] for i in chosen], sequence, self.rates)


def default_motions():
    local = Path(os.environ["LOCALAPPDATA"])
    reference = local / "Microsoft/Windows/Cursors/PaperTip-Gork/Soft-Pointer/Motions"
    if all((reference / (name + ".ani")).is_file() for name in SOURCES.values()):
        return reference
    return local / "GrokBot-CursorStudy-v2/v4.2/Soft-Pointer/Motions"


def isolate_role_ball(frame):
    # The study's role markers overlap the upper-left rim in a few poses.
    # The opposite quadrant is clear. Recover the rim from its coverage in
    # this same frame, keeping the original eyes and subpixel displacement.
    alpha = frame.getchannel("A")
    _, _, right, bottom = alpha.point(lambda a: 255 if a >= 96 else 0).getbbox()
    def center(profile):
        weights = [max(0, a - 6) for a in profile]
        return sum((i + .5) * w for i, w in enumerate(weights)) / sum(weights)
    cx = center(alpha.crop((0, bottom - 5, 64, bottom - 4)).tobytes())
    cy = center(alpha.crop((right - 5, 0, right - 4, 64)).tobytes())
    clean = alpha.copy()
    for box, transform in (
        ((0, 0, round(cx), 64), (-1, 0, 2*cx, 0, 1, 0)),
        ((0, 0, 64, round(cy)), (1, 0, 0, 0, -1, 2*cy)),
    ):
        reflected = clean.transform(clean.size, Image.Transform.AFFINE, transform, Image.Resampling.BILINEAR)
        clean.paste(reflected.crop(box), box)
    spill = ImageChops.subtract(alpha, clean).point(lambda v: min(255, v * 4))
    # The hand/person outlines are cool gray; the ball and eyes are neutral
    # or warm. Remove residual marker ink inside their shared boundary.
    marker_ink = ImageChops.subtract(frame.getchannel("B"), frame.getchannel("R")).point(
        lambda v: 255 if v else 0)
    spill = ImageChops.lighter(spill, marker_ink)
    ball = Image.composite(Image.new("RGBA", frame.size, "black"), frame, spill)
    ball.putalpha(ImageChops.darker(alpha, clean))
    return ball


def read_motion(folder, role, *, for_export=False):
    motion = Animation.read(folder / (SOURCES[role] + ".ani"))
    if role == "IBeam":
        # Soft-Pointer v4.2 thinking.ani has a character intro followed by
        # two identical 28-step ellipsis cycles. Keep one complete cycle.
        cycle = motion.sequence[21:49]
        if len(cycle) != 28 or cycle != motion.sequence[49:77]:
            raise ValueError("thinking.ani 与 Soft-Pointer v4.2 的三点循环不匹配。")
        return Animation([motion.frames[i] for i in cycle], tuple(range(len(cycle))), motion.rates[21:49])
    if role not in POINTER_MOTIONS and role != "Wait":
        motion.frames = [isolate_role_ball(frame) for frame in motion.frames]
    if for_export and role not in ("AppStarting", "Wait"):
        motion = motion.share_similar_frames(192 if role == "Arrow" else 18)
    return motion


def original_pointer_mask(frame):
    silhouette = frame.getchannel("A").point(lambda alpha: 255 if alpha >= 6 else 0)
    ImageDraw.floodfill(silhouette, (6, 7), 123)
    shape = silhouette.point(lambda value: 255 if value == 123 else 0)
    if shape.getbbox() != (2, 3, 28, 37):
        raise ValueError("This motion set uses a different base pointer")
    return shape.filter(ImageFilter.MaxFilter(5))


def adjust_glyph_outline(art, percent):
    group = ET.fromstring(f"<g>{art}</g>")
    # Line symbols use two strokes on the same path. Keep the inner line
    # intact and scale just the visible graphite band around it.
    core_widths = {p.get("d"): float(p.get("stroke-width")) for p in group.iter("path")
                   if p.get("fill") == "none" and p.get("stroke") == PAPER}
    factor = percent / 100
    for part in group.iter():
        if part.get("stroke") != GRAPHITE or "stroke-width" not in part.attrib:
            continue
        core = core_widths.get(part.get("d"), 0) if part.get("fill") == "none" else 0
        width = core + (float(part.get("stroke-width")) - core) * factor
        if percent and width > 0:
            part.set("stroke-width", f"{width:.5f}")
        else:
            part.set("stroke", "none")
        if "opacity" in part.attrib:
            part.set("opacity", str(float(part.get("opacity")) * min(1, factor)))
    return ET.tostring(group, encoding="unicode")


def main_glyph(cursor, fill=PAPER, edge=GRAPHITE, size=64, outline_percent=100):
    if cursor.role == "Wait":
        return None
    if cursor.role in BADGES:
        art = POINTER + f'<g transform="translate(22 10) scale(.8) translate(-24 -24)">{BADGES[cursor.role]}</g>'
    elif cursor.role in ("Arrow", "AppStarting"):
        art = POINTER
    else:
        x, y = cursor.hotspot
        art = f'<g transform="translate({x} {y}) scale(.76) translate({-x} {-y})">{cursor.art}</g>'
    if outline_percent != 100:
        art = adjust_glyph_outline(art, outline_percent)
    palette = {PAPER: fill, GRAPHITE: edge}
    art = re.sub(f"{PAPER}|{GRAPHITE}", lambda match: palette[match[0]], art)
    return resize(render(art), size)


def source_chroma(rgb):
    red, green, blue = rgb.split()
    high = ImageChops.lighter(ImageChops.lighter(red, green), blue)
    low = ImageChops.darker(ImageChops.darker(red, green), blue)
    return ImageChops.subtract(high, low)


def companion_layer(frame, mask, compact, edge_color, soft_edge=False, pixels=64, outline_percent=100,
                    centered=False, colors=None, inner_width=100, inner_color=None):
    # Reconstruct coverage before placing a round stroke. A max filter on
    # the small final bitmap gives diagonal edges a visibly square shoulder.
    scale = 6
    side, position = 64, (0, 0)
    rgb = frame.convert("RGB")
    chroma = source_chroma(rgb)
    coverage = frame.getchannel("A")
    if mask is not None:
        coverage = ImageChops.subtract(coverage, mask)
    if colors is not None:
        tinted = ImageOps.colorize(rgb.convert("L"), black=colors[0], white=colors[1])
    else:
        tinted = rgb if centered else rgb.point(GRAPHITE_TINT)
    color_mask = chroma.point(lambda v: min(255, v * 6))
    subject = Image.composite(rgb, tinted, color_mask)
    subject.putalpha(coverage)
    if not centered:
        side = 43 if compact else 37
        position = (26, 25) if compact else (2, 24)
    target = (side * scale, side * scale)
    soften = ImageFilter.GaussianBlur(.35 * side * scale / 64)
    subject = subject.resize(target, Image.Resampling.BICUBIC)
    smoothed = subject.convert("RGBa").filter(soften).convert("RGBA")
    alpha = smoothed.getchannel("A")
    subject = Image.composite(subject, smoothed, subject.getchannel("A"))
    # Anchor the fully transparent/opaque endpoints after interpolation.
    coverage_lut = [max(0, min(255, round((a - 3) * 255 / 249))) for a in range(256)]
    alpha = alpha.point(coverage_lut)
    subject.putalpha(alpha)
    if outline_percent:
        body_alpha = alpha
        # Measure color on the original artwork: the user can choose a
        # saturated color for the body and it must still receive its stroke.
        if ImageChops.multiply(chroma, coverage).getextrema()[1] > 32:
            neutral = chroma.point(lambda v: max(0, min(255, (32 - v) * 16)))
            body = ImageChops.multiply(coverage, neutral)
            # The reference body is black. Connect the stroke to solid ink,
            # not to near-neutral resampling specks along a translucent trail.
            dark = rgb.convert("L").point(lambda v: 255 if v < 35 else 0)
            core = ImageChops.multiply(body, dark).point(lambda v: 255 if v >= 160 else 0)
            core = core.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(7))
            body = ImageChops.multiply(body, core).resize(target, Image.Resampling.BICUBIC)
            body_alpha = ImageChops.darker(alpha, body.filter(soften).point(coverage_lut))
        outline = body_alpha
        interior = alpha
        radius = scale * (1.0 if soft_edge else 1.25) * outline_percent / 100
        for step in range(16):
            angle = 2 * pi * step / 16
            shift = (1, 0, radius*cos(angle), 0, 1, radius*sin(angle))
            sample = body_alpha.transform(target, Image.Transform.AFFINE, shift, Image.Resampling.BILINEAR)
            outline = ImageChops.lighter(outline, sample)
            if body_alpha is not alpha:
                sample = alpha.transform(target, Image.Transform.AFFINE, shift, Image.Resampling.BILINEAR)
            interior = ImageChops.darker(interior, sample)
        if soft_edge:
            outline = outline.point(lambda a: round(a * .54))
        edge = Image.new("RGBA", subject.size, edge_color)
        edge.putalpha(outline)
        # Carry a little of the chosen ink inside the contour, so the
        # antialiased fill cannot wash out a subpixel stroke at desktop size.
        if body_alpha is alpha:
            subject.putalpha(Image.blend(alpha, interior, .38))
        else:
            inset = ImageChops.darker(body_alpha, ImageChops.subtract(alpha, interior))
            subject.putalpha(ImageChops.subtract(alpha, inset.point(lambda v: round(.38 * v))))
        fill_alpha = subject.getchannel("A")
        edge.alpha_composite(subject)
        if inner_width != 100 or inner_color:
            # Change only the mix of ink and fill inside the existing contour.
            # Keep the composited silhouette (and its antialiasing) intact.
            if inner_width == 0:
                mix = fill_alpha.point(lambda a: 255 if a >= 128 else 0)
            elif inner_width < 100:
                mix = fill_alpha.point(lambda a: round(127.5 + (a - 127.5) * 100 / inner_width))
            elif inner_width > 100:
                mix = fill_alpha.filter(ImageFilter.GaussianBlur(radius * (inner_width - 100) / 100))
            else:
                mix = fill_alpha
            ink = Image.new("RGB", target, edge_color)
            rim = Image.composite(subject.convert("RGB"), ink, mix)
            if inner_color and inner_width:
                # Use the chosen color at the midpoint and fade into both neighbors.
                middle = mix.point(lambda a: min(255, 2 * min(a, 255 - a)))
                rim.paste(inner_color, (0, 0, *target), middle)
            rim.putalpha(edge.getchannel("A"))
            edge = Image.composite(rim, edge, body_alpha)
        subject = edge
    result = Image.new("RGBA", (64 * scale, 64 * scale))
    result.alpha_composite(subject, (position[0] * scale, position[1] * scale))
    # Hamming averages subpixel coverage without a bright ringing fringe.
    return result.resize((pixels, pixels), Image.Resampling.HAMMING)


def compose(frame, glyph, mask, compact, white=False, outline_percent=100, pixels=64):
    result = companion_layer(frame, mask if glyph is not None else None, compact,
                             GRAPHITE if white else PAPER, soft_edge=not white,
                             outline_percent=outline_percent, pixels=pixels, centered=glyph is None,
                             colors=(PAPER, GRAPHITE) if white else None)
    if glyph is not None:
        result.alpha_composite(glyph)
    return result


def demo(animations, path):
    label = {"Arrow": "正常选择", "Hand": "链接选择", "AppStarting": "后台运行", "Wait": "忙碌"}
    backgrounds = ("#f6f4ec", "#272b30", "#f6f4ec", "#272b30")
    base = Image.new("RGB", (640, 170), "#e5e4dc")
    draw = ImageDraw.Draw(base)
    font = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 15)
    ends = {}
    for i, role in enumerate(DEMO_ROLES):
        x = i * 160
        draw.rectangle((x, 0, x + 158, 170), fill=backgrounds[i])
        draw.text((x + 80, 139), label[role], font=font, anchor="mm", fill="#e5e6e2" if i % 2 else "#383e40")
        ends[role] = list(accumulate(animations[role].rates))
    shots = []
    for tick in range(0, 480, 3):
        shot = base.copy()
        for i, role in enumerate(DEMO_ROLES):
            motion = animations[role]
            step = bisect_right(ends[role], tick % ends[role][-1])
            frame = motion.frames[motion.sequence[step]]
            for size, x, y in ((86, 16, 30), (32, 114, 76)):
                stamp = resize(frame, size)
                shot.paste(stamp, (i * 160 + x, y), stamp)
        shots.append(shot)
    shots[0].save(path, save_all=True, append_images=shots[1:], loop=0, duration=50, optimize=True)


def main():
    default_source = default_motions()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=default_source)
    parser.add_argument("--output", type=Path, default=ROOT / "dist")
    parser.add_argument("--white", action="store_true", help="Build the white companion as a separate scheme")
    args = parser.parse_args()
    scheme = SCHEME + "-White" if args.white else SCHEME
    folder = args.output / scheme
    (folder / "Cursors").mkdir(parents=True, exist_ok=True)
    demo_animations = {}
    files = []
    for cursor in CURSORS:
        name = Path(cursor.file).with_suffix(".ani").name
        files.append(name)
        source = read_motion(args.source, cursor.role, for_export=True)
        if cursor.role == "Arrow":
            mask = original_pointer_mask(source.frames[0])
        marker = mask if cursor.role in POINTER_MOTIONS else None
        outline = 0 if cursor.role == "IBeam" else 100
        glyph = main_glyph(cursor, size=128, outline_percent=outline)
        compact = cursor.role not in ("Arrow", "AppStarting", *BADGES)
        frames = [compose(frame, glyph, marker, compact, args.white, outline, pixels=128) for frame in source.frames]
        motion = Animation(frames, source.sequence, source.rates)
        (folder / "Cursors" / name).write_bytes(motion.encode(cursor.hotspot))
        if cursor.role in DEMO_ROLES:
            demo_animations[cursor.role] = motion
    (folder / "Install.inf").write_bytes(installation_file(files, scheme, scheme, "PaperTip"))
    (folder / "使用说明.txt").write_text(
        f"{PRODUCT}\nWindows 方案 · {scheme}\n\n"
        "1. 完整解压 ZIP，让 Install.inf 和 Cursors 文件夹放在一起。\n"
        "2. 右键 Install.inf，选择“安装”。Windows 11 可先点“显示更多选项”。\n"
        f"3. 按 Win + R，输入 main.cpl。在“指针”页选择 {scheme}，点击“应用”。\n"
        "4. 想换回纸白版，在同一处选回之前使用的方案。\n\n"
        "本版含 17 种动态指针，每种内含 32、48、64、96、128 像素五档。\n"
        "角色动作来自本机 Grok Bot Study v4.2 / Soft-Pointer。不同操作搭配不同表情。\n"
        "参考 https://github.com/blessonism/grok-icon-study ，素材归 xAI / 相应权利人所有，仅供个人学习试用。\n",
        encoding="utf-8-sig")
    demo(demo_animations, args.output / f"{scheme}.gif")
    with ZipFile(args.output / f"{scheme}-Windows.zip", "w", ZIP_DEFLATED) as archive:
        for relative in ["Install.inf", "使用说明.txt", *["Cursors/" + name for name in files]]:
            archive.write(folder / relative, relative)


if __name__ == "__main__":
    main()
