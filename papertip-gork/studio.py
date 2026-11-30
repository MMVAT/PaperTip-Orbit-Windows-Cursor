"""Windows editor for PaperTip and Gork's separate sizes and palettes."""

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

from compose import (Animation, BADGES, CURSORS, GRAPHITE, PAPER, PRODUCT, SOURCES, color_companion,
                     companion_layer, main_glyph, original_pointer_mask, read_motion, resize)
from check_scheme import check_scheme
from customize import MAX_PERCENT, MIN_PERCENT, activate, canvas_size, scheme_files


NAME = "PaperTip-Gork · 自定义"
LOCAL = Path(os.environ["LOCALAPPDATA"])
MOTIONS = LOCAL / "GrokBot-CursorStudy-v2/v4.2/Soft-Pointer/Motions"
LIBRARY = LOCAL / "Microsoft/Windows/Cursors/PaperTip-Gork"
OFFSET_LIMIT = 8  # Logical pixels, before Windows display scaling.
MAX_OUTLINE = 200
COLOR_FIELDS = (("pointer_edge", "光标边缘"), ("pointer_fill", "光标内部"),
                ("bot_edge", "Gork 边缘"), ("bot_fill", "Gork 内部"), ("eyes", "眼睛"))


def parse_hex(text):
    digits = text.strip().removeprefix("#")
    if not re.fullmatch(r"(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})", digits):
        return None
    if len(digits) == 3:
        digits = "".join(ch * 2 for ch in digits)
    return "#" + digits.upper()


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

    def __post_init__(self):
        if type(self.text_outline) is not bool:
            raise ValueError("文本选择描边须为开启或关闭。")
        for size in (self.pointer_size, self.bot_size):
            if type(size) is not int or not MIN_PERCENT <= size <= MAX_PERCENT:
                raise ValueError("大小须在 80% 至 200% 之间。")
        if not all(re.fullmatch(r"#[0-9a-fA-F]{6}", getattr(self, k)) for k, _ in COLOR_FIELDS):
            raise ValueError("颜色须为六位十六进制色值。")
        if any(type(v) is not int or abs(v) > OFFSET_LIMIT for v in (self.bot_x, self.bot_y)):
            raise ValueError(f"位置偏移须为 -{OFFSET_LIMIT} 至 +{OFFSET_LIMIT} 的整数像素。")
        if any(type(v) is not int or not 0 <= v <= MAX_OUTLINE for v in (self.pointer_outline, self.bot_outline)):
            raise ValueError(f"描边粗细须在 0% 至 {MAX_OUTLINE}% 之间。")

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


