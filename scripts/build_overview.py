#!/usr/bin/env python3
"""把某套的原圖排成淺色底／深色底總覽，並輸出每張的透明通道檢查。原圖不動、不覆寫既有輸出。

每張用哪一版照 選用版本.json（沒有這個檔或沒列到的編號就用 v1）。

用法：python3 scripts/build_overview.py --set output/<ip>/<套名>01 [--ver v1] [--table 動作表.json] [--outdir originals]
"""
import argparse
import json
import os
import sys
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _fonts import load  # noqa: E402


def clean(im, thr=16):
    r, g, b, a = im.split()
    return Image.merge("RGBA", (r, g, b, a.point(lambda v: 0 if v < thr else v)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", required=True, help="套組資料夾")
    ap.add_argument("--ver", default="v1", help="總覽檔的版本號")
    ap.add_argument("--table", default="動作表.json")
    ap.add_argument("--outdir", default="originals")
    a = ap.parse_args()
    here = os.path.abspath(a.set)
    title = os.path.basename(here)
    items = json.load(open(os.path.join(here, a.table), encoding="utf-8"))
    pp = os.path.join(here, "選用版本.json")
    pick = json.load(open(pp, encoding="utf-8")) if a.outdir == "originals" and os.path.exists(pp) else {}
    tag = "整套總覽" if a.outdir == "originals" else "樣張總覽"
    outs = {k: os.path.join(here, f) for k, f in (
        ("light", f"{tag}-{a.ver}.jpg"), ("dark", f"{tag}-深色底-{a.ver}.jpg"), ("check", f"{tag}-檢查-{a.ver}.json"))}
    for p in outs.values():
        if os.path.exists(p):
            sys.exit(f"已存在，不覆寫：{p}（請改 --ver）")

    CELL, LAB, PAD, COLS = 420, 64, 18, 4
    rows = (len(items) + COLS - 1) // COLS
    W = COLS * CELL + (COLS + 1) * PAD
    H = 110 + rows * (CELL + LAB) + (rows + 1) * PAD
    fn, ft = load(34), load(50)
    themes = {"light": ((246, 242, 234), (255, 255, 255), (60, 40, 30)),
              "dark": ((30, 33, 40), (52, 57, 68), (235, 235, 235))}
    sheets = {}
    for k, (bg, cell, fg) in themes.items():
        s = Image.new("RGB", (W, H), bg)
        ImageDraw.Draw(s).text((PAD, 30), f"{title}｜{len(items)} 張 {a.ver}（{'深色' if k == 'dark' else '淺色'}底）", font=ft, fill=fg)
        sheets[k] = s

    checks = []
    for i, x in enumerate(items):
        nn = f"{x['index']:02d}"
        ver = pick.get(nn, "v1")
        path = os.path.join(here, a.outdir, ver, f"{nn}.png")
        r, c = divmod(i, COLS)
        cx = PAD + c * (CELL + PAD)
        cy = 110 + PAD + r * (CELL + LAB + PAD)
        rec = {"index": x["index"], "text": x["text"], "version": ver, "file": os.path.relpath(path, here)}
        im = None
        if os.path.exists(path):
            raw = Image.open(path)
            rec.update(mode=raw.mode, size=list(raw.size), has_alpha=raw.mode in ("RGBA", "LA"))
            im = clean(raw.convert("RGBA"))
            bbox = im.getchannel("A").getbbox()
            if bbox:
                m = [bbox[0], bbox[1], im.width - bbox[2], im.height - bbox[3]]
                rec.update(bbox=list(bbox), margins=m, touches_edge=min(m) == 0)
                im = im.crop(bbox)
                im.thumbnail((CELL - 24, CELL - 24), Image.Resampling.LANCZOS)
            else:
                rec["empty"] = True
                im = None
        else:
            rec["missing"] = True
        checks.append(rec)
        for k, (bg, cell, fg) in themes.items():
            d = ImageDraw.Draw(sheets[k])
            d.rounded_rectangle((cx, cy, cx + CELL, cy + CELL + LAB), 16, fill=cell)
            if im is not None:
                sheets[k].paste(im, (cx + (CELL - im.width) // 2, cy + (CELL - im.height) // 2), im)
            else:
                d.text((cx + 120, cy + 180), "缺圖", font=ft, fill=(200, 60, 40))
            d.text((cx + 16, cy + CELL + 10), f"{nn} {x['text']}" + (f"（{ver}）" if ver != "v1" else ""), font=fn, fill=fg)

    sheets["light"].save(outs["light"], quality=90)
    sheets["dark"].save(outs["dark"], quality=90)
    json.dump(checks, open(outs["check"], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("已輸出", *[os.path.basename(p) for p in outs.values()])
    for rec in checks:
        flag = ("缺圖" if rec.get("missing") else "整張透明" if rec.get("empty")
                else "沒有透明通道" if not rec.get("has_alpha") else "碰邊" if rec.get("touches_edge") else "OK")
        print(f"{rec['index']:02d}", rec["text"], rec.get("size"), rec.get("margins"), flag)


if __name__ == "__main__":
    main()
