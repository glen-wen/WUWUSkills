#!/usr/bin/env python3
"""照知識庫（knowledge/components.json）檢查、安裝每台電腦要的東西。安裝和檢查共用這一份清單。

    python3 tools/machine/toolkit.py check                 # 一張表：每樣東西有沒有、什麼版本
    python3 tools/machine/toolkit.py check --json          # 給 AI 讀的版本
    python3 tools/machine/toolkit.py install               # 把缺的、不是 MCP 的裝起來（依 needs 的順序）
    python3 tools/machine/toolkit.py install py-whisper    # 只裝指定的（會先補它需要的）
    python3 tools/machine/toolkit.py list                  # 列出知識庫裡有哪些、各是做什麼的

MCP（瀏覽器工具）不在這裡裝，是寫進 Claude／Codex 的設定：tools/machine/agent-defaults.py。check 會順便列出 MCP 的狀態。
裝了 Git、Python、Node 之後要重開 Claude Code／Codex 才找得到；結果裡 restart_needed 會說。
install 邊做邊把進度印到 stderr（每一樣開始、結束，久的每 20 秒報一次，下載的會說已經下載多少），
最後的結果（JSON）印到 stdout。AI 被使用者問「還沒好嗎」時看 stderr 的最後幾行就知道做到哪。
Windows 用原生 Python 跑。只用標準函式庫，Python 3.8 以上。
"""
import json
import os
import re
import shutil
import plistlib
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
CATALOG = Path(os.environ.get("CLOUDSKILLS_CATALOG") or (HERE.parents[1] / "knowledge" / "components.json"))
IS_WINDOWS = os.name == "nt"
OS_KEY = "windows" if IS_WINDOWS else ("mac" if sys.platform == "darwin" else "linux")


def load():
    """知識庫裡這個系統用得到的（有 platforms 的只給列出的系統）。"""
    comps = json.loads(CATALOG.read_text(encoding="utf-8"))["components"]
    return [c for c in comps if OS_KEY in c.get("platforms", [OS_KEY])]


def find_python():
    """跟 mnt 外殼一樣：--version 真的印出 Python 3 才算（Windows 有假的 python3）。"""
    for cand in (["python3"], ["python"], ["py", "-3"]):
        if not shutil.which(cand[0]):
            continue
        try:
            out = subprocess.run(cand + ["--version"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20)
        except (OSError, subprocess.SubprocessError):
            continue
        text = (out.stdout + out.stderr).strip()
        if text.startswith("Python 3"):
            return cand, text
    return None, ""


# 子程序一律用 UTF-8：繁中 Windows 預設是 cp950，中文輸出會讓 Python 讀不回來
UTF8_ENV = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}


def say(msg):
    """進度訊息：印到 stderr、馬上送出（AI 把輸出導到檔案時也看得到）。"""
    sys.stderr.write(msg + "\n")
    sys.stderr.flush()


def run(cmd, timeout=60):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, env=UTF8_ENV)
        return r.returncode, (r.stdout + r.stderr).strip()
    except (OSError, subprocess.SubprocessError) as e:
        return 127, str(e)


PROGRESS_EVERY = int(os.environ.get("CLOUDSKILLS_PROGRESS_EVERY") or 20)   # 測試時調短


def dir_mb(path):
    total = 0
    for root, _, files in os.walk(path):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return total // (1024 * 1024)


