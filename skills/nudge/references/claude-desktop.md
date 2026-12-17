# Claude 桌面版的對應做法

Claude 桌面版（Code 分頁）三種能力都有現成的工具，不用讀本機的索引檔。工具名稱是維護者那台 Mac 在 2026-12-17 看到的，**以這台實際看到的為準**；工具沒直接列出來時先用工具搜尋找。

| 要做的事 | 工具（參考值） | 備註 |
|---|---|---|
| 列出對話 | `mcp__ccd_session_mgmt__list_sessions` | 預設只回 20 個且不含封存的，要帶 `limit`。每筆有 `state`：`needs_input`（等她回答或按同意）、`working`、`unread`、`failed`、`idle` |
| 傳訊息給對話 | `SendMessage`（`to` 填 session 編號），或舊的 `mcp__ccd_session_mgmt__send_message` | 回傳會說 delivered、queued 或 unconfirmed |
| 建排程 | `mcp__scheduled-tasks__create_scheduled_task` | 重複的用 `cronExpression`（五欄 cron，本地時間），只跑一次的用 `fireAt`。同一組還有列出、修改、刪除、立刻跑一次 |

## 跟 Codex 不一樣的地方

- **對話清單**：`nudge-scan` 第 1 步走「來源是工具」那一條。呼叫列出對話的工具，把結果存成暫存的 JSONL（欄位 `id`、`thread_name`、`updated_at`），`state` 是 `needs_input`、`working`、`unread` 的不要寫進去，再把檔案路徑用 `--index` 傳給 `candidates.py`，同時帶 `--archived-dir ""`。每筆的最後更新時間在哪個欄位，那台沒確認，以實際回傳為準；沒有時間欄位的話這條路走不通，用 `mnt-newskill` 回報。
- **狀態**：工具直接給，`probe.md` 第 3 項不用猜。已經是未讀的對話代表上一次提醒她還沒看，這次不要再傳。
- **排程開的對話**：列出排程任務和它們的執行紀錄，把那些 session 排除。
- **排程指令**：寫「用 nudge 技能跑一次提醒」。每天十點是 `0 10 * * *`，下午三點是 `0 15 * * *`。重複的排程會被延後最多約 15 分鐘。
- **叫技能的方式**：Claude 用 `/nudge` 或直接講，沒有 `$nudge` 這種寫法。

## 還是要測的

`probe.md` 第 5 項一樣要測一次，做法比照 `codex-setup.md` 的測試一和測試二，把工具換成上面的：

1. 開一個測試用的 session，從另一個 session 傳一句測試訊息，看它會不會醒來回話、側邊欄有沒有未讀標記。
2. 用 `fireAt` 建一個幾分鐘後只跑一次的臨時排程去傳同一句，看沒人在場時會不會卡在同意。

測完照 `codex-setup.md` 第六節的表決定主線或退路，寫進 `~/.cloudskills/nudge-env.md`，臨時排程和測試 session 收掉。

## 已知沒查的

- 排程那一場傳訊息要不要同意，跟這台的權限模式有關，沒測。
- 雲端的 session 收到訊息後的行為跟本機的不同，提醒只管本機的 session。
