---
name: mnt-complain
description: 記錄「東西沒壞但不好用」的抱怨，讓維護者改進 skill。兩種情況要用：一、使用者表達不滿或挫折，例如「這個不對」「怎麼又這樣」「每次都要我重講」「好麻煩」「問太多了」「不是我要的」；二、你自己發現某支 skill 的說明看不懂、步驟互相矛盾、缺了需要的功能。執行失敗、報錯屬於 mnt-report，不是這裡。
---

# mnt-complain：記錄抱怨

東西沒壞，但不好用。記下來讓維護者知道哪裡要改。

## 什麼時候記

**使用者不滿意**：說出「這個不對」「怎麼又這樣」「每次都要我重講」「好麻煩」「問太多了」「不是我要的」這類話。

- **不用先問使用者要不要回報**，直接記，記完說一聲。
- 先處理使用者的問題，再記抱怨；不要讓記錄打斷對方。
- 使用者只是在改需求（「改成藍色」），不是抱怨，不用記。

**你自己發現**：

- 某支 skill 的說明看不懂、兩段規則互相矛盾。
- 照 skill 做下去結果明顯不對。
- 需要的功能 skill 沒有，只能硬湊。

這時照最保守的方式繼續做，或停下來問使用者，然後記一筆。

## 怎麼記

用 Bash 執行，內容用 JSON 從標準輸入傳：

```bash
"$HOME/.cloudskills/shared/mnt/mnt" complain <<'EOF'
{
  "skill": "被抱怨的 skill 名稱",
  "source": "staff",
  "category": "asks_too_much",
  "severity": "minor",
  "situation": "當時在做什麼",
  "expected": "使用者（或你）期望怎樣",
  "actual": "實際怎樣",
  "staff_quote": "使用者的原話"
}
EOF
```

| 欄位 | 必填 | 怎麼填 |
|---|---|---|
| `skill` | 是 | 被抱怨的 skill；不屬於任何 skill 就填 `general` |
| `source` | 是 | `staff`：使用者抱怨。`ai`：你自己發現 |
| `category` | 是 | `unclear`（說明不清楚）、`wrong`（結果不對）、`asks_too_much`（問太多）、`missing`（缺功能）、`conflict`（規則互相打架）、`other` |
| `severity` | 是 | `blocking`：做不下去。`workaround`：繞得過。`minor`：小事 |
| `situation` | 是 | 當時在做什麼，讓維護者看得懂前因後果 |
| `expected` | 建議填 | 期望怎樣 |
| `actual` | 建議填 | 實際怎樣 |
| `staff_quote` | `source` 是 `staff` 時必填 | 使用者的原話，照抄，不要改寫成客氣的說法 |

### Windows 的 Codex（PowerShell）

PowerShell 看不懂上面的 `<<'EOF'`，用管線傳中文也會變亂碼。改成：先用寫檔的方式把同樣的 JSON 存成 `~/.cloudskills/mnt-送出.json`（UTF-8），再跑

```powershell
py -3 "$env:USERPROFILE\.cloudskills\shared\mnt\mnt.py" complain --file "$env:USERPROFILE\.cloudskills\mnt-送出.json"
```

`py -3` 找不到就換成 `python`。送完把 `mnt-送出.json` 刪掉。

## 個資

`mnt` 會自動遮掉身分證、居留證、護照號碼和電話，但抓不到人名、地址。原話裡有其他人的姓名，改成「（某人）」再送。

## 記完之後

- 對使用者說一句：「我把這個回報上去了，會有人改進。」不用解釋回報系統。
- 如果 `mnt` 回 `"ok": false` 且 `status` 是 400，照 `error` 的提示改好欄位再送一次；其他失敗不影響手上的工作，不要重試到卡住。
