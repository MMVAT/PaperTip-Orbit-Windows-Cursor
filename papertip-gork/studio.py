"""Windows editor for PaperTip and Gork's separate sizes and palettes."""

import ctypes
import hashlib
import json
import os
import re
import tempfile
import tkinter as tk
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from queue import Empty, Queue
from threading import Thread
from tkinter import colorchooser, messagebox, ttk

from PIL import Image, ImageTk

from compose import (Animation, BADGES, CURSORS, GRAPHITE, PAPER, POINTER_MOTIONS, PRODUCT,
                     companion_layer, default_motions, main_glyph, original_pointer_mask, read_motion)
from check_scheme import check_scheme
from customize import MAX_PERCENT, MIN_PERCENT, activate, canvas_size, scheme_files


NAME = "PaperTip-Gork · 自定义"
LOCAL = Path(os.environ["LOCALAPPDATA"])
MOTIONS = default_motions()
LIBRARY = LOCAL / "Microsoft/Windows/Cursors/PaperTip-Gork"
OFFSET_LIMIT = 8  # Logical pixels, before Windows display scaling.
MAX_OUTLINE = 200
COLOR_FIELDS = (("pointer_edge", "光标边缘"), ("pointer_fill", "光标内部"), ("eyes", "眼睛"),
                ("bot_edge", "Gork 边缘"), ("bot_inner_color", "Gork 内缘"), ("bot_fill", "Gork 内部"))


def parse_hex(text):
    digits = text.strip().removeprefix("#")
    if not re.fullmatch(r"(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})", digits):
        return None
    if len(digits) == 3:
        digits = "".join(ch * 2 for ch in digits)
    return "#" + digits.upper()


def field_color(key, text):
    if key == "bot_inner_color" and not text.strip():
        return ""  # Follow the natural transition between the outline and fill.
    return parse_hex(text)


