"""Build the Windows files, specimen sheet, and optional in-conversation preview."""

import argparse
import base64
import html
import json
import struct
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import pymupdf
from PIL import Image, ImageDraw, ImageFont

from artwork import CURSORS, WAIT, turn


ROOT = Path(__file__).resolve().parent
SIZES = (128, 96, 80, 64, 56, 48, 40, 32)
FRAME_COUNT = 24
JIFFIES = 4
SCHEME = "纸白 · 圆角"


def render(art):
    vector = (f'<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" '
              f'viewBox="0 0 32 32">{art}</svg>').encode()
    with pymupdf.open(stream=vector, filetype="svg") as doc:
        pixmap = doc[0].get_pixmap(matrix=pymupdf.Matrix(12, 12), alpha=True)
        return Image.open(BytesIO(pixmap.tobytes("png"))).convert("RGBA")


def resize(image, size):
    return image.resize((size, size), Image.Resampling.LANCZOS)


def png(image):
    stream = BytesIO()
    image.save(stream, "PNG", optimize=True)
    return stream.getvalue()


def data_url(image):
    return "data:image/png;base64," + base64.b64encode(png(image)).decode("ascii")


def bitmap(image):
    size = image.width
    bottom_up = image.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    colors = bottom_up.tobytes("raw", "BGRA")
    alpha = bottom_up.getchannel("A")
    mask = alpha.point([255] * 128 + [0] * 128).convert("1", dither=Image.Dither.NONE).tobytes()
    row_width = (size + 7) // 8
    padding = bytes((-row_width) % 4)
    packed_mask = b"".join(mask[i:i + row_width] + padding for i in range(0, len(mask), row_width))
    header = struct.pack("<IiiHHIIiiII", 40, size, size * 2, 1, 32, 0,
                         len(colors) + len(packed_mask), 0, 0, 0, 0)
    return header + colors + packed_mask


