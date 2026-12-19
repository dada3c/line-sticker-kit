#!/usr/bin/env python3
"""輸出 LINE 靜態貼圖上傳尺寸、檢查、打包 ZIP；原圖不動，不覆寫任何既有輸出。

- 每張用哪一版照 選用版本.json（沒列到的用 v1）
- 透明背景的極淡 alpha 雜點（alpha < 16）先歸零，再依主體外接框裁切、等比例縮進畫布
- 貼圖 370×320（留白 12px）、main 240×240、tab 96×74（主圖裁上方約 62%）
- 72dpi、sRGB、RGBA；檢查尺寸、偶數、留白 >= 10px、單檔 < 1MB、ZIP < 60MB
- 要重匯出請改 --ver

用法：python3 scripts/export_line.py --set output/<ip>/<套名>01 --icon concepts/main-icon-v1.png [--ver v1] [--count 16]
"""
import argparse
import hashlib
import json
import os
import sys
import zipfile
from pathlib import Path
from PIL import Image, ImageCms, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _fonts import load  # noqa: E402

PROFILE = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()


def clean(im, thr=16):
    r, g, b, a = im.split()
    return Image.merge("RGBA", (r, g, b, a.point(lambda v: 0 if v < thr else v)))


def fit(im, size, margin):
    im = clean(im.convert("RGBA"))
    bbox = im.getchannel("A").getbbox()
    if not bbox:
        raise ValueError("整張都是透明的")
    im = im.crop(bbox)
    im.thumbnail((size[0] - margin * 2, size[1] - margin * 2), Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", size, (0, 0, 0, 0))
    canvas.alpha_composite(im, ((size[0] - im.width) // 2, (size[1] - im.height) // 2))
    return clean(canvas, 4)  # 縮圖後再清一次邊緣殘點


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", required=True, help="套組資料夾")
    ap.add_argument("--icon", required=True, help="主圖來源（沒有文字的角色圖），相對於套組資料夾")
    ap.add_argument("--ver", default="v1")
    ap.add_argument("--count", type=int, default=16, choices=[8, 16, 24, 32, 40])
    a = ap.parse_args()

    root = Path(a.set).resolve()
    out = root / f"line-upload-{a.ver}"
    zpath = root / f"{root.name}-LINE上傳包-{a.ver}.zip"
    extras = [root / f"LINE尺寸檢查-{a.ver}.json", root / f"LINE尺寸總覽-淺色底-{a.ver}.jpg",
              root / f"LINE尺寸總覽-深色底-{a.ver}.jpg", root / f"主圖與標籤預覽-{a.ver}.png"]
    for p in [out, zpath, *extras]:
        if p.exists():
            sys.exit(f"已存在，不覆寫：{p.name}（請改 --ver）")
    icon_path = root / a.icon
    pp = root / "選用版本.json"
    pick = json.loads(pp.read_text(encoding="utf-8")) if pp.exists() else {}
    srcs = []
    for i in range(1, a.count + 1):
        nn = f"{i:02}"
        p = root / "originals" / pick.get(nn, "v1") / f"{nn}.png"
        srcs.append((nn, p))
    missing = [str(p.relative_to(root)) for _, p in srcs if not p.exists()] + ([a.icon] if not icon_path.exists() else [])
    if missing:
        sys.exit("缺少輸入檔：" + "、".join(missing))
    noalpha = [nn for nn, p in srcs if Image.open(p).mode not in ("RGBA", "LA", "PA")]
    if noalpha:
        sys.exit("這幾張沒有透明通道，請先去背（scripts/key_bg.py）或重生：" + "、".join(noalpha))

    out.mkdir()
    save = lambda im, name: im.save(out / name, "PNG", optimize=True, dpi=(72, 72), icc_profile=PROFILE)
    for nn, p in srcs:
        save(fit(Image.open(p), (370, 320), 12), f"{nn}.png")
    icon = clean(Image.open(icon_path).convert("RGBA"))
    icon = icon.crop(icon.getchannel("A").getbbox())
    save(fit(icon, (240, 240), 10), "main.png")
    save(fit(icon.crop((0, 0, icon.width, int(icon.height * 0.62))), (96, 74), 4), "tab.png")

    checks, problems = [], []
    for p in sorted(out.glob("*.png")):
        with Image.open(p) as im:
            expected = (240, 240) if p.name == "main.png" else (96, 74) if p.name == "tab.png" else (370, 320)
            alpha = im.getchannel("A")
            bbox = alpha.getbbox()
            margins = [bbox[0], bbox[1], im.width - bbox[2], im.height - bbox[3]]
            size = p.stat().st_size
            if im.size != expected:
                problems.append(f"{p.name} 尺寸 {im.size}")
            if im.mode != "RGBA" or alpha.getextrema()[0] != 0:
                problems.append(f"{p.name} 沒有透明區域")
            if im.width % 2 or im.height % 2:
                problems.append(f"{p.name} 寬高不是偶數")
            if p.stem.isdigit() and min(margins) < 10:
                problems.append(f"{p.name} 留白不足 {margins}")
            if size >= 1_000_000:
                problems.append(f"{p.name} 超過 1MB")
            checks.append({"file": p.name, "size": list(im.size), "mode": im.mode, "bytes": size,
                           "dpi": im.info.get("dpi"), "transparent_margins_px": margins,
                           "sha256": hashlib.sha256(p.read_bytes()).hexdigest()})
    if len(checks) != a.count + 2:
        problems.append(f"檔案數 {len(checks)}，應為 {a.count + 2}")
    extras[0].write_text(json.dumps({"passed": not problems, "problems": problems, "png_count": len(checks),
                                     "pick": pick, "items": checks}, ensure_ascii=False, indent=2), encoding="utf-8")
    if problems:
        sys.exit("檢查沒過，沒有打包 ZIP：\n" + "\n".join(problems))

    font = load(20)
    rows = (a.count + 3) // 4
    for path, bgc, sheetc, fg in [(extras[1], "#dce5e9", "#f5f1e8", "#76513a"), (extras[2], "#2a2e36", "#1b1e24", "#c9ced6")]:
        sheet = Image.new("RGB", (1600, rows * 370), sheetc)
        draw = ImageDraw.Draw(sheet)
        for i in range(1, a.count + 1):
            x, y = ((i - 1) % 4) * 400, ((i - 1) // 4) * 370
            draw.rounded_rectangle((x + 8, y + 8, x + 392, y + 362), radius=12, fill=bgc)
            im = Image.open(out / f"{i:02}.png")
            sheet.paste(im, (x + 15, y + 15), im)
            draw.text((x + 24, y + 335), f"{i:02}", font=font, fill=fg)
        sheet.save(path, quality=92)

    aux = Image.new("RGB", (520, 300), "#dce5e9")
    draw = ImageDraw.Draw(aux)
    for filename, pos in [("main.png", (15, 15)), ("tab.png", (330, 105))]:
        im = Image.open(out / filename)
        aux.paste(im, pos, im)
    draw.text((20, 265), "main: 240 x 240", font=font, fill="#76513a")
    draw.text((300, 205), "tab: 96 x 74", font=font, fill="#76513a")
    aux.save(extras[3])

    with zipfile.ZipFile(zpath, "x", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(out.glob("*.png")):
            z.write(p, p.name)
    with zipfile.ZipFile(zpath) as z:
        assert len(z.namelist()) == a.count + 2 and z.testzip() is None
    assert zpath.stat().st_size < 60_000_000
    print(json.dumps({"count": len(checks), "zip": str(zpath), "zip_bytes": zpath.stat().st_size,
                      "largest_png_bytes": max(x["bytes"] for x in checks)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
