# 開始安裝 CloudSkills（給 AI 看）

這台電腦還沒有技能包。照這份做到第 3 步（有隨身碟的話從第 0 步開始），這家公司的技能包（裡面帶著 CloudSkills）就會在這台電腦上，接著改讀它裡面正式的安裝說明。

這份有兩個來源，內容一樣：隨身碟上的 `CloudSkills-install/開始安裝.md`，和平台上的 <https://cloudskills-platform.glenwen.workers.dev/start>。

**規矩**

- 隨身碟資料夾、安裝碼換來的資料夾裡的 `PLATFORM_TOKEN.txt`、`GITHUB_DEPLOY_KEY_*.txt` 是金鑰。**不要讀、不要印、不要貼到對話**，只交給下面的指令處理。
- 安裝碼是一次性的，使用者念給你之後只用在第 2 步，不要寫進任何檔案或回報。
- 需要使用者按同意的地方，先用一句白話說明再請他按。開始前先跟使用者說：「第一次安裝會請你按幾次同意，裝完重開之後就不會一直問了。」
- 在 Codex 裡：Windows 的終端機是 PowerShell，bash 指令要包成 `& "C:\Program Files\Git\bin\bash.exe" -lc '指令'`；安裝軟體、連網路會被沙盒擋，要申請使用者同意（提高權限）再跑。

## 0. 有隨身碟：先複製到這台電腦，隨身碟就能拔走

問使用者：「維護者有給你隨身碟，還是一組安裝碼？」安裝碼直接跳到第 1 步。

