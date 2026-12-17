#!/usr/bin/env python3
"""nudge-scan 的候選計算：讀對話索引和提醒紀錄，印出停滯的對話。

只讀每個對話的編號、標題、最後更新時間，不讀對話內容。
只用標準函式庫。結果以 JSON 印到標準輸出。

讀不到索引時印 {"ok": false, "error": "..."} 並以代碼 2 結束，
呼叫的技能要把這個當成「讀不到」回報，不能當成空清單。

唯一會寫入的地方：發現使用者回去用過某個被提醒的對話時，
在紀錄檔補一行 kind 為 reset 的紀錄（--no-write 可以關掉）。
"""
import argparse
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone

HOME = os.path.expanduser("~")


def parse_time(value):
    """把 ISO 字串、秒或毫秒的時間戳轉成有時區的 datetime；看不懂回 None。"""
    if isinstance(value, (int, float)):
        seconds = value / 1000 if value > 1e11 else value
        return datetime.fromtimestamp(seconds, tz=timezone.utc)
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip()
    if re.fullmatch(r"\d+(\.\d+)?", text):
        return parse_time(float(text))
    text = re.sub(r"[zZ]$", "+00:00", text)
    # 舊版 Python 只接受 3 或 6 位的小數秒
    text = re.sub(r"\.(\d+)", lambda m: "." + (m.group(1) + "000000")[:6], text)
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.astimezone()
    return parsed


def read_index(path, id_field, title_field, time_field):
    """讀 JSONL 索引，同一個編號取最後更新時間最新的那一筆。"""
    sessions = {}
    bad = 0
    with open(path, encoding="utf-8-sig") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except ValueError:
                bad += 1
                continue
            sid = row.get(id_field) if isinstance(row, dict) else None
            when = parse_time(row.get(time_field)) if isinstance(row, dict) else None
            if not sid or when is None:
                bad += 1
                continue
            sid = str(sid)
            if sid not in sessions or when > sessions[sid]["updated"]:
                sessions[sid] = {"id": sid, "title": str(row.get(title_field) or ""), "updated": when}
    return sessions, bad


def read_log(path):
    """讀提醒紀錄，回傳每個對話依時間排好的紀錄。"""
    per_session = {}
    if not os.path.exists(path):
        return per_session
    with open(path, encoding="utf-8-sig") as handle:
        for line in handle:
            try:
                row = json.loads(line)
            except ValueError:
                continue
            when = parse_time(row.get("at"))
            if row.get("id") and when and row.get("kind") in ("sent", "listed", "reset"):
                per_session.setdefault(str(row["id"]), []).append((when, row["kind"]))
    for rows in per_session.values():
        rows.sort(key=lambda item: item[0])
    return per_session


def archived_ids(directory, ids):
    """封存資料夾裡，檔名含有對話編號的那些編號。"""
    if not directory or not os.path.isdir(directory):
        return set()
    names = " ".join(os.listdir(directory))
    return {sid for sid in ids if sid in names}


def main():
    parser = argparse.ArgumentParser(description="列出停滯、該提醒的對話")
    parser.add_argument("--index", default=os.path.join(HOME, ".codex", "session_index.jsonl"))
    parser.add_argument("--log", default=os.path.join(HOME, ".cloudskills", "nudge-log.jsonl"))
    parser.add_argument("--id-field", default="id")
    parser.add_argument("--title-field", default="thread_name")
    parser.add_argument("--time-field", default="updated_at")
    parser.add_argument("--archived-dir", default=None)
    parser.add_argument("--min-idle-hours", type=float, default=24)
    parser.add_argument("--max-age-days", type=float, default=14)
    parser.add_argument("--max-unanswered", type=int, default=2)
    parser.add_argument("--grace-minutes", type=float, default=10)
    parser.add_argument("--now", default=None, help="測試用：把現在當成這個時間")
    parser.add_argument("--no-write", action="store_true", help="不在紀錄檔補 reset")
    args = parser.parse_args()

    def fail(message):
        print(json.dumps({"ok": False, "error": message}, ensure_ascii=False, indent=1))
        sys.exit(2)

    now = parse_time(args.now) if args.now else datetime.now(timezone.utc)
    if now is None:
        fail("--now 的時間格式看不懂")
    if not os.path.exists(args.index):
        fail("找不到對話索引檔：" + args.index)
    try:
        sessions, bad = read_index(args.index, args.id_field, args.title_field, args.time_field)
    except (OSError, UnicodeDecodeError) as error:
        fail("對話索引檔打不開：%s" % error)
    if not sessions:
        fail("對話索引檔讀到 0 筆可用的資料（%d 行看不懂）。欄位名稱可能變了，目前用的是 %s、%s、%s"
             % (bad, args.id_field, args.title_field, args.time_field))

    archived_dir = args.archived_dir
    if archived_dir is None:
        archived_dir = os.path.join(os.path.dirname(os.path.abspath(args.index)), "archived_sessions")
    archived = archived_ids(archived_dir, sessions.keys())
    log = read_log(args.log)
    grace = timedelta(minutes=args.grace_minutes)

    counts = {"read": len(sessions), "unreadable_lines": bad, "archived": 0,
              "too_recent": 0, "too_old": 0, "stopped": 0}
    candidates, stopped, resets = [], [], []
    for session in sessions.values():
        if session["id"] in archived:
            counts["archived"] += 1
            continue
        unanswered, last_nudge = 0, None
        for when, kind in log.get(session["id"], []):
            if kind == "reset":
                unanswered, last_nudge = 0, None
            else:
                unanswered, last_nudge = unanswered + 1, when
        if last_nudge and session["updated"] > last_nudge + grace:
            unanswered = 0
            resets.append(session)
        idle = now - session["updated"]
        entry = {"id": session["id"], "title": session["title"],
                 "updated_at": session["updated"].isoformat(),
                 "idle_hours": round(idle.total_seconds() / 3600, 1),
                 "unanswered": unanswered}
        if idle < timedelta(hours=args.min_idle_hours):
            counts["too_recent"] += 1
        elif idle > timedelta(days=args.max_age_days):
            counts["too_old"] += 1
        elif unanswered >= args.max_unanswered:
            counts["stopped"] += 1
            stopped.append(entry)
        else:
            candidates.append(entry)

    if resets and not args.no_write:
        os.makedirs(os.path.dirname(os.path.abspath(args.log)), exist_ok=True)
        with open(args.log, "a", encoding="utf-8") as handle:
            for session in resets:
                handle.write(json.dumps({"at": now.isoformat(), "kind": "reset", "id": session["id"],
                                         "note": "使用者回去用過"}, ensure_ascii=False) + "\n")

    candidates.sort(key=lambda item: -item["idle_hours"])
    print(json.dumps({"ok": True, "now": now.isoformat(), "index": args.index, "counts": counts,
                      "candidates": candidates, "stopped": stopped}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
