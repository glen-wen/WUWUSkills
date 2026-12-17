#!/usr/bin/env python3
"""提醒技能的紀錄：在 ~/.cloudskills/nudge-log.jsonl 加一行。

用法：
  log.py sent   --id <對話編號> --title <標題> --mode wake
  log.py listed --id <對話編號> --title <標題> --mode list
  log.py failed --id <對話編號> --title <標題> --note <原因>
  log.py run    --listed 3 --sent 2 --mode wake --note <有狀況才寫>

只用標準函式庫。時間一律記 UTC 的 ISO 格式。
"""
import argparse
import json
import os
import sys
from datetime import datetime, timezone

KINDS = ("sent", "listed", "failed", "run")


def main():
    parser = argparse.ArgumentParser(description="記一筆提醒紀錄")
    parser.add_argument("kind", choices=KINDS)
    parser.add_argument("--id")
    parser.add_argument("--title")
    parser.add_argument("--mode", choices=("wake", "list"))
    parser.add_argument("--note")
    parser.add_argument("--listed", type=int)
    parser.add_argument("--sent", type=int)
    parser.add_argument("--log", default=os.path.join(os.path.expanduser("~"), ".cloudskills", "nudge-log.jsonl"))
    args = parser.parse_args()

    if args.kind != "run" and not args.id:
        print(json.dumps({"ok": False, "error": "%s 要帶 --id" % args.kind}, ensure_ascii=False))
        sys.exit(2)

    row = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "kind": args.kind}
    for key in ("id", "title", "mode", "listed", "sent", "note"):
        value = getattr(args, key)
        if value not in (None, ""):
            row[key] = value

    os.makedirs(os.path.dirname(os.path.abspath(args.log)), exist_ok=True)
    with open(args.log, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(json.dumps({"ok": True, "logged": row}, ensure_ascii=False))


if __name__ == "__main__":
    main()