def windows_cursor(art, hotspot, encode=bitmap, sizes=SIZES, hotspot_grid=32, resample=Image.Resampling.LANCZOS):
    directory = bytearray(struct.pack("<HHH", 0, 2, len(sizes)))
    bodies = []
    offset = len(directory) + 16 * len(sizes)
    for size in sizes:
        body = encode(art.resize((size, size), resample))
        x, y = ((coord * size + hotspot_grid // 2) // hotspot_grid for coord in hotspot)
        directory.extend(struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, x, y, len(body), offset))
        bodies.append(body)
        offset += len(body)
    return bytes(directory) + b"".join(bodies)


def chunk(tag, payload):
    return tag + struct.pack("<I", len(payload)) + payload + bytes(len(payload) % 2)


def windows_animation(frames, hotspot):
    header = struct.pack("<9I", 36, len(frames), len(frames), 0, 0, 32, 1, JIFFIES, 1)
    # Keep every size in an animated frame compact and in the same format so
    # the native loader can select the exact requested resolution.
    icons = b"".join(chunk(b"icon", windows_cursor(frame, hotspot, png)) for frame in frames)
    return chunk(b"RIFF", b"ACON" + chunk(b"anih", header) + chunk(b"LIST", b"fram" + icons))


def installation_file(files=None, folder="PaperRound", scheme=SCHEME, provider="Paper Round"):
    if files is None:
        files = [cursor.file for cursor in CURSORS]
    registry_paths = ",".join(f"%10%\\Cursors\\{folder}\\{name}" for name in files)
    lines = [
        "[Version]", 'Signature="$Windows NT$"', "Provider=%Provider%", "",
        "[DefaultInstall]", "CopyFiles=Paper.Files", "AddReg=Paper.Scheme", "",
        "[DestinationDirs]", f'Paper.Files=10,"Cursors\\{folder}"', "",
        "[SourceDisksNames]", "1=%DiskName%,,,", "",
        "[SourceDisksFiles]", *(name + "=1,Cursors" for name in files), "",
        "[Paper.Files]", *files, "", "[Paper.Scheme]",
        f'HKCU,"Control Panel\\Cursors\\Schemes",%SchemeName%,0x00020000,"{registry_paths}"', "",
        "[Strings]", f'SchemeName="{scheme}"', f'DiskName="{provider}"', f'Provider="{provider}"', "",
    ]
    return b"\xff\xfe" + "\r\n".join(lines).encode("utf-16-le")


def readme():
    lines = [
        SCHEME, "", "Windows 10 / 11 鼠标指针方案", "",
        "1. 解压整个压缩包，保持 Install.inf 和 Cursors 文件夹在同一目录。",
        "2. 右键 Install.inf，选择“安装”。Windows 11 可先点“显示更多选项”。",
        "3. 按 Win + R，输入 main.cpl 并回车。打开“指针”选项卡，在“方案”中选择“纸白 · 圆角”，然后点“应用”。",
        "",
        "方案包含 17 种状态，每种内含 32、40、48、56、64、80、96 和 128 像素八档图像。",
        "忙碌指针以 1.6 秒为一圈缓慢转动。后台运行保留原箭头，右下角带一枚静止的小圆环。",
        "若要恢复原来的光标，在“指针”选项卡切回原方案即可。",
    ]
    return ("\r\n".join(lines) + "\r\n").encode("utf-8-sig")


def specimen(images):
    # The sheet includes both a magnification and the actual 32-pixel bitmap.
    canvas = Image.new("RGB", (1080, 676), "#FBFBF8")
    draw = ImageDraw.Draw(canvas)
    font_dir = Path("C:/Windows/Fonts")
    def font(size, bold=False):
        return ImageFont.truetype(str(font_dir / ("msyhbd.ttc" if bold else "msyh.ttc")), size, index=0)
    title, sub, caption, small = font(31, True), font(17), font(15), font(13)
    def stamp(role, x, y, size):
        tile = resize(images[role], size)
        canvas.paste(tile, (x, y), tile)
    draw.text((38, 26), SCHEME, font=title, fill="#292F30")
    draw.text((1042, 53), "Windows 光标 · 17 种状态", font=sub, anchor="rs", fill="#515958")
    panels = (
        ("浅色背景", "#F0F0EC", "#4E5654"),
        ("深色背景", "#282D2E", "#D6DAD5"),
        ("参考图蓝底", "#65D8FE", "#163D4A"),
    )
    for index, (label, bg, fg) in enumerate(panels):
        left = 38 + index * 338
        draw.rounded_rectangle((left, 84, left + 327, 253), 12, fill=bg)
        draw.text((left + 18, 98), label, font=caption, fill=fg)
        stamp("Arrow", left + 71, 130, 89)
        stamp("Arrow", left + 211, 163, 32)
        draw.text((left + 112, 228), "放大", font=small, anchor="mm", fill=fg)
        draw.text((left + 225, 228), "原寸", font=small, anchor="mm", fill=fg)
    order = ["Arrow", "Hand", "IBeam", "AppStarting", "Wait", "Help", "Crosshair", "NWPen", "No",
             "SizeNS", "SizeWE", "SizeNWSE", "SizeNESW", "SizeAll", "UpArrow", "Pin", "Person"]
    labels = {cursor.role: cursor.name for cursor in CURSORS}
    for index, role in enumerate(order):
        row, col = divmod(index, 6)
        center_x = 38 + 168 * col + 83
        top = 287 + row * 122
        stamp(role, center_x - 25, top, 52)
        draw.text((center_x, top + 66), labels[role], font=caption, anchor="mt", fill="#424A48")
    return png(canvas)


def preview_fragment(images, frames):
    preview_data = {}
    for cursor in CURSORS:
        art = images[cursor.role]
        preview_data[cursor.role] = {
            "hotspot": cursor.hotspot, "large": data_url(resize(art, 160)),
            "small": data_url(resize(art, 32)),
        }
    arrow = preview_data["Arrow"]
    wait = preview_data["Wait"]
    wait["frames"] = [data_url(resize(frame, 32)) for frame in frames]
    options = "\n".join(f'<option value="{cursor.role}">{html.escape(cursor.name)}</option>' for cursor in CURSORS)
    template = (ROOT / "preview.template.html").read_text(encoding="utf-8")
    replacements = {"__CURSOR_OPTIONS__": options, "__FIRST_LARGE__": arrow["large"],
                    "__FIRST_SMALL__": arrow["small"], "__CURSOR_DATA__": json.dumps(preview_data, separators=(",", ":"))}
    for token, value in replacements.items():
        template = template.replace(token, value)
    return template


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inline-preview", type=Path)
    args = parser.parse_args()
    images = {cursor.role: render(cursor.art) for cursor in CURSORS}
    frames = [images["Wait"], *(render(turn(WAIT, index * 360 / FRAME_COUNT)) for index in range(1, FRAME_COUNT))]
    overview = specimen(images)
    bundle = BytesIO()
    with ZipFile(bundle, "w", ZIP_DEFLATED, compresslevel=9) as archive:
        archive.writestr("Install.inf", installation_file())
        archive.writestr("使用说明.txt", readme())
        archive.writestr("光标总览.png", overview)
        for cursor in CURSORS:
            content = (windows_animation(frames, cursor.hotspot) if cursor.role == "Wait"
                       else windows_cursor(images[cursor.role], cursor.hotspot))
            archive.writestr("Cursors/" + cursor.file, content)
    fragment = preview_fragment(images, frames)
    if args.inline_preview:
        args.inline_preview.parent.mkdir(parents=True, exist_ok=True)
        args.inline_preview.write_text(fragment, encoding="utf-8")
    page = (ROOT / "sample-page.template.html").read_text(encoding="utf-8")
    (ROOT.parent / "cursor-samples.html").write_text(page.replace("__PREVIEW__", fragment), encoding="utf-8")
    output = ROOT / "dist"
    output.mkdir(exist_ok=True)
    (output / "Paper-Round-Windows.zip").write_bytes(bundle.getvalue())
    (output / "Paper-Round-overview.png").write_bytes(overview)
    with ZipFile(bundle) as archive:
        archive.extractall(output / "Paper-Round-Windows")


if __name__ == "__main__":
    main()
