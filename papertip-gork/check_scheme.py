"""Check the Windows pointer panel's whole-scheme loading pattern."""

import ctypes
import sys
from ctypes import wintypes
from pathlib import Path

from compose import CURSORS


def check_scheme(folder, pixels=None):
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    load = user32.LoadCursorFromFileW
    load.argtypes = [wintypes.LPCWSTR]
    load.restype = wintypes.HANDLE
    load_sized = user32.LoadImageW
    load_sized.argtypes = [wintypes.HANDLE, wintypes.LPCWSTR, wintypes.UINT,
                           ctypes.c_int, ctypes.c_int, wintypes.UINT]
    load_sized.restype = wintypes.HANDLE
    destroy = user32.DestroyCursor
    destroy.argtypes = [wintypes.HANDLE]
    handles = []
    try:
        for cursor in CURSORS:
            path = (folder / cursor.file).with_suffix(".ani")
            handle = load(str(path)) if pixels is None else load_sized(None, str(path), 2, pixels, pixels, 0x10)
            if not handle:
                raise OSError(f"{path.name}: {ctypes.WinError(ctypes.get_last_error())}")
            handles.append(handle)
    finally:
        for handle in handles:
            destroy(handle)


if __name__ == "__main__":
    check_scheme(Path(sys.argv[1]).resolve())
    print("Windows loaded all 17 cursors together.")
