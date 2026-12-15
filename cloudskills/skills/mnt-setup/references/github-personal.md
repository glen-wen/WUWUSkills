# 用使用者自己的 GitHub 帳號讀私人 repo（少用）

> 公司的 skill repo（例如 JinDaSkills）**不用走這節**：它用維護者發的下載鑰匙，安裝時（mnt-setup 一、安裝）就接好了，員工不需要 GitHub 帳號。這節是給「使用者有自己的 GitHub 帳號，想讓 AI 讀他自己被邀請的其他私人 repo」用的。

### 為什麼瀏覽器看得到、AI 卻讀不到

瀏覽器登入 GitHub，跟這台電腦的 git 登入是**兩件事**。git 沒登入時，GitHub 把它當陌生人，私人 repo 一律回「找不到」（`Repository not found`），不會說是權限問題。所以要讓這台電腦的 git 用使用者的 GitHub 帳號登入一次。

先確認兩件事，任何一個不對，登入了也讀不到：

- 使用者已經**接受 repo 的邀請**：用瀏覽器打開 `https://github.com/<擁有者>/<repo>`，看得到程式碼就是接受了；看到邀請通知就請他按「Accept」。
- 等一下登入的，要是**收到邀請的那個 GitHub 帳號**（有些人有好幾個帳號）。

### 1. 裝 GitHub 官方工具 `gh`

```bash
gh --version 2>/dev/null || echo 沒有gh
```

沒有就直接裝（Codex 裡要申請同意），裝完請使用者**重開 Claude Code／Codex**：

- Windows：`winget install --id GitHub.cli -e --accept-source-agreements --accept-package-agreements`
- Mac：`brew install gh`（沒有 brew 就請使用者到 <https://cli.github.com> 下載）

### 2. 看是不是已經登入

```bash
gh auth status
```

印出 `Logged in to github.com account <帳號>` 而且帳號對，就跳到第 4 步。

### 3. 登入（使用者在瀏覽器按同意，密碼不經過你）

登入指令會一直等到使用者在瀏覽器完成，所以放到背景跑，把驗證碼讀出來給使用者：

```bash
L="$HOME/.cloudskills/gh-login.log"; mkdir -p "$HOME/.cloudskills"
gh auth login --hostname github.com --git-protocol https --web --skip-ssh-key > "$L" 2>&1 < /dev/null &
sleep 5; cat "$L"
```

輸出裡有 `one-time code: XXXX-XXXX`（8 碼驗證碼，不是密碼，可以給使用者看）。跟使用者說：

> 請用瀏覽器打開 <https://github.com/login/device>，用你收到 repo 邀請的那個 GitHub 帳號，輸入驗證碼 **XXXX-XXXX**，再按「Authorize」。好了跟我說。

使用者說好了之後，跑 `gh auth status` 確認登入成功。

**背景執行不成功**（看不到驗證碼、或指令被沙盒擋掉）：請使用者自己開一個終端機（Windows 開「Git Bash」，Mac 開「終端機」），貼上 `gh auth login --web` 照畫面做，好了再跟你說。

### 4. 讓 git 用這組登入

```bash
gh auth setup-git
```

### 5. 確認讀得到

用使用者要讀的那個 repo 測試：

```bash
git ls-remote https://github.com/<擁有者>/<repo>.git HEAD
```

| 結果 | 意思 | 怎麼辦 |
|---|---|---|
| 印出一串編號和 `HEAD` | 成功 | 告訴使用者可以了 |
| `Repository not found` | 登入的帳號沒有權限 | 跑 `gh auth status` 看登入的是哪個帳號，跟使用者確認是不是收到邀請的那個；不是就 `gh auth logout` 後回第 3 步 |
| 連不上 | 沒網路，或被 Codex 沙盒擋 | Codex 裡申請同意後重跑 |

