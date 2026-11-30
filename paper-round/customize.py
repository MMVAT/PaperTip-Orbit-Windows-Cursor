"""Adjust Paper Round artwork and activate a separate per-user Windows scheme."""

import ctypes
from ctypes import wintypes as win
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import tkinter as tk
from tkinter import colorchooser, messagebox, ttk
import winreg

from PIL import ImageTk
from artwork import CURSORS, GRAPHITE, PAPER, turn
from build import FRAME_COUNT, SCHEME, render, resize, windows_animation, windows_cursor


ACTIVE_KEY = r"Control Panel\Cursors"
CUSTOM = "纸白 · 自定义"
LIBRARY = Path(os.environ["LOCALAPPDATA"]) / "Microsoft/Windows/Cursors/PaperRound"
DEFAULT = (100, PAPER, GRAPHITE)
MIN_PERCENT = 80
MAX_PERCENT = 200
COLORS = re.compile(f"{PAPER}|{GRAPHITE}", re.IGNORECASE)


def scheme_files(name):
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ACTIVE_KEY + r"\Schemes") as key:
        value = winreg.QueryValueEx(key, name)[0]
    paths = [Path(os.path.expandvars(p)) for p in value.split(",")]
    if len(paths) != len(CURSORS) or not all(p.is_file() for p in paths):
        raise ValueError(f"方案「{name}」的光标文件不完整。")
    return paths


