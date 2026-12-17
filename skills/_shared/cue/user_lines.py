#!/usr/bin/env python3
"""把最近幾天使用者自己打的話，從這台電腦的 AI 對話紀錄裡列出來。cue-learn 用。

用法：
    python3 user_lines.py [--days 7] [--max-chars 300] [--stats]

    Windows：py -3 user_lines.py --days 7

讀哪裡（兩個都讀，沒有的就跳過）：
    Codex        ~/.codex/sessions/<年>/<月>/<日>/rollout-*.jsonl
                 （有設環境變數 CODEX_HOME 就用那裡）
    Claude Code  ~/.claude/projects/<專案>/<對話編號>.jsonl
                 （有設環境變數 CLAUDE_CONFIG_DIR 就用那裡）

印出什麼：一行一句，JSON 格式
    {"at": "時間", "app": "codex 或 claude", "session": "對話編號前八碼",
     "n": 這句是這場對話的第幾句, "turns_after": 這句之後這場對話還有幾句, "text": "原話"}

    --stats 只印統計（幾場對話、幾句話），不印內容。

只列使用者親手打的話：AI 的回覆、工具輸出、系統自動塞進去的說明都不列。
每句最多留 --max-chars 個字，太長的多半是貼上的資料，不是口頭禪。

這支腳本只讀不寫，也不連網路。印出來的內容留在這台電腦，不要整份存檔或送出去。

只用標準函式庫，Python 3.8 以上。
"""
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path


def arg(name, default):
    if name in sys.argv:
        try:
            return int(sys.argv[sys.argv.index(name) + 1])
        except (IndexError, ValueError):
            pass
    return default


def is_typed(text):
    """是不是人打的：系統塞進去的內容都用 <標籤> 開頭，或是固定的提示語。"""
    t = text.strip()
    if not t or t.startswith("<") or t.startswith("[Request interrupted"):
        return False
    if t.startswith("Caveat:") or t.startswith("# AGENTS.md") or t.startswith("This session is being continued"):
        return False
    return True


def parse_time(value):
    """ISO 時間字串轉成有時區的 datetime；轉不了回 None。"""
    if not isinstance(value, str):
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def read_jsonl(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                try:
                    item = json.loads(line)
                except ValueError:
                    continue
                if isinstance(item, dict):
                    yield item
    except OSError:
        return


def texts_of(content, kinds):
    """content 可能是字串，也可能是一串 {type, text}。只取 kinds 裡的文字段。"""
    if isinstance(content, str):
        return [content]
    out = []
    if isinstance(content, list):
        for part in content:
            if isinstance(part, dict) and part.get("type") in kinds and isinstance(part.get("text"), str):
                out.append(part["text"])
    return out


def codex_lines(path):
    """Codex：type 是 response_item、payload 是 role=user 的 message，文字在 content[].text（type=input_text）。"""
    for item in read_jsonl(path):
        payload = item.get("payload")
        if item.get("type") != "response_item" or not isinstance(payload, dict):
            continue
        if payload.get("type") != "message" or payload.get("role") != "user":
            continue
        for text in texts_of(payload.get("content"), ("input_text", "text")):
            yield item.get("timestamp"), text


def claude_lines(path):
    """Claude Code：type 是 user、不是子代理、不是系統訊息，文字在 message.content（字串，或 type=text 的段落）。"""
    for item in read_jsonl(path):
        if item.get("type") != "user" or item.get("isSidechain") or item.get("isMeta"):
            continue
        message = item.get("message")
        if not isinstance(message, dict) or message.get("role") != "user":
            continue
        for text in texts_of(message.get("content"), ("text",)):
            yield item.get("timestamp"), text


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    days = arg("--days", 7)
    max_chars = arg("--max-chars", 300)
    since = datetime.now(timezone.utc) - timedelta(days=days)
    since_ts = time.time() - days * 86400

    codex_home = Path(os.environ.get("CODEX_HOME") or (Path.home() / ".codex"))
    claude_home = Path(os.environ.get("CLAUDE_CONFIG_DIR") or (Path.home() / ".claude"))
    sources = [
        ("codex", codex_home / "sessions", "rollout-*.jsonl", codex_lines),
        ("claude", claude_home / "projects", "*.jsonl", claude_lines),
    ]

    rows, sessions = [], 0
    for app, root, pattern, reader in sources:
        if not root.is_dir():
            continue
        for path in root.rglob(pattern):
            try:
                if path.stat().st_mtime < since_ts:
                    continue
            except OSError:
                continue
            lines = []
            for stamp, text in reader(path):
                if not is_typed(text):
                    continue
                at = parse_time(stamp)
                lines.append((at, " ".join(text.split())))
            if not lines:
                continue
            session = path.stem.replace("rollout-", "")[-36:][:8]
            total = len(lines)
            kept = 0
            for n, (at, text) in enumerate(lines, 1):
                if at is not None and at < since:
                    continue
                kept += 1
                rows.append({
                    "at": at.astimezone().strftime("%Y-%m-%d %H:%M") if at else "",
                    "app": app, "session": session, "n": n, "turns_after": total - n,
                    "text": text[:max_chars] + ("…" if len(text) > max_chars else ""),
                })
            if kept:
                sessions += 1

    rows.sort(key=lambda r: (r["at"], r["session"], r["n"]))
    if "--stats" in sys.argv:
        by_app = {}
        for r in rows:
            by_app[r["app"]] = by_app.get(r["app"], 0) + 1
        print(json.dumps({"ok": True, "days": days, "sessions": sessions, "lines": len(rows), "by_app": by_app},
                         ensure_ascii=False))
        return
    for r in rows:
        print(json.dumps(r, ensure_ascii=False))


if __name__ == "__main__":
    main()
