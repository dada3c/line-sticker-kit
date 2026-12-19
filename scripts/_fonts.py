"""預覽圖用的字型：依序找這台機器上有的中文字型，都沒有就用 Pillow 內建字型（中文會變方框，只影響預覽標籤，不影響貼圖本身）。"""
import os
from PIL import ImageFont

CANDIDATES = [
    "/System/Library/Fonts/STHeiti Medium.ttc",                     # macOS
    "/System/Library/Fonts/PingFang.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",       # Linux
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
    "C:/Windows/Fonts/msjh.ttc",                                    # Windows
    "C:/Windows/Fonts/msyh.ttc",
]


def load(size):
    for p in CANDIDATES:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except OSError:
                continue
    try:
        return ImageFont.load_default(size)
    except TypeError:
        return ImageFont.load_default()
