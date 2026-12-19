#!/usr/bin/env python3
"""純色底去背（生圖工具不支援透明背景時的備援）。

從畫布四邊往內，把跟背景色相近、而且連到邊緣的區域變透明；角色內部同色的區塊不會被挖掉。
背景色預設取左上角那一點，也可以用 --color 指定。不覆寫既有輸出。
去背後一定要放大檢查邊緣有沒有殘色。

用法：python3 scripts/key_bg.py --in raw/01.png --out originals/v1/01.png [--color FF00FF] [--thresh 90]
"""
import argparse
import os
import sys
from PIL import Image, ImageDraw


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--color", help="背景色 RRGGBB；不給就取左上角")
    ap.add_argument("--thresh", type=int, default=90, help="顏色容許差（RGB 三個通道差的總和），殘邊多就調大")
    a = ap.parse_args()
    if os.path.exists(a.out):
        sys.exit(f"已存在，不覆寫：{a.out}")
    im = Image.open(a.src).convert("RGBA")
    w, h = im.size
    px = im.load()
    key = tuple(int(a.color[i:i + 2], 16) for i in (0, 2, 4)) if a.color else px[0, 0][:3]
    near = lambda p: p[3] and sum(abs(p[i] - key[i]) for i in range(3)) <= a.thresh
    step = max(1, min(w, h) // 200)
    border = [(x, y) for x in range(0, w, step) for y in (0, h - 1)] + [(x, y) for y in range(0, h, step) for x in (0, w - 1)]
    seeds = 0
    for xy in border:
        if near(px[xy]):
            ImageDraw.floodfill(im, xy, (0, 0, 0, 0), thresh=a.thresh)
            seeds += 1
    if not seeds:
        sys.exit("邊緣找不到背景色，沒有輸出；請用 --color 指定背景色")
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    im.save(a.out, "PNG")
    alpha = im.getchannel("A")
    clear = sum(1 for v in alpha.getdata() if v == 0)
    print(f"✓ {a.out}  背景色 #{'%02X%02X%02X' % key}  透明比例 {clear / (w * h):.0%}")


if __name__ == "__main__":
    main()
