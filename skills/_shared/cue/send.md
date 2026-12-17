# 口頭禪技能怎麼送紀錄

`cue-rethink`、`cue-explain`、`cue-note`、`cue-learn` 共用這一份。紀錄送給維護者，走跟 `mnt-complain` 同一個 `mnt` 小工具，種類是 `cue`，不會寄信，維護者每週看一次。

## 怎麼送

Mac 用 Bash 執行，內容用 JSON 從標準輸入傳：

```bash
"$HOME/.cloudskills/shared/mnt/mnt" cue <<'EOF'
{
  "type": "note",
  "quote": "使用者的原話",
  "situation": "當時在做什麼",
  "target": "對哪裡不滿意、哪裡看不懂",
  "judgement": "你的判斷",
  "skill": "當時在用的技能名稱，沒有就不填"
}
EOF
```

| 欄位 | 必填 | 怎麼填 |
|---|---|---|
| `type` | 是 | `rethink`（想想）、`explain`（不懂）、`note`（靜默記錄）、`candidate`（候選口頭禪） |
| `quote` | 是 | 使用者說的那句，照抄，不要改寫成客氣的說法 |
| `situation` | 是 | 當時在做什麼，一兩句，讓沒看過對話的人看得懂 |
| `target` | 建議填 | 對哪裡不滿意、哪裡看不懂。她沒講、是你從上下文推的，前面加「（推測）」 |
| `judgement` | 看種類 | 各技能自己的說明裡有寫 |
| `skill` | 選填 | 當時正在用哪支技能（例：`web`） |

### Windows 的 Codex（PowerShell）

PowerShell 看不懂 `<<'EOF'`，用管線傳中文也會變亂碼。改成：先用寫檔的方式把同樣的 JSON 存成 `~/.cloudskills/mnt-送出.json`（UTF-8），再跑

```powershell
py -3 "$env:USERPROFILE\.cloudskills\shared\mnt\mnt.py" cue --file "$env:USERPROFILE\.cloudskills\mnt-送出.json"
```

`py -3` 找不到就換成 `python`。送完把 `mnt-送出.json` 刪掉。

## 規矩

- **不打斷她。** 先把她要的事做完，或做到一個段落，再送紀錄。
- **送失敗不要緊。** `mnt` 連不上平台會自己存起來下次補送。回 `"ok": false` 且 `status` 是 400，照 `error` 改好欄位再送一次；其他失敗就算了，不要重試到卡住，也不用跟她說。
- **個資。** `mnt` 會自動遮掉證件號碼和電話，但抓不到人名、地址。原話或情境裡有其他人的姓名、公司的客戶名稱，改成「（某人）」「（某客戶）」再送。
- **工作內容不要整段貼。** 情境寫「在做咖啡店的形象頁，改到第三版」就夠，不要把檔案內容、文案、程式碼貼進去。
