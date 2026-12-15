---
name: mnt-setup
description: 安裝、檢查、修復、更新這台電腦的 CloudSkills。使用者說「安裝 CloudSkills」「繼續安裝」「設定這台電腦」「換新電腦」「檢查一下」「裝好了嗎」「缺什麼」「回報系統壞了／連不上」「金鑰錯了」「不要一直問我同意」「Chrome 工具不能用」「更新 skill」「每天自動更新」時使用。mnt-report、mnt-complain 回 401、403 或找不到 Python 時，也來這裡處理。替別台電腦發金鑰、停用電腦是 mnt-admin。
---

# mnt-setup：安裝、檢查、更新這台電腦

**做法只有一個：先總檢查，再照結果補，最後再檢查一次。** 安裝和檢查用的是同一張表（`tools/machine/doctor.py`），表裡每一項要裝什麼列在知識庫 `knowledge/components.json`。

| 使用者想做的 | 走哪一節 |
|---|---|
| 第一次裝、繼續安裝、換新電腦、重裝 | 一、安裝 |
| 檢查、裝好了嗎、哪裡壞了、連不上、一直跳同意 | 二、檢查（只看、不改；看完問要不要修，要修就走一） |
| 更新、拉最新版 | 三、更新 |
| 這台還沒有 CloudSkills（找不到下面說的 `<REPO>`） | 讀 `docs/start.md`：隨身碟上的 `CloudSkills-install/開始安裝.md`，或 <https://cloudskills-platform.glenwen.workers.dev/start> |

## 鐵則

- **金鑰不經過你**：不讀、不印、不複製 `~/.cloudskills/secrets/` 和隨身碟資料夾裡的金鑰檔，也不請使用者把金鑰貼進對話。你只看「在不在」和檢查結果。使用者自己把金鑰貼進對話的話，提醒他找維護者換一把。
- **一次說清楚、一次同意**：動手前把要做的事一次列給使用者，不要做一步問一步。
- 在 Codex 裡、或指令出錯時，先看 `references/codex.md`。

## 找到 `<REPO>`

`<REPO>` 是 CloudSkills 的資料夾：員工電腦上是 `~/<公司 repo>/cloudskills`（例：`~/JinDaSkills/cloudskills`），維護者電腦上是 CloudSkills 本身。依序找：這支 skill 所在的資料夾往上兩層 → `~/.cloudskills/repo_path.txt` 記的路徑。確認裡面有 `tools/machine/doctor.py`。下面的指令都在 `<REPO>` 裡跑；Windows 上 `python3` 找不到就換成 `python` 或 `py -3`。

---

## 一、安裝

### 1. 總檢查

```bash
cd "<REPO>" && python3 tools/machine/doctor.py --json
```

`items` 是每一項的狀態，分六類：軟體、金鑰、技能包、GitHub、AI 設定、平台＋更新。`actions` 是照順序要做的事。`"ok": true` 就是全部好了，跳到第 4 步。

### 2. 跟使用者說要做哪些事（一次）

把 `actions` 的 `title` 照順序講給使用者，例如：

> 這台還要做 4 件事：補裝缺少的軟體（文字辨識、PDF…，大約 5 分鐘）、安裝技能包、設定少問同意、講白話和瀏覽器工具、設定每天自動更新。中間會跳幾次同意，按「是」就好。要開始嗎？

`needs_user: true` 的要先跟使用者要東西，見下表。使用者說好，就照順序做第 3 步。

### 3. 照 `actions` 的順序做

每個 action 的 `cmd` 就是要跑的指令。特別的幾個：

| action | 怎麼做 |
|---|---|
| `install_tools` | `python3 tools/machine/toolkit.py install`。會跑好幾分鐘：放在背景跑、輸出存到檔案，進度（第幾樣、還在進行、已經下載多少 MB）一行一行印在 stderr，使用者問「還沒好嗎」就看最後幾行回答他。Chrome 太舊（144 版以前）也會在這裡標出來，自動更新不了就請使用者打開 Chrome → 右上角 ⋮ → 說明 → 關於 Google Chrome，讓它更新、按「重新啟動」。結果有 `restart_needed: true` 就請使用者**重開 Claude Code／Codex**，重開後他說「繼續安裝」，從第 1 步重來（做好的會跳過）。`失敗` 的把 `manual` 網址給使用者，不擋後面 |
| `import_keys` | 問使用者：「維護者有給你隨身碟，還是安裝碼？」隨身碟：`bash tools/machine/import-secrets.sh "<隨身碟>/CloudSkills-install/<代號>"`。安裝碼：`python3 tools/machine/redeem.py <安裝碼>`，再把它回的 `folder` 交給 `import-secrets.sh` |
| `connect_github` | `bash tools/machine/connect-github.sh`。連不上 GitHub 不擋其他步驟，最後回報時說 |
| `cleanup_legacy` | 這台裝過舊版（`~/CloudSkills`、`~/.cloudskills/repos/`）。`python3 tools/machine/cleanup-legacy.py` 會把它們改名備份、不刪；舊的每日更新排程由後面的 `schedule` 重設。跟使用者說舊資料夾改名留著，確認新版沒問題後可以自己刪 |
| `agent_defaults` | `python3 tools/machine/agent-defaults.py`，接著請使用者在**平常用的 Chrome** 網址列打開 `chrome://inspect/#remote-debugging` 開啟遠端偵錯（Chrome 要 144 版以上）。瀏覽器工具要**重開 Claude Code／Codex 才會載入**；總檢查只看得到設定寫進去了，真的能不能用要等重開後試「用 Chrome 打開 google.com」（驗收 c）。**第一次控制 Chrome 時 Chrome 會跳視窗問要不要允許**：呼叫前先請使用者看著 Chrome，跳出來就按「允許」；沒按的話工具會等 60 秒逾時，再試一次前先請他確認視窗 |
| `schedule` | `bash tools/machine/schedule-update.sh install 08:30`（使用者要別的時間就換掉） |
| `ask_admin_keys`、`ask_admin_token` | 這台做不了，請使用者把 `title` 轉告維護者 |
| `check_network` | 請使用者確認能上網、公司網路沒擋 GitHub／Cloudflare；可以先開手機熱點試 |