@dataclass(frozen=True)
class Settings:
    pointer_size: int = 100
    bot_size: int = 100
    pointer_edge: str = GRAPHITE
    pointer_fill: str = PAPER
    bot_edge: str = GRAPHITE
    bot_fill: str = PAPER
    eyes: str = GRAPHITE
    bot_x: int = 0
    bot_y: int = 0
    pointer_outline: int = 100
    bot_outline: int = 100
    text_outline: bool = False
    bot_inner_width: int = 100
    bot_inner_color: str = ""

    def __post_init__(self):
        if type(self.text_outline) is not bool:
            raise ValueError("文本选择描边须为开启或关闭。")
        for size in (self.pointer_size, self.bot_size):
            if type(size) is not int or not MIN_PERCENT <= size <= MAX_PERCENT:
                raise ValueError("大小须在 80% 至 200% 之间。")
        for key, _ in COLOR_FIELDS:
            color = getattr(self, key)
            if key == "bot_inner_color" and color == "":
                continue
            if not isinstance(color, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
                raise ValueError("颜色须为六位十六进制色值。")
        if any(type(v) is not int or abs(v) > OFFSET_LIMIT for v in (self.bot_x, self.bot_y)):
            raise ValueError(f"位置偏移须为 -{OFFSET_LIMIT} 至 +{OFFSET_LIMIT} 的整数像素。")
        if any(type(v) is not int or not 0 <= v <= MAX_OUTLINE
               for v in (self.pointer_outline, self.bot_outline, self.bot_inner_width)):
            raise ValueError(f"描边粗细和内缘过渡宽度须在 0% 至 {MAX_OUTLINE}% 之间。")

    @property
    def original_base(self):
        return canvas_size(max(self.pointer_size, self.bot_size))

    @property
    def base(self):
        # Allocate enough space for both layers at Windows' 16 px size steps.
        needed = self.original_base + max(abs(self.bot_x), abs(self.bot_y))
        return ((needed + 15) // 16) * 16


def last_settings():
    try:
        saved = scheme_files(NAME)[0].parent / "settings.json"
        return Settings(**json.loads(saved.read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError):
        return Settings()


def desktop_pixels(base):
    user32 = ctypes.windll.user32
    context = user32.SetThreadDpiAwarenessContext
    context.argtypes = [ctypes.c_void_p]
    context.restype = ctypes.c_void_p
    previous = context(-2)  # SYSTEM_AWARE, including when called from a build worker.
    try:
        return min(256, (base * user32.GetDpiForSystem() + 48) // 96)
    finally:
        if previous:
            context(previous)


class Layout:
    def __init__(self, cursor, settings, mask):
        self.settings = settings
        self.grid = 2 * settings.base
        self.bot_pixels = round(64 * settings.bot_size / 100)
        glyph_pixels = round(64 * settings.pointer_size / 100)
        self.compact = cursor.role not in ("Arrow", "AppStarting", *BADGES)
        self.mask = mask if cursor.role in POINTER_MOTIONS else None
        use_outline = cursor.role != "IBeam" or settings.text_outline
        self.bot_outline = settings.bot_outline if use_outline else 0
        self.glyph = main_glyph(cursor, settings.pointer_fill, settings.pointer_edge, 2 * glyph_pixels,
                                outline_percent=settings.pointer_outline if use_outline else 0)
        # The two transparent layers share an anchor just under the notch (or
        # near the working glyph). Scaling one layer around it keeps both in bounds.
        anchor = (26, 39) if not self.compact else (43, 44)
        if self.glyph is None:
            anchor = (32, 32)
        original_grid = 2 * settings.original_base
        dx, dy = 2 * settings.bot_x, 2 * settings.bot_y
        left, top = max(0, -dx), max(0, -dy)
        def offset(pixels):
            return tuple(pad + round((original_grid - pixels) * coord / 64)
                         for coord, pad in zip(anchor, (left, top)))
        bx, by = offset(self.bot_pixels)
        self.bot_xy = (bx + dx, by + dy)
        self.glyph_xy = offset(glyph_pixels)
        self.preview_center = (left + original_grid // 2, top + original_grid // 2)
        self.hotspot = self.preview_center if self.glyph is None else tuple(
            start + round(coord * glyph_pixels / 32) for start, coord in zip(self.glyph_xy, cursor.hotspot))

    def frame(self, source):
        s = self.settings
        bot = companion_layer(source, self.mask, self.compact, s.bot_edge, pixels=2 * self.bot_pixels,
                              outline_percent=self.bot_outline, centered=self.glyph is None,
                              colors=(s.bot_fill, s.eyes), inner_width=s.bot_inner_width,
                              inner_color=s.bot_inner_color)
        result = Image.new("RGBA", (2 * self.grid, 2 * self.grid))
        result.alpha_composite(bot, tuple(2 * v for v in self.bot_xy))
        if self.glyph is not None:
            result.alpha_composite(self.glyph, tuple(2 * v for v in self.glyph_xy))
        return result


def make_variant(settings, progress, source=MOTIONS, library=LIBRARY, native_pixels=None):
    native_pixels = native_pixels or desktop_pixels(settings.base)
    sizes = tuple(sorted({32, 48, 64, 96, 128, settings.base, native_pixels, 2 * settings.base}, reverse=True))
    library.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=library) as tmp:
        stage = Path(tmp) / "scheme"
        stage.mkdir()
        saved = json.dumps(asdict(settings), sort_keys=True).encode()
        (stage / "settings.json").write_bytes(saved)
        digest = hashlib.sha256(saved)
        names = []
        for idx, cursor in enumerate(CURSORS, start=1):
            progress(f"正在生成 {idx}/17 · {cursor.name}")
            motion = read_motion(source, cursor.role, for_export=True)
            if cursor.role == "Arrow":
                mask = original_pointer_mask(motion.frames[0])
            layout = Layout(cursor, settings, mask)
            animation = Animation([layout.frame(frame) for frame in motion.frames], motion.sequence, motion.rates)
            content = animation.encode(layout.hotspot, layout.grid, sizes=sizes)
            filename = Path(cursor.file).with_suffix(".ani").name
            (stage / filename).write_bytes(content)
            digest.update(hashlib.sha256(content).digest())
            names.append(filename)
        progress("正在验证 17 个光标能否同时加载…")
        check_scheme(stage)
        check_scheme(stage, pixels=native_pixels)
        folder = library / ("custom-" + digest.hexdigest()[:20])
        try:
            stage.rename(folder)
        except FileExistsError:
            if not all((folder / n).read_bytes() == (stage / n).read_bytes() for n in [*names, "settings.json"]):
                raise OSError("已有方案文件与此次生成的内容不一致。")
        return [folder / n for n in names]


class Editor:
    def __init__(self, root):
        self.root = root
        self.view_scale = root.winfo_fpixels("1i") / 96
        root.title(f"{PRODUCT} · 光标调节器")
        self.settings = last_settings()
        self.preview_roles = {c.role: c for c in CURSORS if c.role in ("Arrow", "IBeam")}
        self.preview_motions = {role: read_motion(MOTIONS, role) for role in self.preview_roles}
        self.preview_role = tk.StringVar(value="Arrow")
        self.motion = self.preview_motions["Arrow"]
        self.mask = original_pointer_mask(self.motion.frames[0])
        self.events = Queue()
        self.busy = False
        self.controls = []
        self.scales = {}
        self.swatches = {}
        self.hex_fields = {}
        self.step = 0
        self.tick_id = None
        box = ttk.Frame(root, padding=16)
        box.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(box, width=round(520 * self.view_scale),
                                height=round(182 * self.view_scale), highlightthickness=0)
        self.canvas.pack(fill="x")
        self.canvas.bind("<Configure>", lambda _: self.draw())
        preview_bar = ttk.Frame(box)
        preview_bar.pack(fill="x", pady=(5, 0))
        ttk.Label(preview_bar, text="预览").pack(side="left")
        for role, cursor in self.preview_roles.items():
            ttk.Radiobutton(preview_bar, text=cursor.name, value=role, variable=self.preview_role,
                            command=self.switch_preview).pack(side="left", padx=(6, 0))
        self.text_outline = tk.BooleanVar(value=self.settings.text_outline)
        toggle = ttk.Checkbutton(preview_bar, text="文本选择使用描边", variable=self.text_outline,
                                 command=self.toggle_text_outline)
        toggle.pack(side="right")
        self.controls.append(toggle)
        for key, label, low, high, step, unit in (
            ("pointer_size", "光标大小", MIN_PERCENT, MAX_PERCENT, 5, "%"),
            ("bot_size", "Gork 大小", MIN_PERCENT, MAX_PERCENT, 5, "%"),
            ("pointer_outline", "光标描边粗细", 0, MAX_OUTLINE, 5, "%"),
            ("bot_outline", "Gork 描边粗细", 0, MAX_OUTLINE, 5, "%"),
            ("bot_inner_width", "Gork 内缘过渡", 0, MAX_OUTLINE, 5, "%"),
            ("bot_x", "Gork 左右", -OFFSET_LIMIT, OFFSET_LIMIT, 1, " px"),
            ("bot_y", "Gork 上下", -OFFSET_LIMIT, OFFSET_LIMIT, 1, " px"),
        ):
            line = ttk.Frame(box)
            line.pack(fill="x", pady=(8, 0))
            ttk.Label(line, text=label, width=12).pack(side="left")
            variable = tk.IntVar(value=getattr(self.settings, key))
            scale = tk.Scale(line, from_=low, to=high, resolution=step, showvalue=False,
                             variable=variable, orient="horizontal", highlightthickness=0,
                             command=lambda v, k=key: self.update(k, int(float(v))))
            scale.pack(side="left", fill="x", expand=True)
            value = ttk.Label(line, width=6, anchor="e")
            value.pack(side="left")
            self.scales[key] = (variable, value, unit)
            self.controls.append(scale)
        palette = ttk.Frame(box)
        palette.pack(fill="x", pady=(12, 8))
        self.hex_hint = ttk.Label(palette)
        for index, (key, label) in enumerate(COLOR_FIELDS):
            row, col = divmod(index, 3)
            cell = ttk.Frame(palette)
            cell.grid(row=row, column=col, sticky="ew", padx=(0, 5), pady=2)
            button = tk.Button(cell, text=label, command=lambda k=key: self.pick(k), relief="groove",
                               bd=1, padx=5, pady=4, cursor="hand2")
            button.pack(side="left", fill="x", expand=True)
            var = tk.StringVar(value=getattr(self.settings, key))
            entry = tk.Entry(cell, textvariable=var, width=9, highlightthickness=1)
            entry.pack(side="left", padx=(3, 0))
            self.hex_fields[key] = (var, entry)
            var.trace_add("write", lambda *_, k=key: self.edit_hex(k))
            entry.bind("<Return>", lambda _, k=key: self.finish_hex(k))
            entry.bind("<FocusOut>", lambda _, k=key: self.finish_hex(k))
            palette.columnconfigure(col, weight=1)
            self.swatches[key] = (button, label)
            self.controls.extend((button, entry))
        self.hex_hint.grid(row=2, column=0, columnspan=3, sticky="w", pady=(4, 0))
        self.hex_feedback()
        bar = ttk.Frame(box)
        bar.pack(fill="x", pady=(5, 0))
        for label, command in (("应用到桌面", self.apply), ("白色配色", lambda: self.preset(True)),
                               ("深色配色", lambda: self.preset(False)), ("位置归零", self.reset_position)):
            btn = ttk.Button(bar, text=label, command=command)
            btn.pack(side="left", padx=(0, 6))
            self.controls.append(btn)
        self.status = ttk.Label(box, text="预览确认后，点「应用到桌面」。")
        self.status.pack(anchor="w", pady=(10, 0))
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.sync()
        self.tick()

    def sync(self):
        for key, (var, label, unit) in self.scales.items():
            v = getattr(self.settings, key)
            var.set(v)
            label.configure(text=f"{v:+d}{unit}" if unit == " px" and v else f"{v}{unit}")
        for key, (button, label) in self.swatches.items():
            color = getattr(self.settings, key)
            if not color:
                edge = bytes.fromhex(self.settings.bot_edge[1:])
                fill = bytes.fromhex(self.settings.bot_fill[1:])
                color = "#" + bytes((a + b) // 2 for a, b in zip(edge, fill)).hex()
                label += "·自动"
            r, g, b = bytes.fromhex(color[1:])
            fg = "#141819" if .299*r + .587*g + .114*b > 145 else "white"
            button.configure(text=label, fg=fg, bg=color, activebackground=color,
                             activeforeground=fg)
        self.layout = Layout(self.preview_roles[self.preview_role.get()], self.settings, self.mask)
        self.draw()

    def switch_preview(self):
        if self.tick_id is not None:
            self.root.after_cancel(self.tick_id)
        self.motion = self.preview_motions[self.preview_role.get()]
        self.step = 0
        self.sync()
        self.tick()

    def toggle_text_outline(self):
        self.settings = replace(self.settings, text_outline=self.text_outline.get())
        self.preview_role.set("IBeam")
        self.switch_preview()

    def hex_feedback(self):
        invalid = [label for key, label in COLOR_FIELDS if field_color(key, self.hex_fields[key][0].get()) is None]
        if invalid:
            self.hex_hint.configure(text=f"{'、'.join(invalid)}：请输入 3 位或 6 位 HEX 色值。", foreground="#A32B28")
        else:
            self.hex_hint.configure(text="可粘贴 #FAFAF5 或 #ABC。Gork 内缘留空即为自动配色。", foreground="#505658")

    def edit_hex(self, key):
        var, entry = self.hex_fields[key]
        color = field_color(key, var.get())
        border = "#A32B28" if color is None else "#9A9A9A"
        entry.configure(highlightbackground=border, highlightcolor=border if color is None else "#336EA9")
        if color is not None:
            self.update(key, color)
        self.hex_feedback()

    def finish_hex(self, key):
        var, _ = self.hex_fields[key]
        color = field_color(key, var.get())
        if color is not None and color != var.get():
            var.set(color)

    def update(self, key, value):
        if getattr(self.settings, key) != value:
            self.settings = replace(self.settings, **{key: value})
            self.sync()

    def preset(self, white):
        defaults = Settings()
        self.settings = replace(self.settings, **{key: getattr(defaults, key) for key, _ in COLOR_FIELDS})
        if not white:
            self.settings = replace(self.settings, bot_edge=PAPER, bot_fill="#1F2122", eyes="#FFFFFF")
        for key, (var, _) in self.hex_fields.items():
            var.set(getattr(self.settings, key))
        self.sync()

    def reset_position(self):
        self.settings = replace(self.settings, bot_x=0, bot_y=0)
        self.sync()

    def pick(self, key):
        color = colorchooser.askcolor(self.swatches[key][0].cget("bg"), parent=self.root,
                                      title=dict(COLOR_FIELDS)[key])[1]
        if color:
            self.hex_fields[key][0].set(color.upper())

    def draw(self):
        if not hasattr(self, "layout"):
            return
        frame = self.layout.frame(self.motion.frames[self.motion.sequence[self.step]])
        actual = round(self.settings.base * self.view_scale)
        self.tiles = [ImageTk.PhotoImage(frame.resize((n, n), Image.Resampling.HAMMING))
                      for n in (actual * 2, actual)]
        c = self.canvas
        w = max(round(520 * self.view_scale), c.winfo_width())
        c.delete("all")
        for i, (bg, fg) in enumerate((("#F1F1EA", "#353B3D"), ("#282D30", "#E0E4DF"))):
            x = i*w/2
            c.create_rectangle(x, 0, x+w/2, 182 * self.view_scale, fill=bg, outline="")
            cx, cy = self.layout.preview_center
            for tile, column, scale in zip(self.tiles, (.16, .37), (1, .5)):
                c.create_image(x+w*column-cx*scale*self.view_scale, (81-cy*scale)*self.view_scale,
                               anchor="nw", image=tile)
            c.create_text(x+w*.16, 170*self.view_scale, text="2×", fill=fg)
            c.create_text(x+w*.37, 170*self.view_scale, text="原寸", fill=fg)

    def tick(self):
        self.draw()
        delay = round(1000*self.motion.rates[self.step]/60)
        self.step = (self.step+1) % len(self.motion.sequence)
        self.tick_id = self.root.after(delay, self.tick)

    def apply(self):
        if self.busy:
            return
        for key, (var, entry) in self.hex_fields.items():
            if field_color(key, var.get()) is None:
                entry.focus_set()
                entry.selection_range(0, "end")
                return
            self.finish_hex(key)
        self.busy = True
        for control in self.controls:
            control.configure(state="disabled")
        settings = self.settings
        def work():
            try:
                pixels = desktop_pixels(settings.base)
                paths = make_variant(settings, lambda text: self.events.put(("progress", text)), native_pixels=pixels)
                activate(NAME, paths, save=True, base_size=settings.base, native_pixels=pixels)
                self.events.put(("done", f"已应用「{NAME}」。"))
            except Exception as exc:
                self.events.put(("error", str(exc)))
        Thread(target=work, daemon=False).start()
        self.poll()

    def poll(self):
        while True:
            try:
                kind, text = self.events.get_nowait()
            except Empty:
                self.root.after(100, self.poll)
                return
            self.status.configure(text=text)
            if kind != "progress":
                self.busy = False
                for control in self.controls:
                    control.configure(state="normal")
                if kind == "error":
                    messagebox.showerror("应用失败", text, parent=self.root)
                return

    def close(self):
        if self.busy:
            self.status.configure(text="正在应用光标，完成后即可关闭。")
            return
        self.root.after_cancel(self.tick_id)
        self.root.destroy()


if __name__ == "__main__":
    ctypes.windll.user32.SetProcessDPIAware()
    root = tk.Tk()
    try:
        Editor(root)
    except Exception as exc:
        messagebox.showerror(f"无法打开 {PRODUCT}", str(exc), parent=root)
        root.destroy()
    else:
        root.mainloop()
