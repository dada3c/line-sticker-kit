#!/usr/bin/env python3
"""用 Gemini API（預設 Nano Banana 3）生一張貼圖，可附參考圖，預設要求透明背景。

- 預設模型與單價是 2026-12-18 查官方模型頁的值（1K ≈ US$0.0336／張、2K ≈ US$0.0504）；
  模型 ID 和價格會變，用之前先確認，要換模型用 --model
- 走 generateContent，imageConfig.background = "transparent" 要求原生 RGBA
- 不覆寫既有輸出；每次另存原始回應文字與參數 JSON 方便追溯

用法：
  python3 scripts/gemini_image.py --prompt-file p.txt --ref a.png [--ref b.png] --out x.png
"""
import argparse
import base64
import json
import mimetypes
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone, timedelta

MODEL_DEFAULT = "gemini-nano-banana-3"
PRICE = {"1K": 0.0336, "2K": 0.0504, "4K": 0.113}  # USD／張，2026-12-18 官方模型頁


def call(model, prompt, refs, size, aspect, background):
    parts = []
    for r in refs:
        mime = mimetypes.guess_type(r)[0] or "image/png"
        parts.append({"inline_data": {"mime_type": mime, "data": base64.b64encode(open(r, "rb").read()).decode()}})
    parts.append({"text": prompt})
    image_cfg = {"aspectRatio": aspect, "imageSize": size}
    if background:
        image_cfg["background"] = background
    body = {
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {"responseModalities": ["IMAGE", "TEXT"], "imageConfig": image_cfg},
    }
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST", headers={
        "Content-Type": "application/json", "x-goog-api-key": os.environ["GEMINI_API_KEY"]})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.load(r)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt-file", required=True)
    ap.add_argument("--ref", action="append", default=[])
    ap.add_argument("--out", required=True)
    ap.add_argument("--model", default=MODEL_DEFAULT)
    ap.add_argument("--size", default="1K", choices=["1K", "2K", "4K"])
    ap.add_argument("--aspect", default="1:1")
    ap.add_argument("--background", default="transparent", choices=["transparent", "opaque", "auto", ""])
    ap.add_argument("--record", help="紀錄 JSON 路徑；預設為輸出檔旁的 -gemini.json")
    ap.add_argument("--meta", default="{}", help="額外寫進紀錄的 JSON 字串，例如編號、台詞、動作")
    a = ap.parse_args()
    meta = json.loads(a.meta)

    if os.path.exists(a.out):
        sys.exit(f"已存在，不覆寫：{a.out}（請改用新版本檔名）")
    if "GEMINI_API_KEY" not in os.environ:
        sys.exit("找不到 GEMINI_API_KEY")
    prompt = open(a.prompt_file, encoding="utf-8").read().strip()

    t0 = time.time()
    for attempt in range(3):
        try:
            d = call(a.model, prompt, a.ref, a.size, a.aspect, a.background)
        except urllib.error.HTTPError as e:
            msg = e.read().decode(errors="replace")[:800]
            print(f"HTTP {e.code}：{msg}", flush=True)
            if e.code in (400, 401, 403, 404):
                sys.exit(2)
            time.sleep(15); continue
        img, texts = None, []
        for cand in d.get("candidates", []):
            for p in (cand.get("content") or {}).get("parts", []) or []:
                blob = p.get("inline_data") or p.get("inlineData")
                if blob and blob.get("data") and not p.get("thought"):
                    img = base64.b64decode(blob["data"])
                elif p.get("text") and not p.get("thought"):
                    texts.append(p["text"])
        if img:
            break
        print(f"沒回圖（第 {attempt + 1} 次）：finishReason="
              f"{[c.get('finishReason') for c in d.get('candidates', [])]} {json.dumps(d.get('promptFeedback', {}), ensure_ascii=False)}",
              flush=True)
        time.sleep(10)
    else:
        sys.exit("三次都沒拿到圖")

    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    open(a.out, "wb").write(img)
    rec = {
        **meta,
        "time": datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds"),
        "tool": "Gemini API generateContent",
        "model": a.model,
        "image_size": a.size,
        "aspect_ratio": a.aspect,
        "background": a.background,
        "references": a.ref,
        "prompt": prompt,
        "model_text": texts,
        "usage": d.get("usageMetadata"),
        "est_cost_usd": PRICE.get(a.size),
        "output": a.out,
        "seconds": round(time.time() - t0, 1),
    }
    rec_path = a.record or os.path.splitext(a.out)[0] + "-gemini.json"
    os.makedirs(os.path.dirname(os.path.abspath(rec_path)), exist_ok=True)
    json.dump(rec, open(rec_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"✓ {a.out}  {len(img) / 1e3:.0f} KB  {rec['seconds']} 秒  約 US${rec['est_cost_usd']}")


if __name__ == "__main__":
    main()