隨身碟上是好幾台電腦共用的，這一步只把**這台要用的**複製到這台電腦的 `~/CloudSkills-install/`（Windows 是 `C:\Users\<使用者>\CloudSkills-install\`），大約一分鐘，之後就不需要隨身碟了。`<隨身碟>` 是這份檔案所在的磁碟：Windows 常是 `E:`，在 bash 裡寫成 `/e`；Mac 是 `/Volumes/<隨身碟名稱>`。`<代號>` 是使用者告訴你的這台電腦代號（例如 `wang-pc`）。

Claude Code、Mac（有 bash）：

```bash
bash "<隨身碟>/CloudSkills-install/bootstrap.sh" --copy "<隨身碟>/CloudSkills-install/<代號>"
```

Windows 的 Codex（PowerShell，可能還沒有 bash）：

```powershell
$u = "E:\CloudSkills-install"; $id = "<代號>"; $l = "$HOME\CloudSkills-install"
New-Item -ItemType Directory -Force "$l\$id" | Out-Null
Copy-Item "$u\bootstrap.sh", "$u\*.md", "$u\*.bundle" $l -Force
Copy-Item "$u\$id\*.txt" "$l\$id" -Force
Get-ChildItem $l, "$l\$id" | Select-Object Name, Length
```

（PowerShell 版會把隨身碟上所有的 `.bundle` 都帶過來，沒關係，用不到的不會被讀；`$id` 資料夾以外的金鑰不會被複製。）

看到「可以拔隨身碟了」（PowerShell 版：`$l\$id` 裡有 `PLATFORM_TOKEN.txt`、`repo.txt`、`GITHUB_DEPLOY_KEY_*.txt`），跟使用者說：「**這台要用的檔案已經複製好了，可以拔隨身碟，拿去下一台。**」

之後的步驟都用電腦裡這一份：這台的資料夾是 `~/CloudSkills-install/<代號>`，這份說明也在 `~/CloudSkills-install/開始安裝.md`（使用者重開後說「繼續安裝」，讀這份）。

| 結果 | 怎麼辦 |
|---|---|
| `找不到資料夾` | 磁碟代號或電腦代號打錯，請使用者確認；也可以列出 `<隨身碟>/CloudSkills-install/` 看有哪些代號 |
| `複製得不完整` | 隨身碟接觸不良，請使用者重插再跑一次 |
| 還沒有 bash（Windows 的 Claude Code 少見） | 改用上面的 PowerShell 版 |

## 1. 先裝 Git、Python、Node.js

其他東西之後由 CloudSkills 自己補。這三樣裝完都要重開才找得到，所以一次裝完、只重開一次：

```bash
git --version; node --version; for c in python3 python "py -3"; do $c --version 2>&1 | grep '^Python 3' && break; done
```

缺的直接裝：

- Windows（PowerShell）：

```powershell
winget install --id Git.Git -e --accept-source-agreements --accept-package-agreements
winget install --id Python.Python.3.12 -e --accept-source-agreements --accept-package-agreements
winget install --id OpenJS.NodeJS.LTS -e --accept-source-agreements --accept-package-agreements
```

- Mac：`xcode-select --install`（會跳視窗，請使用者按「安裝」）。Node.js 之後由 CloudSkills 補。

**有裝新軟體，就請使用者重開 Claude Code／Codex**（三樣都裝完再請他重開，只重開一次），重開後他會說「繼續安裝」，再從這份第 1 步開始（裝好的會跳過；隨身碟已經拔走的話，這份在 `~/CloudSkills-install/開始安裝.md`）。下面的 `python3`，Windows 上找不到就換成 `python` 或 `py -3`。

## 2. 拿到這台電腦的資料夾（金鑰）

**A. 隨身碟**：第 0 步已經複製好了，資料夾是 `~/CloudSkills-install/<代號>`。直接做第 3 步 A。

**B. 安裝碼**（10 碼，例如 `K7QF-3MXA-PV`）：

```bash
curl -fsSL https://cloudskills-platform.glenwen.workers.dev/redeem.py -o "$HOME/cloudskills-redeem.py"
python3 "$HOME/cloudskills-redeem.py" <安裝碼>
```

| 結果 | 怎麼辦 |
|---|---|
| `"ok": true` | `folder` 就是這台的資料夾，做第 3 步 B |
| 安裝碼不對、已經用過、超過 24 小時 | 請使用者跟維護者要一組新的（維護者跑 `issue-machine.sh --code <代號>`） |
| 連不上平台 | 確認這台能上網、公司網路沒擋 |

## 3. 取得技能包

**A. 隨身碟**：用第 0 步複製到電腦裡的 bootstrap，它會先用一起複製過來的第一版（`<公司>.bundle`），不必等 GitHub。裝好後會自動刪掉電腦裡的這份複本（金鑰已經放進正式位置）：

```bash
bash "$HOME/CloudSkills-install/bootstrap.sh" "$HOME/CloudSkills-install/<代號>"
```

**B. 安裝碼**：從平台下載 bootstrap，用第 2 步的 `folder`：

```bash
curl -fsSL https://cloudskills-platform.glenwen.workers.dev/bootstrap.sh -o "$HOME/cloudskills-bootstrap.sh"
bash "$HOME/cloudskills-bootstrap.sh" "<第 2 步的 folder>"
```

| 結果 | 怎麼辦 |
|---|---|
| 最後說「下一步：讀 …SKILL.md」 | 成功，做第 4 步（路徑照它說的） |
| `下載失敗`、提到 Deploy key | 維護者還沒把這台的下載鑰匙加到 GitHub。請使用者聯絡維護者，加好後重跑同一個指令 |
| `找不到資料夾` | 代號打錯，或第 0 步還沒做（隨身碟還在的話回第 0 步） |
| `還沒有 git` | 回第 1 步 |

做完可以刪掉 `~/cloudskills-redeem.py`、`~/cloudskills-bootstrap.sh`（B 才有）。

## 4. 照正式的安裝說明做完

```text
~/<公司 repo 名稱>/cloudskills/skills/mnt-setup/SKILL.md      （例：~/JinDaSkills/cloudskills/skills/mnt-setup/SKILL.md）
```

第 3 步最後一行會印出確切的路徑。讀這份，照「一、安裝」做：先總檢查，跟使用者說要做哪些事，照順序補齊，最後再檢查一次、請使用者重開。金鑰那一項會顯示已經好了，不用再問資料夾或安裝碼。
