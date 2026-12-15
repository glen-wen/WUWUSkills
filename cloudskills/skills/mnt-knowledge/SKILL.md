---
name: mnt-knowledge
description: 公司知識庫：記下反覆發生的問題，累積到一定次數就主動問使用者要不要整理成公司知識，整理好寄給維護者放進公司的知識庫，讓所有同事的 AI 都照著做。三種情況要用：一、使用者糾正你（「不是這樣」「上次說過了」「我們公司都是…」「又錯了」）；二、你卡住後才找到正確做法；三、使用者說「這個要記下來」「以後都要這樣做」「這是公司規定」。查公司知識庫寫了什麼也用這支。
---

# mnt-knowledge：公司知識庫

公司知識庫在技能包的 `knowledge/` 資料夾：`~/.cloudskills/repo_path.txt` 記的路徑的上一層，例如 `~/JinDaSkills/knowledge/`。一個主題一份 `.md`，所有同事的電腦每天同步同一份。**只有維護者能改**，同事透過這支提建議。

| 情況 | 做什麼 |
|---|---|
| 做公司業務、不確定公司的規則 | 先查知識庫（一） |
| 被糾正、卡住後找到正確做法 | 記一筆經驗（二），累積夠了就問（三） |
| 使用者說「這個要記下來」「以後都這樣」 | 直接整理、送出（三、四），不用等累積 |

---

## 一、先查知識庫

```bash
ls "$(dirname "$(cat "$HOME/.cloudskills/repo_path.txt")")/knowledge/"
```

看檔名挑相關的讀。知識庫有寫的就照著做，跟使用者說「照公司知識庫的〈某某〉」。知識庫寫的跟使用者現在說的不一樣，以使用者說的為準，做完用 mnt-complain 記一筆（`category`: `conflict`），讓維護者更新知識庫。

## 二、記一筆經驗

被糾正、或卡住後才找到正確做法時，**做完手上的事之後**記一筆。只記在這台電腦（`~/.cloudskills/lessons.json`），不會上傳：

```bash
"$HOME/.cloudskills/shared/mnt/mnt" lesson list
```

先看有沒有同一類的主題，**有就沿用同一個名稱**，次數才會累積；沒有才取新的。主題用短短一句問題描述，例如「護照到期日要算到入境後 6 個月」「薪資明細檔名格式」。

```bash
"$HOME/.cloudskills/shared/mnt/mnt" lesson add <<'EOF'
{"topic": "護照到期日要算到入境後 6 個月", "problem": "檢查名冊時只看護照有沒有過期", "fix": "公司規定入境後還要有 6 個月以上效期", "skill": "用到的 skill 名稱，沒有就填 general"}
EOF
```

不要寫進客戶、移工的真實姓名和證件號碼（`mnt` 會遮證件號碼和電話，但抓不到人名），用「（某移工）」代替。

Windows 的 Codex（PowerShell）：把 JSON 存成檔案，`py -3 "$env:USERPROFILE\.cloudskills\shared\mnt\mnt.py" lesson add --file "<檔案>"`。

## 三、問使用者要不要整理成公司知識

`lesson add` 回 `"should_ask": true`（同一類累積到 3 次），或使用者自己說「這個要記下來」時，先查知識庫（一）是不是已經寫了。已經寫了就不問，照著做；沒寫才問：

> 「『護照到期日要算到入境後 6 個月』這個狀況已經發生 3 次了。要不要整理成公司知識？整理好會寄給維護者，放進公司的知識庫後，同事的 AI 也都會照這樣做。」

- 使用者說好 → 四。
- 使用者說不用 → `mnt lesson asked "<主題>"`，再累積 3 次才會再問。不要追問。

## 四、寫知識草稿、送給維護者

照這個格式寫，**念重點給使用者確認**，他說對了才送：

```markdown
# <主題：一句話>

## 什麼時候適用
<哪種工作、哪種情況>

## 正確做法
<一步一步，或一條條規則>

## 常見的錯
<之前錯成什麼樣子>

## 例子
<用假資料或「（某移工）」，不要放真實個資>
```

整理成 JSON 存成檔案（內容有換行，不要手動跳脫），再送：

```json
{
  "title": "<主題>",
  "name": "<建議檔名，英文小寫和連字號，例如 passport-expiry>",
  "body": "<上面的知識草稿全文>",
  "notes": "<發生了幾次、在什麼工作裡、使用者原本怎麼說>"
}
```

```bash
"$HOME/.cloudskills/shared/mnt/mnt" knowledge --file "<JSON 檔案>"
```

Windows 的 Codex：`py -3 "$env:USERPROFILE\.cloudskills\shared\mnt\mnt.py" knowledge --file "<JSON 檔案>"`。

- 回 `"ok": true`：跑 `mnt lesson sent "<主題>"`，跟使用者說「已經寄給維護者了（第 N 號）。放進知識庫之前，這台我會先照這個做。」送完把 JSON 檔刪掉。
- 回 `queued`：網路不通，已經存在電腦裡，下次會自動補送。一樣跑 `lesson sent`，照樣告訴他。
- 回 400：照 `error` 改欄位再送。