語音模型約 500MB，`install_tools` 前先跟使用者說會等幾分鐘。

### 4. 再總檢查一次、回報

再跑一次 `doctor.py`。全部 `✓` 才算裝好。跟使用者說：

- 裝好了什麼，例如：「裝好了，這台是 wang-pc，技能包、瀏覽器工具、回報、每天自動更新都設好了。」
- **請他重開 Claude Code／Codex**，新的 skill、瀏覽器工具、少問同意、講白話才會生效。
- 還有 `✗` 的：說清楚是哪一項、為什麼、下一步找誰。

**兩個瀏覽器工具怎麼選**（之後工作時用）：要用使用者已經登入的帳號（Gmail、政府系統、公司後台）→ `chrome-devtools`，它操作使用者平常的 Chrome；不需要登入、或不想碰到使用者帳號（填表、截圖、存 PDF）→ `playwright`，它開獨立的瀏覽器。Google 會擋被程式控制的瀏覽器登入，所以要登入 Google 的一律用 chrome-devtools。

---

## 二、檢查

```bash
cd "<REPO>" && python3 tools/machine/doctor.py
```

把表念重點給使用者（哪幾類有 `✗`、為什麼），問要不要修；要修就從「一、安裝」第 2 步接著做。不要沒問就修。

常見的 `✗`：

| 看到 | 意思 |
|---|---|
| 平台金鑰 ✗ | 還沒放金鑰（一、`import_keys`） |
| 連得上回報平台 ✗，`status` 401／403 | 金鑰錯了或這台被停用，請維護者處理 |
| 連得上 GitHub ✗ | 下載鑰匙沒加到 GitHub，或網路擋了；技能包照樣能用，只是不會更新 |
| AI 設定 ✗ | 重跑 `agent-defaults.py`，再請使用者重開 |
| 瀏覽器工具設定已寫入 ✓，但重開後 AI 沒有瀏覽器工具 | 重跑 `agent-defaults.py`（有裝 Claude 桌面版的話會一起寫進桌面版的設定檔），完全關掉再重開 Claude；還是沒有就用 mnt-report 回報 |
| 瀏覽器工具有，但 chrome-devtools 連不上 Chrome | 使用者的 Chrome 要開著、版本 144 以上、遠端偵錯要開、跳出的視窗要按「允許」 |

選配工具（`toolkit.py check` 標 `·`）沒裝不算壞：要轉 LINE 語音 → `toolkit.py install ffmpeg`；打不開 RAR（Windows）→ `7zip`；舊的 .doc／.xls → `libreoffice`（約 350MB，先問）。

---

## 三、更新

```bash
cd "<REPO>" && bash tools/machine/update.sh
```

一次更新整個技能包（公司 repo 裡的 cloudskills/ 和公司自己的 skill）。

| 結果 | 怎麼辦 |
|---|---|
| `已更新：舊版 → 新版` | 用一句話告訴使用者更新了哪些，請他重開 |
| `已經是最新版` | 告訴使用者 |
| `有改動，為了不蓋掉，先不更新` | **不要自己丟掉改動**。改動可能在 `cloudskills/` 也可能在公司的 `skills/`，所以在整個技能包的根目錄看：`R="$(git -C "<REPO>" rev-parse --show-toplevel)"; git -C "$R" status`，給使用者看，問要保留還是放棄；放棄要他明確同意才跑 `git -C "$R" checkout -- . && git -C "$R" clean -fd`（`clean` 會刪掉新增的檔案，要先講清楚） |
| `拉不下來` | 跑二、檢查，看是網路還是 GitHub 鑰匙 |

每天自動更新的紀錄在 `~/.cloudskills/update.log`，使用者問「有沒有自動更新」就看最後幾行。失敗時會自動用 mnt-report 回報給維護者。
