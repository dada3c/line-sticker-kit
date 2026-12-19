#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""依套組的 角色設定.json＋動作表.json 組出每張貼圖的完整提示詞，再交給選定的生圖方式。

--provider prompts（預設）：只寫提示詞檔和「待生清單」，不呼叫任何 API。
    給「AI 自己有內建生圖」或「使用者拿去別的工具生」用。
--provider gemini：逐張呼叫 scripts/gemini_image.py（需要 GEMINI_API_KEY）。

已存在的輸出圖會跳過，不覆寫；單張重做請用 --version v2 --only 05。

用法：
  python3 scripts/gen_set.py --set output/<ip>/<套名>01 --provider prompts
  python3 scripts/gen_set.py --set output/<ip>/<套名>01 --provider gemini --table 樣張動作表.json --outdir samples
  python3 scripts/gen_set.py --set output/<ip>/<套名>01 --provider gemini --version v2 --only 07
"""
import argparse
import json
import os
import subprocess
import sys
import time

SCRIPTS = os.path.dirname(os.path.abspath(__file__))
GEMINI = os.path.join(SCRIPTS, "gemini_image.py")

FRAMING = {
    "full": "FRAMING: full-body shot.",
    "half": "FRAMING: HALF-BODY shot from the waist up, no legs, bottom cleanly cut at the waist inside the white cutline; face and hands large and very expressive.",
    "closeup": "FRAMING: CLOSE-UP bust shot from the chest up with a big expressive face; the hand or prop reaches toward the viewer with dynamic perspective.",
    "sitting": "FRAMING: full-body shot, sitting, the whole figure inside the canvas.",
}

BACKGROUND = {
    "transparent": "Genuine transparent alpha background, crisp white sticker cutline around the character and caption. No full background.",
    "solid": "Perfectly flat solid pure magenta (#FF00FF) background filling the whole canvas, no gradient, no texture; crisp white sticker cutline around the character and caption; do NOT use magenta anywhere in the character, props or caption.",
}

TEMPLATE = """Create ONE standalone LINE sticker of "{name}", {intro}.
{ref_lines}
Character (keep identical in every sticker): {character}
{look}
{framing}
Style: {style}
Layout: compact balanced approximately square sticker composition that will be legible at 370x320 pixels. {caption_style} caption across the top or beside the head, 1 or 2 lines; the text is at least 25% of the composition and must stay very legible. Keep the head and face large. Single character only, simple relevant props; any drink, food or vehicle is plain and unbranded. Every stroke and the full text must stay completely inside the canvas with generous margin. {background} No floor, shadows, panels, logos, brand marks, license plates, extra lettering or watermark. The caption must use exactly the provided Traditional Chinese text with correct characters: no English, no extra wording, no Simplified Chinese. For captions longer than 5 Chinese characters, use TWO short balanced lines with the same wording and punctuation.
{extra}Requested action: {action}
Text (verbatim): "{text}"."""


def build(cfg, item, setdir):
    """回傳（提示詞, 參考圖絕對路徑列表）。造型有自己的參考圖時排在最前面當 Image 1。"""
    looks = cfg.get("looks") or {}
    look_key = item.get("look") or (next(iter(looks)) if looks else None)
    look = looks.get(look_key, {}) if look_key else {}
    if look_key and look_key not in looks:
        sys.exit(f"動作表第 {item['index']} 張的 look「{look_key}」不在 角色設定.json 的 looks 裡")
    refs = []
    if look.get("ref"):
        refs.append({"path": look["ref"], "role": "the approved design for this sticker's look: copy the outfit, props and the rendering style"})
    refs += cfg.get("refs", [])
    paths, lines = [], []
    for n, r in enumerate(refs, 1):
        p = os.path.join(setdir, r["path"])
        if not os.path.exists(p):
            sys.exit(f"找不到參考圖：{p}")
        paths.append(p)
        lines.append(f"Image {n} is {r['role']}.")
    framing = {**FRAMING, **cfg.get("framing", {})}
    fr = item.get("framing", "full")
    if fr not in framing:
        sys.exit(f"動作表第 {item['index']} 張的 framing「{fr}」沒有定義（內建：{', '.join(FRAMING)}）")
    bg = cfg.get("background", "transparent")
    extra = cfg.get("extra_rules", "")
    prompt = TEMPLATE.format(
        name=cfg["name"], intro=cfg["intro"],
        ref_lines=" ".join(lines) if lines else "No reference image is attached: follow the character description exactly.",
        character=cfg["character"], look=look.get("desc", ""), framing=framing[fr], style=cfg["style"],
        caption_style=cfg["caption_style"], background=BACKGROUND[bg],
        extra=(extra.strip() + "\n") if extra else "", action=item["action"], text=item["text"])
    return prompt, paths, look_key, fr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", required=True, help="套組資料夾，例如 output/<ip>/<套名>01")
    ap.add_argument("--provider", default="prompts", choices=["prompts", "gemini"])
    ap.add_argument("--only", nargs="*", help="只處理這幾個編號")
    ap.add_argument("--version", default="v1")
    ap.add_argument("--table", default="動作表.json")
    ap.add_argument("--outdir", default="originals", help="originals（正式）或 samples（樣張）")
    ap.add_argument("--model", help="gemini：覆寫 gemini_image.py 的預設模型")
    ap.add_argument("--size", default="1K", choices=["1K", "2K", "4K"], help="gemini：輸出尺寸")
    a = ap.parse_args()

    setdir = os.path.abspath(a.set)
    cfg = json.load(open(os.path.join(setdir, "角色設定.json"), encoding="utf-8"))
    items = json.load(open(os.path.join(setdir, a.table), encoding="utf-8"))
    if a.only:
        want = {int(x) for x in a.only}
        items = [x for x in items if x["index"] in want]
    if a.provider == "gemini" and "GEMINI_API_KEY" not in os.environ:
        sys.exit("找不到環境變數 GEMINI_API_KEY")
    pdir = os.path.join(setdir, "prompts")
    os.makedirs(pdir, exist_ok=True)

    todo, fails = [], []
    for x in items:
        nn = f"{x['index']:02d}"
        out = os.path.join(setdir, a.outdir, a.version, f"{nn}.png")
        if os.path.exists(out):
            print(f"跳過（已存在）{nn}", flush=True)
            continue
        prompt, refs, look, fr = build(cfg, x, setdir)
        pf = os.path.join(pdir, f"{a.outdir}-{nn}-{a.version}.txt")
        open(pf, "w", encoding="utf-8").write(prompt)
        rel = lambda p: os.path.relpath(p, setdir)
        todo.append((nn, x["text"], rel(pf), [rel(r) for r in refs], rel(out)))
        if a.provider == "prompts":
            print(f"{nn} {x['text']} → 提示詞已寫 {rel(pf)}", flush=True)
            continue
        meta = {"index": x["index"], "text": x["text"], "look": look, "framing": fr, "action": x["action"], "version": a.version}
        rec = os.path.join(setdir, "generation-records", f"{a.outdir}-{nn}-{a.version}.json")
        cmd = [sys.executable, GEMINI, "--prompt-file", pf, "--out", out, "--record", rec, "--size", a.size,
               "--background", "opaque" if cfg.get("background") == "solid" else "transparent",
               "--meta", json.dumps(meta, ensure_ascii=False)]
        for r in refs:
            cmd += ["--ref", r]
        if a.model:
            cmd += ["--model", a.model]
        ok = subprocess.run(cmd).returncode == 0
        print(f"{nn} {x['text']} → {'OK' if ok else '失敗'}", flush=True)
        if not ok:
            fails.append(nn)

    if a.provider == "prompts" and todo:
        lp = os.path.join(pdir, f"待生清單-{a.outdir}-{a.version}.md")
        if os.path.exists(lp):
            lp = lp[:-3] + time.strftime("-%H%M%S") + ".md"
        with open(lp, "w", encoding="utf-8") as f:
            f.write(f"# 待生清單｜{os.path.basename(setdir)}｜{a.outdir} {a.version}\n\n"
                    "路徑都相對於套組資料夾。每張：附上參考圖（照順序）→ 整段貼提示詞 → "
                    f"{'純洋紅色底，生完用 scripts/key_bg.py 去背' if cfg.get('background') == 'solid' else '透明背景 PNG'}"
                    " → 存到輸出路徑。已存在的檔案不要覆寫。\n\n"
                    "| 編號 | 文字 | 提示詞檔 | 參考圖（Image 1、2…） | 輸出路徑 |\n|---|---|---|---|---|\n")
            for nn, text, pf, refs, out in todo:
                f.write(f"| {nn} | {text} | `{pf}` | {'、'.join(f'`{r}`' for r in refs) or '無'} | `{out}` |\n")
        print(f"待生清單：{lp}")
    if a.provider == "gemini":
        print("失敗：" + (", ".join(fails) if fails else "無"))


if __name__ == "__main__":
    main()
