---
name: wuwu-check
description: 確認 WUWU 技能包（WUWUSkills）有沒有裝好、裝的是哪一版。使用者問「WUWU 的技能有裝好嗎」「WUWU 技能包是哪一版」「WUWU 的 skill 有沒有更新」時使用。
---

# wuwu-check：確認 WUWU 技能包

```bash
R="$(dirname "$(cat "$HOME/.cloudskills/repo_path.txt" 2>/dev/null)")"
git -C "$R" log -1 --format='版本 %h（%cd）%n%s' --date=format:'%Y-%m-%d %H:%M' 2>/dev/null || echo 沒有裝
```

`~/.cloudskills/repo_path.txt` 記的是技能包裡的 `cloudskills` 資料夾，上一層就是 WUWUSkills（通常是 `~/WUWUSkills`）。

- 印出版本：跟使用者說「WUWU 技能包已裝好，版本 …，最後更新 …」。
- 印出 `沒有裝`：用 mnt-setup「一、安裝」。
- 想拿最新版：用 mnt-setup「三、更新」。
