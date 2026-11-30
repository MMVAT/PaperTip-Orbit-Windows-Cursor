"""Render a local GIF from the last applied PaperTip-Gork custom scheme."""

import json
from bisect import bisect_right
from itertools import accumulate

from compose import Animation, CURSORS, ROOT
from customize import scheme_files
from preview_states import render_plate
from studio import NAME, Settings


def sample_frames(motion, times):
    ends = list(accumulate(motion.rates))
    return [motion.frames[motion.sequence[bisect_right(ends, tick % ends[-1])]] for tick in times]


def main():
    paths = scheme_files(NAME)
    settings = Settings(**json.loads((paths[0].parent / "settings.json").read_text(encoding="utf-8")))
    # 11.2 seconds covers three full busy cycles and eight text cycles.
    # Windows ANI delays are measured in sixtieths of a second.
    times = range(0, 672, 3)
    tiles = {}
    for cursor, path in zip(CURSORS, paths, strict=True):
        motion = Animation.read(path, size=None)
        tiles[cursor.role] = sample_frames(motion, times)
    dest = ROOT / "dist" / "installed-cursor-states.gif"
    render_plate(tiles, dest, duration_ms=50, logical_size=settings.base)
    print(dest)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as exc:
        raise SystemExit(f"无法读取「{NAME}」。请先在调节器中点「应用到桌面」。\n{exc}") from exc