def shell(cmd, timeout=1800, progress_dir=None):
    """安裝指令用 shell 跑：Windows 是 cmd.exe（winget 在那裡），Mac 是 /bin/sh。
    跑超過 20 秒就每 20 秒報一次進度；有 progress_dir（下載到哪）就順便說已經下載多少。"""
    start = time.time()
    with tempfile.TemporaryFile() as out:
        try:
            p = subprocess.Popen(cmd, shell=True, stdout=out, stderr=subprocess.STDOUT, env=UTF8_ENV)
        except OSError as e:
            return 127, str(e)
        last = start
        while p.poll() is None:
            time.sleep(1)
            now = time.time()
            if now - start > timeout:
                p.kill()
                return 124, "超過 %d 分鐘還沒好，先停掉" % (timeout // 60)
            if now - last >= PROGRESS_EVERY:
                last = now
                got = "，已經下載 %d MB" % dir_mb(expand(progress_dir)) if progress_dir else ""
                say("    …還在進行（%d 分 %02d 秒%s）" % ((now - start) // 60, (now - start) % 60, got))
        out.seek(0)
        return p.returncode, out.read().decode("utf-8", "replace").strip()


def expand(p):
    return os.path.expanduser(os.path.expandvars(p))


def check_one(c, py):
    """回傳 (ok, 說明)。MCP 回 None，交給 agent-defaults。"""
    chk = c.get("check")
    if not chk:
        return None, ""
    t = chk["type"]
    if t == "command":
        if not shutil.which(chk["cmd"][0]):
            return False, "沒有"
        code, out = run(chk["cmd"])
        first = (out.splitlines()[0] if out else "")[:60]
        if code != 0 or chk.get("expect", "") not in first:
            return False, first or "執行失敗"
        if chk.get("min_major"):
            m = re.search(r"(\d+)", first)
            if not m or int(m.group(1)) < chk["min_major"]:
                return False, "%s（要 %s 以上）" % (first, chk["min_major"])
        return True, first
    if t == "python":
        return (True, py[1]) if py[0] else (False, "沒有")
    if t == "file":
        for p in chk["paths"].get(OS_KEY, []):
            if os.path.exists(expand(p)):
                if not chk.get("min_major"):
                    return True, "有"
                v = app_version(expand(p))
                if not v:
                    return True, "有（看不出版本）"
                if int(v.split(".")[0]) < chk["min_major"]:
                    return False, "%s（要 %s 以上）" % (v, chk["min_major"])
                return True, v
        return False, "沒有"
    if t in ("pip", "python_code"):
        if not py[0]:
            return False, "沒有 Python"
        code = "import " + ", ".join(chk["imports"]) if t == "pip" else chk["code"]
        rc, out = run(py[0] + ["-c", code])
        return (True, "有") if rc == 0 else (False, "沒有")
    return False, "不認得的檢查方式：%s" % t


def app_version(path):
    """程式的版本號，看不出來回 None。
    Mac 的 .app 讀 Contents/Info.plist；Windows 的 Chrome 旁邊有一個用版本號命名的資料夾（例：155.0.8059.80）。"""
    try:
        if path.endswith(".app"):
            with open(os.path.join(path, "Contents", "Info.plist"), "rb") as f:
                return plistlib.load(f).get("CFBundleShortVersionString")
        names = [n for n in os.listdir(os.path.dirname(path)) if re.match(r"^\d+(\.\d+){3}$", n)]
        return max(names, key=lambda n: [int(x) for x in n.split(".")]) if names else None
    except (OSError, ValueError, plistlib.InvalidFileException):
        return None


def mcp_status():
    """問 agent-defaults 各 MCP 有沒有寫進 Claude／Codex 的設定。"""
    rc, out = run([sys.executable, str(HERE / "agent-defaults.py"), "--only", "mcp", "--check"])
    try:
        data = json.loads(out)
    except ValueError:
        return {}
    status = {}
    for target in ("claude", "codex"):
        for name, r in (data.get(target, {}).get("mcp") or {}).items():
            status.setdefault(name, []).append("%s %s" % (target, "✓" if r.get("done") else "✗"))
    return status


def width(text):
    """終端機顯示寬度：中文字佔兩格。"""
    import unicodedata
    return sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in text)


def pad(text, n):
    return text + " " * max(0, n - width(text))


def cmd_check(as_json):
    comps = load()
    py = find_python()
    mcp = mcp_status()
    rows = []
    for c in comps:
        if c["group"] == "mcp":
            st = mcp.get(c["mcp"]["name"], [])
            ok = bool(st) and all(s.endswith("✓") for s in st)
            rows.append({"id": c["id"], "name": c["name"], "ok": ok, "detail": "、".join(st) or "這台沒有 Claude／Codex", "mcp": True})
        else:
            ok, detail = check_one(c, py)
            rows.append({"id": c["id"], "name": c["name"], "ok": ok, "detail": detail, "required": c.get("required", False)})
    missing = [r["id"] for r in rows if not r["ok"] and (r.get("mcp") or r.get("required"))]
    optional = [r["id"] for r in rows if not r["ok"] and not r.get("mcp") and not r.get("required")]
    if as_json:
        print(json.dumps({"ok": not missing, "missing": missing, "optional_not_installed": optional, "items": rows}, ensure_ascii=False))
    else:
        w = max(width(r["name"]) for r in rows)
        for r in rows:
            mark = "✓" if r["ok"] else ("✗" if (r.get("mcp") or r.get("required")) else "·")
            print("%s %s  %s" % (mark, pad(r["name"], w), r["detail"] + ("" if r["ok"] or mark == "✗" else "（選配，要用再裝）")))
        if optional:
            print("\n· 是選配：要用時 python3 tools/machine/toolkit.py install <id>（%s）" % "、".join(optional))
        if missing:
            mcps = [i for i in missing if i.startswith("mcp-")]
            others = [i for i in missing if not i.startswith("mcp-")]
            if others:
                print("\n補裝：python3 tools/machine/toolkit.py install")
            if mcps:
                print("瀏覽器工具：python3 tools/machine/agent-defaults.py --only mcp")
    sys.exit(0 if not missing else 1)


def order(comps, wanted):
    """依 needs 排順序，把需要的先補進來。"""
    by_id = {c["id"]: c for c in comps}
    out, seen = [], set()

    def visit(i):
        if i in seen or i not in by_id:
            return
        seen.add(i)
        for n in by_id[i].get("needs", []):
            visit(n)
        out.append(by_id[i])

    for i in wanted:
        visit(i)
    return out


def install_cmds(c, py):
    inst = c.get("install", {})
    cmds = inst.get(OS_KEY) or inst.get("all") or []
    pystr = " ".join('"%s"' % x if " " in x else x for x in py[0]) if py[0] else "python3"
    return [x.replace("{python}", pystr) for x in cmds]


def cmd_install(ids):
    comps = load()
    by_id = {c["id"]: c for c in comps}
    unknown = [i for i in ids if i not in by_id]
    if unknown:
        print(json.dumps({"ok": False, "error": "知識庫裡沒有：%s" % "、".join(unknown)}, ensure_ascii=False))
        sys.exit(2)
    wanted = ids or [c["id"] for c in comps if c.get("required") and c["group"] != "mcp"]
    results, restart = [], False
    todo = [c for c in order(comps, wanted) if c["group"] != "mcp"]
    for n, c in enumerate(todo, 1):
        py = find_python()
        ok, detail = check_one(c, py)
        if ok:
            results.append({"id": c["id"], "status": "已經有", "detail": detail})
            continue
        if any(n in by_id and by_id[n]["group"] != "mcp" and not check_one(by_id[n], py)[0] for n in c.get("needs", [])):
            results.append({"id": c["id"], "status": "跳過", "detail": "要先裝好 %s，重開 Claude Code／Codex 後再跑一次" % "、".join(c["needs"])})
            continue
        cmds = install_cmds(c, py)
        if not cmds:
            results.append({"id": c["id"], "status": "要手動", "detail": c.get("manual", "")})
            continue
        status, detail = "已安裝", ""
        t0 = time.time()
        say("[%d/%d] 安裝 %s%s" % (n, len(todo), c["name"], "（%s）" % c["slow"] if c.get("slow") else ""))
        for cmd in cmds:
            rc, out = shell(cmd, progress_dir=c.get("progress_dir"))
            if rc != 0 and "externally-managed-environment" in out:  # Homebrew 的 Python 不准 pip --user
                rc, out = shell(cmd + " --break-system-packages", progress_dir=c.get("progress_dir"))
            if rc != 0:
                status, detail = "失敗", out[-600:]
                break
        if status == "已安裝":
            ok, _ = check_one(c, find_python())
            if not ok and c.get("restart_after_install"):
                status, detail = "已安裝，要重開", "重開 Claude Code／Codex 後才找得到"
                restart = True
            elif not ok:
                status, detail = "裝了但檢查不到", c.get("manual", "")
        if c.get("restart_after_install") and status.startswith("已安裝"):
            restart = True
        say("    %s %s（%d 秒）" % ("✓" if status.startswith("已安裝") else "✗", status, time.time() - t0))
        results.append({"id": c["id"], "status": status, "detail": detail, "manual": c.get("manual") if status in ("失敗", "裝了但檢查不到") else None})
    failed = [r for r in results if r["status"] in ("失敗", "裝了但檢查不到", "要手動")]
    print(json.dumps({"ok": not failed, "restart_needed": restart, "results": results}, ensure_ascii=False, indent=1))
    sys.exit(0 if not failed else 1)


def cmd_list():
    for c in load():
        print("%-20s %s%s\n%-20s %s" % (c["id"], c["name"], "" if c.get("required") else "（選配）", "", c.get("why", "")))


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    a = sys.argv[1:]
    if not a or a[0] not in ("check", "install", "list"):
        sys.stderr.write(__doc__)
        sys.exit(2)
    if a[0] == "check":
        cmd_check("--json" in a)
    elif a[0] == "install":
        cmd_install([x for x in a[1:] if not x.startswith("--")])
    else:
        cmd_list()


if __name__ == "__main__":
    main()
