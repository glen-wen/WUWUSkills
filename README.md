# WUWUSkills

WUWU 的技能包（私人 repo）。員工電腦只裝這一個 repo，每天自動更新。

```
WUWUSkills/
├── cloudskills/   通用的安裝、檢查、回報、抱怨（從 CloudSkills 同步過來，不要在這裡改）
├── skills/        WUWU 自己的業務 skill
└── knowledge/     公司知識庫：共通的規則、做法、常見錯誤
```

## cloudskills/ 怎麼來的

維護者在 CloudSkills 改好後跑 `tools/admin/sync-companies.sh`，它會整包覆蓋這裡的 `cloudskills/` 並存成一個版本。在這裡直接改會被擋下來（同步時偵測到改動就停）。

## 怎麼裝到員工電腦

維護者用 CloudSkills 的 `tools/admin/issue-machine.sh <代號> <名字> glen-wen/WUWUSkills` 發這台的金鑰（平台金鑰＋這個 repo 的唯讀下載鑰匙），用隨身碟或安裝碼帶過去，照 `cloudskills/docs/start.md` 裝到 `~/WUWUSkills`。員工不需要 GitHub 帳號，也不能推改動。

## skills/ 結構

```
skills/
  <工具包>/          業務 skill 的總管
  <工具包>-*/        子技能
  _shared/           共用的腳本、規則（不會被當成 skill 裝；從 ~/WUWUSkills/skills/_shared/ 引用）
  wuwu-check/        確認這個技能包有裝好
```

名稱一律用英文（Windows 上中文路徑容易出問題）。
