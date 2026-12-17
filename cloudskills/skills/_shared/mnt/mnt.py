#!/usr/bin/env python3
"""CloudSkills 的 mnt 小工具：回報錯誤、抱怨、技能需求。

用法（內容一律用 JSON 從標準輸入傳，避免 Windows 命令列的中文、引號、換行問題）：

    mnt report    <<'EOF'
    {"skill": "...", "error_type": "tool", "severity": "blocking", "message": "..."}
    EOF

    mnt complain  <<'EOF'
    {"skill": "...", "source": "staff", "category": "asks_too_much", "severity": "minor",
     "situation": "...", "staff_quote": "..."}
    EOF

    mnt request   --file 需求.json     # 技能需求（mnt-newskill）：{"title", "name", "body"（SOP）, "skill_md", "notes"（試跑結果）}
    mnt knowledge --file 知識.json     # 公司知識建議（mnt-knowledge）：{"title", "name"（檔名）, "body"（知識草稿）, "notes"（發生紀錄）}
    mnt cue       --file 紀錄.json     # 口頭禪紀錄（公司自己的 cue-* 技能用，不寄信）：{"type"（rethink／explain／note／candidate）, "quote"（原話）, "situation"（情境）, "target"（對象）, "judgement"（判斷）}

    經驗紀錄（只存在這台電腦的 lessons.json，不上傳；mnt-knowledge 用）：
    mnt lesson add <<'EOF'             # {"topic": "主題", "problem": "發生什麼", "fix": "正確做法", "skill": "..."}
    mnt lesson list                    # 每個主題累積幾次
    mnt lesson asked <主題>            # 問過了、使用者說先不要：再累積 3 次才會再問
    mnt lesson sent <主題>             # 已經整理成公司知識送出，不再問

    做過的工作（只存本機；同一類累積 3 次就問要不要做成技能，mnt-newskill 用）：
    mnt task add <<'EOF'               # {"topic": "工作類別", "summary": "這次做了什麼", "files": "用到哪些檔案"}
    mnt task list | asked <類別> | made <類別>

    草稿技能試用（只存本機；用 2 次就問要不要送給維護者）：
    mnt draft used <技能名稱> | list | asked <技能名稱> | sent <技能名稱>

    mnt mine [--kind skill]            # 我送出的回報、需求後來怎樣了（處理中、已上架哪一版、不做的原因）

    mnt report --file 內容.json   # 不用標準輸入，改讀檔案（Windows 的 Codex／PowerShell 用這個）

    mnt health    # 確認金鑰和連線
    mnt flush     # 補送之前斷線存下來的

設定（都在 ~/.cloudskills/ 底下）：
    secrets/PLATFORM_TOKEN.txt  平台金鑰
    platform_url.txt            平台網址（也可用環境變數 CLOUDSKILLS_URL 覆蓋）
    VERSION                     目前裝的 skill 版本，回報時自動帶上
    outbox/                     斷線時暫存，下次呼叫自動補送

只用標準函式庫，Python 3.8 以上。
"""
import json
import os
import re
import sys
import time
import uuid
import urllib.error
import urllib.request
from pathlib import Path

HOME = Path(os.environ.get("CLOUDSKILLS_HOME") or (Path.home() / ".cloudskills"))
OUTBOX = HOME / "outbox"
TIMEOUT = 10

# mnt 的指令 → 平台上的回報種類。全部送到 /reports，用 kind 分；每種要哪些欄位定義在平台的 platform/src/kinds.json
# 加新種類：平台的 kinds.json 加一段，這裡加一行
KINDS = {"report": "error", "complain": "complaint", "request": "skill", "knowledge": "knowledge", "cue": "cue"}


def _mrz_label(m):
    """MRZ 候選：有 << 填充字，或夠長又有夠多數字，才當成 MRZ。

    單純「一長串大寫英數」可能是雜湊或常數，不要誤遮。
    mask.ts 有同一個判斷，改這裡要一起改那邊。
    """
    chunk = m.group(0)
    if "<<" in chunk:
        return "[MRZ]"
    if len(chunk) >= 36 and sum(c.isdigit() for c in chunk) >= 6:
        return "[MRZ]"
    return chunk


# 跟 platform/src/mask.ts 同一份規則，改一邊要改另一邊；共用測試在 tests/mask_cases.json
# 依序套用：MRZ 一定要排最前面，否則後面的規則會先咬掉它的片段，整行就拼不回來。
MASK_RULES = [
    # 護照資料頁下方的 MRZ，一行 44 字。裡面有護照號、生日、效期，有些國家還放身分證號
    (re.compile(r"(?<![A-Z0-9<])[A-Z0-9<]{30,44}(?![A-Z0-9<])"), _mrz_label),
    (re.compile(r"(?<![A-Za-z0-9])[A-Z][12]\d{8}(?!\d)"), "[身分證]"),
    (re.compile(r"(?<![A-Za-z0-9])[A-Z][89A-D]\d{8}(?!\d)"), "[居留證]"),
    (re.compile(r"(?<![A-Za-z0-9])[A-Z]{1,2}\d{6,8}[A-Z]?(?![A-Za-z0-9])"), "[護照]"),
    # 字母數字交錯的證號，例如 L898902C3。上一條結尾再接數字就接不住
    (re.compile(r"(?<![A-Za-z0-9])[A-Z]{1,2}\d{5,8}[A-Z]\d{0,2}(?![A-Za-z0-9])"), "[護照]"),
    (re.compile(r"(?<!\d)09\d{2}[- ]?\d{3}[- ]?\d{3}(?!\d)"), "[電話]"),
    (re.compile(r"\+\d{2,3}[- ]?\d{1,4}[- ]?\d{3,4}[- ]?\d{3,4}(?!\d)"), "[電話]"),
]


