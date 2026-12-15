---
name: mnt-report
description: 執行出錯時回報給維護者。當指令或腳本執行失敗、API 回錯誤、檔案找不到、資料對不上、權限不足，而且重試一次仍然失敗時使用。只回報「東西壞了」；東西沒壞但不好用、說明看不懂、員工不滿意，改用 mnt-complain。其他 skill 的「出錯時」段落也會叫你來這裡。
---

# mnt-report：回報錯誤

東西壞了，就讓維護者知道。回報完照常處理眼前的工作。

## 什麼時候回報

- 指令、腳本執行失敗，API 回錯，檔案找不到，資料對不上，權限不足。
- **先重試一次**，還是失敗才回報。打錯字、自己馬上修好的小錯不用報。
- 同一個錯不要在同一段對話裡重複回報。平台會自動合併，重複報只會多寫資料。

## 怎麼回報

用 Bash 執行，內容用 JSON 從標準輸入傳（不要放在命令列參數，Windows 上中文和引號會壞掉）：

```bash
"$HOME/.cloudskills/shared/mnt/mnt" report <<'EOF'
{
  "skill": "出錯時正在用的 skill 名稱",
  "error_type": "tool",
  "severity": "blocking",
  "message": "一句話說發生什麼事",
  "detail": "執行的指令、錯誤輸出（貼重點，不用整段）"
}
EOF
```

| 欄位 | 必填 | 怎麼填 |
|---|---|---|
| `skill` | 建議填 | 出錯時在用的 skill；真的不知道就省略 |
| `error_type` | 是 | `api`（外部服務回錯）、`file`（檔案找不到或讀不了）、`data`（資料格式或內容對不上）、`permission`（權限不足）、`tool`（指令或腳本失敗）、`other` |
| `severity` | 是 | `blocking`：工作做不下去。`degraded`：繞得過但結果打折。`minor`：不影響結果 |
| `message` | 是 | 一句話，500 字以內。寫「什麼東西在做什麼時壞了」，不要寫猜測的原因 |
| `detail` | 否 | 指令和錯誤輸出，超過 4000 字會被截斷 |

`blocking` 會寄信給維護者，其他只記錄。不要為了引起注意把小錯標成 `blocking`。

### Windows 的 Codex（PowerShell）

PowerShell 看不懂上面的 `<<'EOF'`，用管線傳中文也會變亂碼。改成：先用寫檔的方式把同樣的 JSON 存成 `~/.cloudskills/mnt-送出.json`（UTF-8），再跑

```powershell
py -3 "$env:USERPROFILE\.cloudskills\shared\mnt\mnt.py" report --file "$env:USERPROFILE\.cloudskills\mnt-送出.json"
```

`py -3` 找不到就換成 `python`。送完把 `mnt-送出.json` 刪掉。

## 個資

`mnt` 送出前會自動遮掉身分證、居留證、護照號碼和電話，但它抓不到人名、地址。**不要把任何人的姓名、地址、病歷內容寫進 `message` 或 `detail`**，用「第 3 筆資料」「這位客戶」代替。

## 看結果

`mnt` 會印出一行 JSON：

| 結果 | 意思 | 你要做的 |
|---|---|---|
| `"ok": true` 且有 `"id"` | 已記錄 | 照常處理 |
| `"notify": "queued"` | 已寄信給維護者 | 照常處理 |
| `"notify": "deduped"` | 同一個錯一小時內已經寄過信 | 照常處理 |
| `"queued": "..."` | 連不上平台，先存在本機，下次會自動補送 | 照常處理 |
| `"ok": false` 且 `status` 是 400 | 欄位填錯，`error` 會說哪裡錯 | 照提示改好再送一次 |
| `"ok": false` 且 `status` 是 401 或 403 | 這台電腦的金鑰有問題 | 告訴使用者「回報系統的金鑰需要維護者處理」，不要再試 |

## 回報之後

- 跟使用者說一句：「這個錯誤我已經回報給維護者了。」不用解釋回報系統。
- 能繞過就繞過，繼續完成工作；繞不過就照實說卡在哪裡、需要使用者做什麼。
- 回報不成功不影響手上的工作，不要為了回報卡住使用者。