def canvas_size(percent):
    # Windows base sizes are 32, 48 and 64 logical pixels at these scales.
    return max(32, 16 * ((percent + 49) // 50))


def styled_art(cursor, percent, fill, edge):
    palette = {PAPER: fill, GRAPHITE: edge}
    art = COLORS.sub(lambda match: palette[match[0].upper()], cursor.art)
    factor = (percent / 100) * 32 / canvas_size(percent)
    if factor == 1:
        return art
    x, y = cursor.hotspot
    return f'<g transform="translate({x} {y}) scale({factor:.8f}) translate({-x} {-y})">{art}</g>'


def make_variant(percent, fill, edge):
    if not MIN_PERCENT <= percent <= MAX_PERCENT or not all(re.fullmatch(r"#[0-9a-fA-F]{6}", c) for c in (fill, edge)):
        raise ValueError(f"请选择 {MIN_PERCENT}% 至 {MAX_PERCENT}% 的大小和有效的颜色。")
    paths = []
    contents = {}
    for cursor in CURSORS:
        art = styled_art(cursor, percent, fill, edge)
        if cursor.role == "Wait":
            frames = [render(turn(art, 360 * i / FRAME_COUNT)) for i in range(FRAME_COUNT)]
            content = windows_animation(frames, cursor.hotspot)
        else:
            content = windows_cursor(render(art), cursor.hotspot)
        contents[cursor.file] = content
    settings = json.dumps([percent, fill, edge]).encode()
    version = hashlib.sha256(settings + b"".join(contents.values())).hexdigest()[:20]
    folder = LIBRARY / ("custom-" + version)
    LIBRARY.mkdir(parents=True, exist_ok=True)
    if not folder.exists():
        with tempfile.TemporaryDirectory(dir=LIBRARY) as scratch:
            staging = Path(scratch) / "scheme"
            staging.mkdir()
            for filename, data in contents.items():
                (staging / filename).write_bytes(data)
            (staging / "settings.json").write_bytes(settings)
            try:
                staging.rename(folder)
            except FileExistsError:
                pass
    for cursor in CURSORS:
        path = folder / cursor.file
        if path.read_bytes() != contents[cursor.file]:
            raise OSError(f"光标文件校验失败：{path}")
        paths.append(path)
    return paths


def refresh(person, base_size, resize_system=False, native_paths=None, native_pixels=None):
    api = ctypes.WinDLL("user32", use_last_error=True)
    api.SystemParametersInfoW.argtypes = [win.UINT, win.UINT, win.LPVOID, win.UINT]
    if resize_system:
        # Windows 11 cursor base-size action. Update the runtime metric first,
        # then reload the selected custom images after the change in size.
        if not api.SystemParametersInfoW(0x2029, 0, base_size, 0):
            raise ctypes.WinError(ctypes.get_last_error())
    if not api.SystemParametersInfoW(0x57, 0, None, 2):  # SPI_SETCURSORS
        raise ctypes.WinError(ctypes.get_last_error())
    # Windows can retain its stock person cursor after reloading the scheme.
    if native_paths or (person and person.is_file()):
        api.LoadImageW.argtypes = [win.HANDLE, win.LPCWSTR, win.UINT, ctypes.c_int, ctypes.c_int, win.UINT]
        api.LoadImageW.restype = win.HANDLE
        api.SetSystemCursor.argtypes = [win.HANDLE, win.DWORD]
        # LR_DEFAULTSIZE can use a 32px metric even for a larger pointer.
        api.GetDpiForSystem.restype = win.UINT
        pixels = native_pixels or (base_size * api.GetDpiForSystem() + 48) // 96
        # OCR_* system cursor IDs in the same order as the Windows scheme.
        ids = (32512, 32651, 32650, 32514, 32515, 32513, 32631, 32648, 32645,
               32644, 32642, 32643, 32646, 32516, 32649, 32671, 32672)
        entries = zip(native_paths, ids, strict=True) if native_paths else [(person, 32672)]
        for path, cursor_id in entries:
            handle = api.LoadImageW(None, str(path), 2, pixels, pixels, 0x10)
            if not handle or not api.SetSystemCursor(handle, cursor_id):
                raise ctypes.WinError(ctypes.get_last_error())


def read_value(key, name):
    try:
        return winreg.QueryValueEx(key, name)
    except FileNotFoundError:
        return None


def activate(name, paths, save=False, base_size=32, native_pixels=None):
    if len(paths) != len(CURSORS) or not all(path.is_file() for path in paths):
        raise ValueError("光标文件不完整。")
    access = winreg.KEY_QUERY_VALUE | winreg.KEY_SET_VALUE
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ACTIVE_KEY, 0, access) as active, \
            winreg.CreateKeyEx(active, "Schemes", 0, access) as schemes:
        changes = [(active, c.role, winreg.REG_EXPAND_SZ, str(p)) for c, p in zip(CURSORS, paths)]
        old_size = (read_value(active, "CursorBaseSize") or (32,))[0]
        changes += [(active, "", winreg.REG_SZ, name), (active, "Scheme Source", winreg.REG_DWORD, 1),
                    (active, "CursorBaseSize", winreg.REG_DWORD, base_size)]
        if save:
            changes.append((schemes, name, winreg.REG_EXPAND_SZ, ",".join(map(str, paths))))
        before = []
        old_person = read_value(active, "Person")
        try:
            for key, label, kind, value in changes:
                previous = read_value(key, label)
                winreg.SetValueEx(key, label, 0, kind, value)
                before.append((key, label, previous))
            refresh(paths[-1], base_size, old_size != base_size, paths if native_pixels else None, native_pixels)
        except Exception:
            for key, label, previous in reversed(before):
                if previous is None:
                    winreg.DeleteValue(key, label)
                else:
                    winreg.SetValueEx(key, label, 0, previous[1], previous[0])
            refresh(Path(os.path.expandvars(old_person[0])) if old_person and old_person[0] else None,
                    old_size, old_size != base_size)
            raise


def last_settings():
    try:
        path = scheme_files(CUSTOM)[0].parent / "settings.json"
        percent, fill, edge = json.loads(path.read_text(encoding="utf-8"))
        if type(percent) is int and all(
                isinstance(c, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", c) for c in (fill, edge)):
            return max(MIN_PERCENT, min(MAX_PERCENT, percent)), fill, edge
    except (OSError, ValueError, TypeError):
        pass
    return DEFAULT


class Editor:
    def __init__(self, root):
        self.root = root
        root.title("纸白光标设置")
        box = ttk.Frame(root, padding=16)
        box.pack(fill="both", expand=True)
        percent, self.fill, self.edge = last_settings()
        self.percent = tk.IntVar(value=percent)
        self.preview = tk.Canvas(box, width=370, height=118, highlightthickness=0)
        self.preview.pack(fill="x")
        self.preview.bind("<Configure>", self.paint)
        size_row = ttk.Frame(box)
        size_row.pack(fill="x", pady=(12, 2))
        ttk.Label(size_row, text="大小").pack(side="left")
        self.size_label = ttk.Label(size_row)
        self.size_label.pack(side="right")
        slider = tk.Scale(box, from_=MIN_PERCENT, to=MAX_PERCENT, resolution=5, showvalue=False,
                          variable=self.percent, orient="horizontal", command=self.paint)
        slider.pack(fill="x")
        ttk.Label(box, text=f"{MIN_PERCENT}%–{MAX_PERCENT}%　·　100% 为纸白原寸").pack(anchor="w")
        colors = ttk.Frame(box)
        colors.pack(fill="x", pady=12)
        self.color_buttons = {}
        for attr, label in (("fill", "填色"), ("edge", "描边")):
            button = tk.Button(colors, command=lambda k=attr: self.pick(k), padx=7, pady=3)
            button.pack(side="left", padx=(0, 8))
            self.color_buttons[attr] = (button, label)
        actions = ttk.Frame(box)
        actions.pack(fill="x")
        ttk.Button(actions, text="应用到桌面", command=self.apply).pack(side="left")
        ttk.Button(actions, text="恢复纸白原版", command=self.restore).pack(side="left", padx=8)
        self.status = ttk.Label(box, text="可在浅色和深色背景上预览，再应用。")
        self.status.pack(anchor="w", pady=(10, 0))
        self.paint()

    def paint(self, *_):
        art = render(styled_art(CURSORS[0], self.percent.get(), self.fill, self.edge))
        base = canvas_size(self.percent.get())
        self.tiles = [ImageTk.PhotoImage(resize(art, size)) for size in (2 * base, base)]
        view = self.preview
        width = max(370, view.winfo_width())
        view.delete("all")
        for index, bg in enumerate(("#efefe9", "#282d2e")):
            left = index * width / 2
            view.create_rectangle(left, 0, left + width / 2, 118, fill=bg, outline=bg)
            view.create_image(left + 16, 3, image=self.tiles[0], anchor="nw")
            view.create_image(left + width * .32, 29, image=self.tiles[1], anchor="nw")
        self.size_label.configure(text=f"{self.percent.get()}%")
        for attr, (button, label) in self.color_buttons.items():
            color = getattr(self, attr)
            r, g, b = bytes.fromhex(color[1:])
            text = "#151515" if .299*r + .587*g + .114*b > 145 else "white"
            button.configure(text=f"{label}  {color}", bg=color, fg=text)

    def pick(self, attr):
        color = colorchooser.askcolor(getattr(self, attr), parent=self.root)[1]
        if color:
            setattr(self, attr, color.upper())
            self.paint()

    def apply(self):
        self.status.configure(text="正在生成 17 个光标…")
        self.root.update_idletasks()
        try:
            percent = self.percent.get()
            activate(CUSTOM, make_variant(percent, self.fill, self.edge),
                     save=True, base_size=canvas_size(percent))
            self.status.configure(text="已应用，可在鼠标属性中选择「纸白 · 自定义」。")
        except Exception as exc:
            self.status.configure(text="应用失败。")
            messagebox.showerror("纸白光标设置", str(exc), parent=self.root)

    def restore(self):
        try:
            activate(SCHEME, scheme_files(SCHEME))
            percent, self.fill, self.edge = DEFAULT
            self.percent.set(percent)
            self.paint()
            self.status.configure(text="已恢复「纸白 · 圆角」。")
        except Exception as exc:
            messagebox.showerror("纸白光标设置", str(exc), parent=self.root)


if __name__ == "__main__":
    root = tk.Tk()
    Editor(root)
    root.mainloop()