def mask(text):
    """把字串裡的個資換成標籤；不是字串就原樣回傳。"""
    if not isinstance(text, str):
        return text
    for pattern, label in MASK_RULES:
        text = pattern.sub(label, text)
    return text


def read_text(path):
    """讀設定檔：去掉 BOM 和頭尾空白（記事本存檔常見）。讀不到回 None。"""
    try:
        return path.read_bytes().decode("utf-8-sig").strip() or None
    except OSError:
        return None


def platform_url():
    url = os.environ.get("CLOUDSKILLS_URL") or read_text(HOME / "platform_url.txt")
    if not url:
        fail("找不到平台網址：請設定 ~/.cloudskills/platform_url.txt")
    return url.rstrip("/")


def token():
    t = read_text(HOME / "secrets" / "PLATFORM_TOKEN.txt")
    if not t:
        fail("找不到平台金鑰：請放進 ~/.cloudskills/secrets/PLATFORM_TOKEN.txt")
    return t


class Offline(Exception):
    """連不上平台，或平台回 5xx：可以存起來之後補送。"""


def request(method, path, payload=None):
    """呼叫平台。4xx 回傳 (status, body)；連不上或 5xx 丟 Offline。"""
    data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        platform_url() + path,
        data=data,
        method=method,
        headers={
            "Authorization": "Bearer " + token(),
            "Content-Type": "application/json; charset=utf-8",
            "User-Agent": "cloudskills-mnt/1",
            "X-CloudSkills-Version": read_text(HOME / "VERSION") or "",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as res:
            return res.status, json.loads(res.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        if e.code >= 500:
            raise Offline("平台錯誤 %s" % e.code)
        try:
            return e.code, json.loads(body)
        except ValueError:
            return e.code, {"ok": False, "error": body[:200]}
    except (urllib.error.URLError, OSError) as e:
        raise Offline(str(getattr(e, "reason", e)))


def save_outbox(kind, payload):
    OUTBOX.mkdir(parents=True, exist_ok=True)
    name = "%d-%s-%s.json" % (time.time() * 1000, kind, uuid.uuid4().hex[:6])
    (OUTBOX / name).write_text(json.dumps({"kind": kind, "payload": payload}, ensure_ascii=False), encoding="utf-8")
    return name


def flush_outbox():
    """依時間順序補送。遇到連不上就停，留到下次；被平台拒絕（4xx）的移到 outbox/rejected/。"""
    if not OUTBOX.is_dir():
        return {"sent": 0, "left": 0}
    sent = 0
    files = sorted(OUTBOX.glob("*.json"))
    for i, f in enumerate(files):
        try:
            item = json.loads(f.read_text(encoding="utf-8"))
            payload = item["payload"]
            payload.setdefault("kind", KINDS[item["kind"]])   # 舊版存的沒有 kind
            status, _ = request("POST", "/reports", payload)
        except Offline:
            return {"sent": sent, "left": len(files) - i}
        except (ValueError, KeyError):
            status = 400
        if status < 300:
            f.unlink()
            sent += 1
        else:
            rejected = OUTBOX / "rejected"
            rejected.mkdir(exist_ok=True)
            f.replace(rejected / f.name)
    return {"sent": sent, "left": 0}


def read_stdin_json():
    """內容從標準輸入讀；有 --file <路徑> 就讀那個檔（Windows 的 PowerShell 用這個，管線會把中文弄壞）。"""
    if "--file" in sys.argv:
        i = sys.argv.index("--file")
        try:
            raw = Path(sys.argv[i + 1]).read_bytes().decode("utf-8-sig")
        except (IndexError, OSError) as e:
            fail("讀不到 --file 指定的檔案：%s" % e)
    else:
        raw = sys.stdin.buffer.read().decode("utf-8-sig")
    try:
        data = json.loads(raw)
    except ValueError as e:
        fail("標準輸入不是合法的 JSON：%s" % e)
    if not isinstance(data, dict):
        fail("標準輸入要是一個 JSON 物件")
    return data


def submit(kind):
    payload = {k: mask(v) for k, v in read_stdin_json().items()}
    payload["kind"] = KINDS[kind]
    if not payload.get("skill_version"):
        version = read_text(HOME / "VERSION")
        if version:
            payload["skill_version"] = version
    try:
        status, body = request("POST", "/reports", payload)
    except Offline as e:
        name = save_outbox(kind, payload)
        out({"ok": True, "queued": name, "reason": "連不上平台，已存在本機，下次呼叫 mnt 會自動補送", "detail": str(e)})
        return
    if status >= 300:
        out({"ok": False, "status": status, **body}, code=2)
    body["outbox"] = flush_outbox()
    out(body)


# 只存在這台電腦的計數紀錄：同一個主題累積到一定次數，回 should_ask=true，AI 就問使用者。
#   lesson：被糾正的經驗 → 要不要整理成公司知識（mnt-knowledge）
#   task  ：做過的多步驟工作 → 要不要做成技能（mnt-newskill）
#   draft ：草稿技能用了幾次 → 要不要送給維護者（mnt-newskill）
COUNTERS = {
    "lesson": {"file": "lessons.json", "every": 3, "need": ("topic", "problem"), "done": "sent"},
    "task": {"file": "tasks.json", "every": 3, "need": ("topic", "summary"), "done": "made"},
    "draft": {"file": "drafts.json", "every": 2, "need": (), "done": "sent"},
}


def load_counter(cfg):
    try:
        return json.loads((HOME / cfg["file"]).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"topics": {}}


def save_counter(cfg, data):
    HOME.mkdir(parents=True, exist_ok=True)
    (HOME / cfg["file"]).write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def topic_summary(cfg, name, t):
    count = len(t["entries"])
    should_ask = (not t.get("sent")) and count - t.get("asked_at", 0) >= cfg["every"]
    return {"topic": name, "count": count, "sent": bool(t.get("sent")), "should_ask": should_ask}


def counter(kind, args):
    """mnt lesson|task add|list|asked <主題>|sent（made）<主題>；mnt draft used|list|asked|sent <技能名稱>"""
    cfg = COUNTERS[kind]
    data = load_counter(cfg)
    topics = data.setdefault("topics", {})
    sub = args[0] if args else ""
    if sub == "add" and kind != "draft":
        item = {k: mask(v) for k, v in read_stdin_json().items()}
        name = str(item.get("topic") or "").strip()
        if not name or any(not item.get(k) for k in cfg["need"]):
            fail("%s 必填" % "、".join(cfg["need"]))
        entry = {"at": time.strftime("%Y-%m-%dT%H:%M:%S")}
        entry.update({k: v for k, v in item.items() if k != "topic"})
        t = topics.setdefault(name, {"entries": []})
        t["entries"].append(entry)
        save_counter(cfg, data)
        out({"ok": True, **topic_summary(cfg, name, t)})
    if sub == "used" and kind == "draft" and len(args) == 2:
        t = topics.setdefault(args[1], {"entries": []})
        t["entries"].append({"at": time.strftime("%Y-%m-%dT%H:%M:%S")})
        save_counter(cfg, data)
        out({"ok": True, **topic_summary(cfg, args[1], t)})
    if sub == "list":
        out({"ok": True, "topics": sorted((topic_summary(cfg, n, t) for n, t in topics.items()), key=lambda x: -x["count"])})
    if sub in ("asked", "sent", cfg["done"]) and len(args) == 2:
        t = topics.get(args[1])
        if t is None:
            fail("沒有這個主題：%s（先跑 mnt %s list 看名稱）" % (args[1], kind))
        if sub == "asked":
            t["asked_at"] = len(t["entries"])
        else:
            t["sent"] = True
        save_counter(cfg, data)
        out({"ok": True, **topic_summary(cfg, args[1], t)})
    if kind == "draft":
        fail("用法：mnt draft used <技能名稱> | list | asked <技能名稱> | sent <技能名稱>")
    fail("用法：mnt %s add | list | asked <主題> | %s <主題>" % (kind, cfg["done"]))


def mine(args):
    """我送出的回報、需求後來怎樣了（只看得到這台電腦送的）"""
    path = "/reports/mine"
    if "--kind" in args and args.index("--kind") + 1 < len(args):
        path += "?kind=" + args[args.index("--kind") + 1]
    try:
        status, body = request("GET", path)
    except Offline as e:
        out({"ok": False, "error": "offline", "detail": str(e)}, code=1)
    if status >= 300:
        out({"ok": False, "status": status, **body}, code=2)
    out(body)


def health():
    try:
        status, body = request("GET", "/health")
    except Offline as e:
        out({"ok": False, "error": "offline", "detail": str(e)}, code=1)
    if status >= 300:
        out({"ok": False, "status": status, **body}, code=2)
    body["outbox"] = flush_outbox()
    out(body)


def out(obj, code=0):
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
    sys.stdout.flush()
    sys.exit(code)


def fail(msg):
    out({"ok": False, "error": msg}, code=2)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd in KINDS:
        submit(cmd)
    elif cmd in COUNTERS:
        counter(cmd, sys.argv[2:])
    elif cmd == "mine":
        mine(sys.argv[2:])
    elif cmd == "health":
        health()
    elif cmd == "flush":
        out({"ok": True, **flush_outbox()})
    else:
        sys.stderr.write(__doc__)
        sys.exit(2)


if __name__ == "__main__":
    main()