class Layout:
    def __init__(self, cursor, settings, mask):
        self.settings = settings
        self.grid = 2 * settings.base
        self.bot_pixels = round(64 * settings.bot_size / 100)
        glyph_pixels = round(64 * settings.pointer_size / 100)
        self.compact = cursor.role not in ("Arrow", "AppStarting", *BADGES)
        self.mask = None if cursor.role == "Wait" else mask
        use_outline = cursor.role != "IBeam" or settings.text_outline
        self.bot_outline = settings.bot_outline if use_outline else 0
        self.glyph = main_glyph(cursor, settings.pointer_fill, settings.pointer_edge, glyph_pixels,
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
        subject = color_companion(source, s.bot_fill, s.eyes)
        bot = companion_layer(subject, self.mask, self.compact, s.bot_edge, pixels=self.bot_pixels,
                              outline_percent=self.bot_outline)
        result = Image.new("RGBA", (self.grid, self.grid))
        result.alpha_composite(bot, self.bot_xy)
        if self.glyph is not None:
            result.alpha_composite(self.glyph, self.glyph_xy)
        return result


def make_variant(settings, progress, source=MOTIONS, library=LIBRARY):
    library.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=library) as tmp:
        stage = Path(tmp) / "scheme"
        stage.mkdir()
        saved = json.dumps(asdict(settings), sort_keys=True).encode()
        (stage / "settings.json").write_bytes(saved)
        digest = hashlib.sha256(saved)
        selected = {}
        names = []
        for idx, cursor in enumerate(CURSORS, start=1):
            progress(f"正在生成 {idx}/17 · {cursor.name}")
            motion_name = SOURCES[cursor.role]
            if motion_name not in selected:
                original = read_motion(source, cursor.role)
                if cursor.role == "Arrow":
                    mask = original_pointer_mask(original.frames[0])
                if cursor.role not in ("AppStarting", "Wait", "IBeam"):
                    original = original.share_similar_frames(128 if cursor.role == "Arrow" else 18)
                selected[motion_name] = original
            motion = selected[motion_name]
            layout = Layout(cursor, settings, mask)
            animation = Animation([layout.frame(frame) for frame in motion.frames], motion.sequence, motion.rates)
            sizes = tuple(sorted({32, 48, 64, settings.base}, reverse=True))
            content = animation.encode(layout.hotspot, layout.grid, sizes=sizes)
            filename = Path(cursor.file).with_suffix(".ani").name
            (stage / filename).write_bytes(content)
            digest.update(hashlib.sha256(content).digest())
            names.append(filename)
        progress("正在验证 17 个光标能否同时加载…")
        check_scheme(stage)
        check_scheme(stage, pixels=settings.base)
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
        self.canvas = tk.Canvas(box, width=520, height=182, highlightthickness=0)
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
            col = index if index < 2 else index - 2
            row = 0 if index < 2 else 1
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
        for key, (button, _) in self.swatches.items():
            color = getattr(self.settings, key)
            r, g, b = bytes.fromhex(color[1:])
            fg = "#141819" if .299*r + .587*g + .114*b > 145 else "white"
            button.configure(fg=fg, bg=color, activebackground=color,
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
        invalid = [label for key, label in COLOR_FIELDS if parse_hex(self.hex_fields[key][0].get()) is None]
        if invalid:
            self.hex_hint.configure(text=f"{'、'.join(invalid)}：请输入 3 位或 6 位 HEX 色值。", foreground="#A32B28")
        else:
            self.hex_hint.configure(text="HEX 色值可直接粘贴，例如 #FAFAF5 或 #ABC。", foreground="#505658")

    def edit_hex(self, key):
        var, entry = self.hex_fields[key]
        color = parse_hex(var.get())
        border = "#A32B28" if color is None else "#9A9A9A"
        entry.configure(highlightbackground=border, highlightcolor=border if color is None else "#336EA9")
        if color is not None:
            self.update(key, color)
        self.hex_feedback()

    def finish_hex(self, key):
        var, _ = self.hex_fields[key]
        color = parse_hex(var.get())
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
        color = colorchooser.askcolor(getattr(self.settings, key), parent=self.root,
                                      title=dict(COLOR_FIELDS)[key])[1]
        if color:
            self.hex_fields[key][0].set(color.upper())

    def draw(self):
        if not hasattr(self, "layout"):
            return
        frame = self.layout.frame(self.motion.frames[self.motion.sequence[self.step]])
        self.tiles = [ImageTk.PhotoImage(resize(frame, n)) for n in (self.settings.base * 2, self.settings.base)]
        c = self.canvas
        w = max(520, c.winfo_width())
        c.delete("all")
        for i, (bg, fg) in enumerate((("#F1F1EA", "#353B3D"), ("#282D30", "#E0E4DF"))):
            x = i*w/2
            c.create_rectangle(x, 0, x+w/2, 182, fill=bg, outline="")
            cx, cy = self.layout.preview_center
            for tile, column, scale in zip(self.tiles, (.16, .37), (1, .5)):
                c.create_image(x+w*column-cx*scale, 81-cy*scale, anchor="nw", image=tile)
            c.create_text(x+w*.16, 170, text="2×", fill=fg)
            c.create_text(x+w*.37, 170, text="原寸", fill=fg)

    def tick(self):
        self.draw()
        delay = round(1000*self.motion.rates[self.step]/60)
        self.step = (self.step+1) % len(self.motion.sequence)
        self.tick_id = self.root.after(delay, self.tick)

    def apply(self):
        if self.busy:
            return
        for key, (var, entry) in self.hex_fields.items():
            if parse_hex(var.get()) is None:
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
                paths = make_variant(settings, lambda text: self.events.put(("progress", text)))
                activate(NAME, paths, save=True, base_size=settings.base)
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
    root = tk.Tk()
    try:
        Editor(root)
    except Exception as exc:
        messagebox.showerror(f"无法打开 {PRODUCT}", str(exc), parent=root)
        root.destroy()
    else:
        root.mainloop()
