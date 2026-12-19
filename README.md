# LINE 貼圖懶人包

把這個資料夾丟給你的 AI（ChatGPT、Codex、Claude Code、Gemini CLI…），它就能帶你從「一個角色想法」做到「LINE Creators Market 送審」。流程來自 2026 年 12 月實際送審的多套 16 張靜態貼圖，每個步驟、每個坑都是真的走過的。

## 怎麼用

1. 下載或 clone 這個 repo，用你的 AI 打開這個資料夾。
2. 跟 AI 說：

   ```text
   讀 AGENTS.md，我要做一套 LINE 貼圖。
   ```

3. AI 會先問你**用什麼生圖**：
   - 你的 AI 自己會生圖（ChatGPT、Codex、Antigravity 這類）→ 它可以整套自己完成，不用另外付 API 費
   - 你的 AI 不會生圖（Claude Code 這類）→ 用 Gemini API，或 AI 寫好提示詞、你拿去別的工具生
4. 之後照 7 個步驟走，每一關 AI 會停下來等你點頭。

## 七個步驟

| # | 步驟 | 你要做的事 |
|---|---|---|
| 1 | 角色概念圖 | 從 2 款裡選一款、講哪裡要改 |
| 2 | 16 句文案 | 看哪幾句要換 |
| 3 | 樣張 1～2 張 | 看畫風、字的大小對不對 |
| 4 | 整套 16 張 | 不用做事，AI 自己逐張檢查、重做 |
| 5 | LINE 尺寸匯出 | 看總覽圖 |
| 6 | LINE 後台上架 | 看過同意事項，說「送」 |
| 7 | 收尾紀錄 | — |

## 資料夾

```text
AGENTS.md            AI 的規則（AI 第一個讀的檔案）
CLAUDE.md            Claude Code 入口，內容指向 AGENTS.md
docs/                生圖工具、製作流程、提示詞、檢查清單、LINE 規格與上架
scripts/
  gen_set.py         依動作表組提示詞；可接 Gemini API，或只輸出提示詞清單
  gemini_image.py    Gemini API 生一張圖（可附參考圖、透明背景）
  build_overview.py  16 張原圖排成淺色底／深色底總覽
  export_line.py     匯出 LINE 尺寸、檢查、打包上傳 ZIP
  key_bg.py          純色底去背（生圖工具不支援透明背景時的備援）
templates/新套組/     開新套組時整包複製
output/              你的作品放這裡（預設不進 git）
```

## 需要準備

- Python 3 和 Pillow：`pip install -r requirements.txt`
- 一個 [LINE Creators Market](https://creator.line.me/zh-hant/) 帳號
- 生圖工具三選一：AI 內建生圖／Gemini API key（環境變數 `GEMINI_API_KEY`）／你慣用的其他工具
- 想讓 AI 代你操作 LINE 後台，AI 要有瀏覽器工具；沒有就由你自己上傳 AI 打包好的 ZIP

## 要不要另外花錢

- **你的 AI 本來就會生圖（ChatGPT、Codex、Antigravity 這類）**：用原本的方案額度就能做完整套，不用另外付 API 費。
- **你的 AI 不會生圖（Claude Code 這類）**：要另外接生圖 API。作者就是這種情況，用 Gemini API、1K 尺寸，一套 16 張含概念圖和重做，2026-12 實測約 US$0.67～1.21。價格會變，以官方模型頁為準。

## 注意

- LINE 規格會改，送審前重看一次 [官方製作準則](https://creator.line.me/zh-hant/guideline/sticker/) 和 [審核準則](https://creator.line.me/zh-hant/review_guideline/)。
- 用 AI 生的貼圖，LINE 後台的 AI 欄位要照實選「使用 AI」。
- 拿朋友、家人的長相或口頭禪做貼圖販售，先取得本人同意。
- 腳本通過尺寸檢查不代表 LINE 會審核通過。

作者：董達達（dada3c）

授權：[MIT](LICENSE)
