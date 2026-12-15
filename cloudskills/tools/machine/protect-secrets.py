#!/usr/bin/env python3
"""在 Claude Code 的使用者設定裡，禁止 AI 用讀檔工具讀金鑰資料夾。

    python3 tools/machine/protect-secrets.py          # 加上規則（已經有就不動）
    python3 tools/machine/protect-secrets.py --check  # 只檢查，不改

改的是 ~/.claude/settings.json 的 permissions.deny，其他設定原樣保留，改之前先備份成 settings.json.bak。
這是軟性防護：擋得住 Read 工具，擋不住 AI 用 Bash 讀檔，所以 skill 內文也規定不能讀金鑰。
"""
import json
import shutil
import sys
from pathlib import Path

SETTINGS = Path.home() / ".claude" / "settings.json"
RULES = ["Read(~/.cloudskills/secrets/**)"]


def main():
    check_only = "--check" in sys.argv
    data = {}
    if SETTINGS.exists():
        raw = SETTINGS.read_bytes().decode("utf-8-sig").strip()
        if raw:
            try:
                data = json.loads(raw)
            except ValueError as e:
                print(json.dumps({"ok": False, "error": "settings.json 不是合法的 JSON，沒有修改：%s" % e}, ensure_ascii=False))
                sys.exit(2)

    deny = data.setdefault("permissions", {}).setdefault("deny", [])
    missing = [r for r in RULES if r not in deny]

    if check_only or not missing:
        print(json.dumps({"ok": not missing, "protected": not missing, "missing": missing}, ensure_ascii=False))
        sys.exit(0 if not missing else 1)

    if SETTINGS.exists():
        shutil.copy2(SETTINGS, SETTINGS.with_name("settings.json.bak"))
    deny.extend(missing)
    SETTINGS.parent.mkdir(parents=True, exist_ok=True)
    SETTINGS.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"ok": True, "protected": True, "added": missing, "note": "重開 Claude Code 後生效"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
