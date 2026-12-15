# 知識庫：每台電腦要裝的東西

`components.json` 是唯一的清單。**安裝**（mnt-setup 第一節第 3、4 步）和**檢查**（mnt-setup 第二節）都讀它，所以要多裝一樣東西，只要在這裡加一筆，兩邊自動跟上。跟任何一家客戶無關。

| 工具 | 做什麼 |
|---|---|
| `tools/machine/toolkit.py check` | 一張表：每樣東西有沒有、什麼版本（MCP 也一起列） |
| `tools/machine/toolkit.py install [id…]` | 把缺的裝起來，照 `needs` 先裝需要的；MCP 不在這裡裝 |
| `tools/machine/toolkit.py list` | 列出清單裡有什麼、各是做什麼的 |
| `tools/machine/agent-defaults.py --only mcp` | 把 `group: mcp` 的每一筆寫進 Claude Code／Codex 的設定 |

## 現在清單裡有什麼

| id | 是什麼 | 為什麼要 |
|---|---|---|
| `git` | Git | 下載、每天更新技能包 |
| `python` | Python 3 | 回報小工具、設定工具、語音轉文字、Word／Excel |
| `node` | Node.js（20 以上） | 兩個瀏覽器工具靠它執行 |
| `chrome` | Google Chrome | 兩個瀏覽器工具都控制 Chrome |
| `mcp-chrome-devtools` | 瀏覽器工具（平常的 Chrome） | 用使用者已登入的帳號操作網站，Gmail 也可以 |
| `mcp-playwright` | 瀏覽器工具（獨立的瀏覽器） | 填表、截圖、存 PDF，不碰使用者的帳號 |
| `py-office` | python-docx、openpyxl | 讀寫 Word、Excel |
| `py-whisper` | faster-whisper | 錄音在本機轉文字，音檔不上傳 |
| `whisper-model` | 語音模型 small（約 500MB） | 先下載好，第一次用才不用等 |
| `py-pdf` | pypdf、pdfplumber | 合併、拆 PDF；PDF 裡的表格抽成 Excel |
| `py-ocr` | RapidOCR | 本機辨識掃描的證件、健檢報告；可能錯字、吃空格，要比對後再用 |
| `py-markitdown` | MarkItDown | Word、Excel、PPT、PDF 一次轉成 AI 好讀的文字 |
| `py-image` | Pillow、pillow-heif | iPhone 照片（HEIC）轉 JPG、壓縮、轉正 |
| `ffmpeg`（選配） | ffmpeg | LINE 語音、手機影片轉檔 |
| `7zip`（選配，只有 Windows） | 7-Zip | 打開 RAR、7z |
| `libreoffice`（選配） | LibreOffice | 舊 .doc／.xls 轉新格式、轉 PDF；約 350MB |

選配的不會自動裝，`check` 會標 `·`，要用時 `toolkit.py install <id>`。

## 一筆的欄位

```json
{
  "id": "py-whisper",                 // 英文代號，toolkit.py install 用
  "name": "語音轉文字（faster-whisper）",
  "group": "base | python | mcp",     // mcp 交給 agent-defaults.py，其他交給 toolkit.py
  "required": true,                   // 安裝時預設要不要裝；false 是選配，要指名才裝
  "platforms": ["windows"],           // 只有這些系統要（不寫＝都要）；windows、mac、linux
  "why": "給人和 AI 看的一句話",
  "say": "「把這段錄音轉成逐字稿」",  // 員工可以怎麼跟 AI 說；工具清單（tools/admin/tool-list.py）會印出來
  "needs": ["python"],                // 要先有哪些
  "check": {...},                     // 怎麼判斷裝好了，見下表
  "install": {"windows": [...], "mac": [...], "all": [...]},  // 指令；{python} 會換成這台的 Python
  "manual": "裝不起來時給使用者的官網",
  "slow": "約 500MB",                 // 會很久的寫一句，安裝時印在進度裡
  "progress_dir": "~/.cache/...",     // 下載到哪；安裝時每 20 秒報一次已經下載多少 MB
  "restart_after_install": true,      // 裝完要重開 Claude Code／Codex 才找得到
  "mcp": {"name": "...", "package": "npm 套件", "args": [], "auto_connect_flag": "..."}  // 只有 mcp 用
}
```

| check.type | 怎麼判斷 |
|---|---|
| `command` | 跑 `cmd`，第一行要有 `expect`；有 `min_major` 就比主版本號 |
| `python` | 找得到真的 Python 3（`--version` 印得出來才算） |
| `file` | `paths` 裡依系統列的任何一個路徑存在；有 `min_major` 就再比版本（Mac 的 .app 讀 Info.plist，Windows 看執行檔旁邊用版本號命名的資料夾，Chrome 就是這樣） |
| `pip` | `imports` 列的模組都 import 得到 |
| `python_code` | 跑 `code`，結束碼 0 算有 |

改完跑 `python3 tests/test_toolkit.py`，裡面會檢查這份清單格式對不對。給員工、老闆看的工具清單用 `python3 tools/admin/tool-list.py <輸出的 .md>` 重新產生。
