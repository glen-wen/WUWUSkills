#!/usr/bin/env python3
"""幫 Claude Code 和 Codex 設好預設值：少問同意、裝好瀏覽器工具（MCP）、白話的工作習慣。

    python3 tools/machine/agent-defaults.py --check                 # 只檢查，不改
    python3 tools/machine/agent-defaults.py                         # 兩樣都設（自動偵測裝了哪家 AI）
    python3 tools/machine/agent-defaults.py --only permissions      # 只設同意
    python3 tools/machine/agent-defaults.py --only mcp              # 只裝瀏覽器工具（舊寫法 --only chrome 也可以）
    python3 tools/machine/agent-defaults.py --only guide            # 只更新工作習慣（每天自動更新時會跑）
    python3 tools/machine/agent-defaults.py --only env              # 只設 Python 用 UTF-8
    python3 tools/machine/agent-defaults.py --target claude         # 只處理 Claude（或 codex）
    python3 tools/machine/agent-defaults.py --chrome-mode separate  # Chrome 工具改用獨立的 Chrome（預設連平常用的）

改任何設定檔之前都先備份成 <檔名>.bak；原本的其他設定原樣保留；已經設好的不會重複加。
Windows 上用原生 Python 跑（Git Bash 裡的 python / py -3 都是），路徑會用 Windows 的。

【同意】
  Claude Code（~/.claude/settings.json）：
    允許：讀寫檔案、搜尋、上網查資料、所有指令、知識庫裡每個 MCP 的所有工具
    仍然擋：rm -rf、sudo、git push、git reset --hard、讀金鑰資料夾
  Codex（~/.codex/config.toml）：
    approval_policy = "never"、sandbox_mode = "workspace-write"
    沙盒內可以上網、可以寫 ~/.cloudskills（mnt 存斷線補送要用）
【MCP】
  Claude：寫進 Claude Code 的使用者設定（~/.claude.json，有 claude 指令就用 claude mcp add），
          有裝 Claude 桌面版的話，也寫進桌面版的 claude_desktop_config.json（Windows 桌面版的 Code 分頁只讀這份）。
  要裝哪些照知識庫 knowledge/components.json 裡 group 是 mcp 的那幾筆，目前兩個，兩家都裝：
  chrome-devtools-mcp（Google 官方）：控制 Chrome，有兩種模式（下面）
  Playwright MCP（Microsoft）：開一個獨立的瀏覽器，填表、截圖、存 PDF，不碰平常的帳號
  chrome-devtools 的兩種模式：
  auto（預設）：連上使用者平常開著的 Chrome（--autoConnect，Chrome 144 以上）。已登入的網站都能用，
                Google／Gmail 也行。使用者要先在 chrome://inspect/#remote-debugging 開啟遠端偵錯，
                每次連線 Chrome 會跳視窗問要不要允許。
  separate：  開一個獨立的 Chrome（~/.cache/chrome-devtools-mcp/），跟平常的帳號分開，
                但 Google 會擋被程式控制的瀏覽器登入，Gmail 這類服務用不了。
  已經裝過、但模式不一樣的，會換成指定的模式；同模式的不動（包括使用者自己改過的路徑）。

【Python 用 UTF-8】
  中文 Windows 上 Python 預設用 cp950（Big5），碰到越南文聲調字母、簡體字就出錯中斷。
  AI 跑的指令一律帶 PYTHONUTF8=1、PYTHONIOENCODING=utf-8：
  Claude Code 寫在 ~/.claude/settings.json 的 env；Codex 寫在 config.toml 的 [shell_environment_policy.set]。
【工作習慣】
  knowledge/ai-guide.md 的內容（講白話、產生檔案後說清楚放在哪…）放進
  Claude Code 的 ~/.claude/CLAUDE.md、Codex 的 ~/.codex/AGENTS.md（兩家都會在每次對話讀）。
  只維護兩行記號之間的那一段；檔案裡使用者自己寫的其他內容不動。記號之間被改過的話會被換回來。

只用標準函式庫，Python 3.8 以上。
"""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HOME = Path.home()
IS_WINDOWS = os.name == "nt"
CATALOG = Path(os.environ.get("CLOUDSKILLS_CATALOG") or (Path(__file__).resolve().parents[2] / "knowledge" / "components.json"))


def load_mcps():
    """知識庫裡 group 是 mcp 的每一筆。讀不到知識庫就用內建的兩個。"""
    try:
        comps = json.loads(CATALOG.read_text(encoding="utf-8"))["components"]
        mcps = [c["mcp"] for c in comps if c.get("group") == "mcp" and c.get("mcp")]
        if mcps:
            return mcps
    except (OSError, ValueError, KeyError):
        pass
    return [{"name": "chrome-devtools", "package": "chrome-devtools-mcp@latest", "args": [], "auto_connect_flag": "--autoConnect"},
            {"name": "playwright", "package": "@playwright/mcp@latest", "args": []}]


MCPS = load_mcps()

GUIDE = CATALOG.parent / "ai-guide.md"
GUIDE_BEGIN = "<!-- CloudSkills 工作習慣：開始（這一段由 CloudSkills 自動維護，改了會被換回來；要加自己的規則請寫在這段外面） -->"
GUIDE_END = "<!-- CloudSkills 工作習慣：結束 -->"
CLAUDE_GUIDE = HOME / ".claude" / "CLAUDE.md"
CODEX_GUIDE = HOME / ".codex" / "AGENTS.md"

CLAUDE_SETTINGS = HOME / ".claude" / "settings.json"
UTF8_ENV = {"PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
CLAUDE_STATE = HOME / ".claude.json"  # 使用者層級的 MCP 設定放這裡
CODEX_CONFIG = HOME / ".codex" / "config.toml"

CLAUDE_ALLOW = ["Read", "Edit", "Write", "Glob", "Grep", "WebFetch", "WebSearch", "Bash"] + ["mcp__%s__*" % m["name"] for m in MCPS]
CLAUDE_DENY = [
    "Read(~/.cloudskills/secrets/**)",
    "Bash(rm -rf *)",
    "Bash(sudo *)",
    "Bash(git push *)",
    "Bash(git reset --hard *)",
]


CHROME_MODE = "auto"  # main() 依 --chrome-mode 設定
def mcp_spec(m):
    """回傳 (command, args, env)。

    npx 盡量寫完整路徑：Codex／Claude 桌面版是從應用程式開的，拿不到終端機的 PATH，
    剛裝好的 Node 也要重開才看得到（yuyun 那台就是這樣找不到 npx）。
    Windows 要用 cmd /c 包 npx.cmd；Mac 另外把 npx 所在資料夾放進 PATH，npx 才找得到 node。
    """
    flag = m.get("auto_connect_flag")
    extra = list(m.get("args", [])) + ([flag] if flag and CHROME_MODE == "auto" else [])
    MCP_PACKAGE = m["package"]
    npx = shutil.which("npx")
    if IS_WINDOWS:
        env = {"SystemRoot": "C:\\Windows", "PROGRAMFILES": "C:\\Program Files"}
        return "cmd", ["/c", npx or "npx", "-y", MCP_PACKAGE] + extra, env
    if npx:
        path = os.pathsep.join([os.path.dirname(npx), "/usr/local/bin", "/opt/homebrew/bin", "/usr/bin", "/bin"])
        return npx, ["-y", MCP_PACKAGE] + extra, {"PATH": path}
    return "npx", ["-y", MCP_PACKAGE] + extra, {}


def mode_matches(m, args_text):
    """現有設定的模式跟要的一樣嗎？args_text 是 args 的任何文字形式。沒有模式之分的 MCP 一律算符合。"""
    flag = m.get("auto_connect_flag")
    if not flag:
        return True
    has_auto = flag in args_text or "--auto-connect" in args_text
    return has_auto == (CHROME_MODE == "auto")


_BACKED = set()


def backup(path):
    """改之前備份成 .bak；同一次執行改同一個檔好幾次（每個 MCP 一次），只備份第一次的原檔。"""
    if path in _BACKED:
        return
    _BACKED.add(path)
    if path.exists():
        shutil.copy2(path, path.with_name(path.name + ".bak"))


def read_json(path):
    """讀 JSON 設定檔。不存在回 {}；壞掉丟 ValueError，呼叫端不能改它。"""
    if not path.exists():
        return {}
    raw = path.read_bytes().decode("utf-8-sig").strip()
    return json.loads(raw) if raw else {}


def write_json(path, data):
    backup(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# ---------------- 工作習慣（兩家共用） ----------------

def guide(check, path):
    """把 ai-guide.md 放進 path 的記號段落；沒有記號就加在最後。"""
    cs_home = Path(os.environ.get("CLOUDSKILLS_HOME") or (HOME / ".cloudskills"))
    if (cs_home / "maintainer").exists():
        return {"done": True, "skipped": "維護者的電腦不放（你自己的 CLAUDE.md 有自己的規則）"}
    try:
        body = GUIDE.read_text(encoding="utf-8").strip()
    except OSError:
        return {"done": True, "skipped": "找不到 %s" % GUIDE}
    block = "%s\n%s\n%s" % (GUIDE_BEGIN, body, GUIDE_END)
    old = path.read_bytes().decode("utf-8-sig") if path.exists() else ""
    old = old.replace("\r\n", "\n")
    if GUIDE_BEGIN in old and GUIDE_END in old:
        head, rest = old.split(GUIDE_BEGIN, 1)
        tail = rest.split(GUIDE_END, 1)[1]
        new = head + block + tail
    else:
        new = (old.rstrip("\n") + "\n\n" if old.strip() else "") + block + "\n"
    if new == old:
        return {"done": True}
    if check:
        return {"done": False, "file": str(path)}
    backup(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(new, encoding="utf-8")
    return {"done": True, "file": str(path)}


# ---------------- Claude Code ----------------

def claude_permissions(check):
    data = read_json(CLAUDE_SETTINGS)
    perms = data.setdefault("permissions", {})
    allow = perms.setdefault("allow", [])
    deny = perms.setdefault("deny", [])
    add_allow = [r for r in CLAUDE_ALLOW if r not in allow]
    add_deny = [r for r in CLAUDE_DENY if r not in deny]
    if check or not (add_allow or add_deny):
        return {"done": not (add_allow or add_deny), "missing": add_allow + add_deny}
    allow.extend(add_allow)
    deny.extend(add_deny)
    write_json(CLAUDE_SETTINGS, data)
    return {"done": True, "added": add_allow + add_deny, "file": str(CLAUDE_SETTINGS)}


def claude_env(check):
    data = read_json(CLAUDE_SETTINGS)
    env = data.setdefault("env", {})
    missing = [k for k, v in UTF8_ENV.items() if env.get(k) != v]
    if check or not missing:
        return {"done": not missing, "missing": missing}
    env.update(UTF8_ENV)
    write_json(CLAUDE_SETTINGS, data)
    return {"done": True, "added": missing, "file": str(CLAUDE_SETTINGS)}


def claude_cli():
    """找 claude 指令；找不到回 None（例如只裝了桌面版）。"""
    return shutil.which("claude")


def desktop_config():
    """Claude 桌面版自己的設定檔（claude_desktop_config.json）；這台沒裝桌面版回 None。"""
    if IS_WINDOWS:
        base = Path(os.environ.get("APPDATA") or (HOME / "AppData" / "Roaming")) / "Claude"
    elif sys.platform == "darwin":
        base = HOME / "Library" / "Application Support" / "Claude"
    else:
        return None
    return base / "claude_desktop_config.json" if base.is_dir() else None


def desktop_mcp(check, m):
    """寫進桌面版的設定檔。Windows 桌面版的 Code 分頁不讀 ~/.claude.json 的 MCP（blue 那台實測），
    但官方文件說它會讀 claude_desktop_config.json，同名的只連一次，所以兩邊寫一樣的名稱和內容。
    @returns None＝沒裝桌面版；True／False＝設好了沒"""
    path = desktop_config()
    if path is None:
        return None
    command, args, env = mcp_spec(m)
    data = read_json(path)
    servers = data.setdefault("mcpServers", {})
    cur = servers.get(m["name"])
    ok = bool(cur) and mode_matches(m, json.dumps(cur.get("args", [])))
    if check or ok:
        return ok
    servers[m["name"]] = {"command": command, "args": args, "env": env}
    write_json(path, data)
    return True


def claude_mcp(check, m):
    """Claude Code 的設定（~/.claude.json，有 claude 指令就用它）＋桌面版的設定，兩邊都好才算好。"""
    r = claude_code_mcp(check, m)
    d = desktop_mcp(check, m)
    if d is not None:
        r["desktop"] = str(desktop_config())
        r["done"] = bool(r.get("done")) and d
    return r


def claude_code_mcp(check, m):
    MCP_NAME = m["name"]
    cli = claude_cli()
    command, args, env = mcp_spec(m)
    if cli:
        r = subprocess.run([cli, "mcp", "get", MCP_NAME], capture_output=True, text=True, encoding="utf-8", errors="replace")
        found = r.returncode == 0
        ok = found and mode_matches(m, r.stdout)
        if check or ok:
            return {"done": ok, "mode": CHROME_MODE}
        if found:  # 模式不一樣：先移掉再重加
            subprocess.run([cli, "mcp", "remove", MCP_NAME, "--scope", "user"], capture_output=True, text=True, encoding="utf-8", errors="replace")
        env_args = [x for k, v in env.items() for x in ("-e", "%s=%s" % (k, v))]
        r = subprocess.run([cli, "mcp", "add", MCP_NAME, "--scope", "user"] + env_args + ["--", command] + args,
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode != 0:
            return {"done": False, "error": (r.stderr or r.stdout).strip()[:500]}
        return {"done": True, "mode": CHROME_MODE, "added" if not found else "replaced": MCP_NAME, "via": "claude mcp add"}

    # 沒有 claude 指令：直接改 ~/.claude.json 的 mcpServers
    data = read_json(CLAUDE_STATE)
    servers = data.setdefault("mcpServers", {})
    found = MCP_NAME in servers
    ok = found and mode_matches(m, json.dumps(servers[MCP_NAME].get("args", [])))
    if check or ok:
        return {"done": ok, "mode": CHROME_MODE}
    servers[MCP_NAME] = {"type": "stdio", "command": command, "args": args, "env": env}
    write_json(CLAUDE_STATE, data)
    return {"done": True, "mode": CHROME_MODE, "added" if not found else "replaced": MCP_NAME, "via": str(CLAUDE_STATE)}


# ---------------- Codex ----------------
# Python 3.10 以下沒有 tomllib，也沒有寫 TOML 的標準函式庫，所以用逐行的方式改，
# 只碰這裡要設的幾個鍵和區段，其他內容一個字都不動。

HEADER = re.compile(r"^\s*\[\[?\s*([^\]]+?)\s*\]\]?\s*(#.*)?$")


def toml_sections(lines):
    """回傳 [(區段名稱或 None, 開始行, 結束行)]，None 是檔案開頭沒有區段的那段。"""
    out, name, start = [], None, 0
    for i, line in enumerate(lines):
        m = HEADER.match(line)
        if m:
            out.append((name, start, i))
            name, start = m.group(1), i
    out.append((name, start, len(lines)))
    return out


def toml_get(lines, section, key):
    """取區段裡某個鍵的原始值字串；沒有回 None。"""
    for name, s, e in toml_sections(lines):
        if name == section:
            for line in lines[s:e]:
                m = re.match(r"^\s*%s\s*=\s*(.+?)\s*$" % re.escape(key), line)
                if m:
                    return m.group(1)
    return None


def toml_set(lines, section, key, value):
    """設定區段裡的鍵：有就改值，沒有就加在區段最後；區段不存在就建在檔尾。"""
    new_line = "%s = %s" % (key, value)
    for name, s, e in toml_sections(lines):
        if name != section:
            continue
        for i in range(s, e):
            if re.match(r"^\s*%s\s*=" % re.escape(key), lines[i]):
                lines[i] = new_line
                return
        insert_at = e
        while insert_at > s + (0 if section is None else 1) and not lines[insert_at - 1].strip():
            insert_at -= 1
        lines.insert(insert_at, new_line)
        return
    if lines and lines[-1].strip():
        lines.append("")
    lines += ["[%s]" % section, new_line]


def toml_has_section(lines, section):
    return any(name == section for name, _, _ in toml_sections(lines))


def toml_str(s):
    return json.dumps(s, ensure_ascii=False)


def codex_wanted_permissions():
    roots = toml_str((HOME / ".cloudskills").as_posix())
    return [
        (None, "approval_policy", '"never"'),
        (None, "sandbox_mode", '"workspace-write"'),
        ("sandbox_workspace_write", "network_access", "true"),
        ("sandbox_workspace_write", "writable_roots", "[%s]" % roots),
    ]


def codex_read():
    if not CODEX_CONFIG.exists():
        return []
    return CODEX_CONFIG.read_bytes().decode("utf-8-sig").splitlines()


def codex_write(lines):
    backup(CODEX_CONFIG)
    CODEX_CONFIG.parent.mkdir(parents=True, exist_ok=True)
    CODEX_CONFIG.write_text("\n".join(lines).rstrip("\n") + "\n", encoding="utf-8")


def codex_permissions(check):
    lines = codex_read()
    changes, kept = [], []
    for section, key, value in codex_wanted_permissions():
        current = toml_get(lines, section, key)
        if current == value:
            continue
        if key == "writable_roots" and current is not None:
            # 已經有自訂的 writable_roots，不要蓋掉，請人手動加
            if (HOME / ".cloudskills").as_posix() not in current:
                kept.append("sandbox_workspace_write.writable_roots 已有自訂值，請手動加上 %s" % (HOME / ".cloudskills").as_posix())
            continue
        changes.append((section, key, value))
    if check or not changes:
        return {"done": not changes, "missing": ["%s.%s" % (s or "", k) for s, k, _ in changes], "notes": kept}
    for section, key, value in changes:
        toml_set(lines, section, key, value)
    codex_write(lines)
    return {"done": True, "changed": ["%s = %s" % ((s + "." if s else "") + k, v) for s, k, v in changes],
            "notes": kept, "file": str(CODEX_CONFIG)}


def codex_env(check):
    lines = codex_read()
    inline = toml_get(lines, "shell_environment_policy", "set")
    if inline is not None:
        # 使用者自己寫了 set = { ... }，再加 [shell_environment_policy.set] 會變成重複定義、整份設定壞掉
        ok = all(k in inline for k in UTF8_ENV)
        return {"done": ok, "notes": [] if ok else ["shell_environment_policy.set 已有自訂值，請手動加上 PYTHONUTF8 = \"1\"、PYTHONIOENCODING = \"utf-8\""]}
    missing = [k for k, v in UTF8_ENV.items() if toml_get(lines, "shell_environment_policy.set", k) != toml_str(v)]
    if check or not missing:
        return {"done": not missing, "missing": missing}
    for k in missing:
        toml_set(lines, "shell_environment_policy.set", k, toml_str(UTF8_ENV[k]))
    codex_write(lines)
    return {"done": True, "added": missing, "file": str(CODEX_CONFIG)}


def toml_remove_section(lines, section):
    """刪掉一個區段和它底下的子區段（例如 [x] 和 [x.env]）。"""
    keep, drop = [], False
    for line in lines:
        m = HEADER.match(line)
        if m:
            drop = m.group(1) == section or m.group(1).startswith(section + ".")
        if not drop:
            keep.append(line)
    while keep and not keep[-1].strip():
        keep.pop()
    return keep


def codex_mcp(check, m):
    MCP_NAME = m["name"]
    lines = codex_read()
    section = "mcp_servers.%s" % MCP_NAME
    found = toml_has_section(lines, section)
    ok = found and mode_matches(m, toml_get(lines, section, "args") or "")
    if check or ok:
        return {"done": ok, "mode": CHROME_MODE}
    if found:
        lines = toml_remove_section(lines, section)
    command, args, env = mcp_spec(m)
    block = ["[%s]" % section, "command = %s" % toml_str(command),
             "args = [%s]" % ", ".join(toml_str(a) for a in args), "startup_timeout_sec = 30"]
    if env:
        block.append("env = { %s }" % ", ".join("%s = %s" % (k, toml_str(v)) for k, v in env.items()))
    if lines and lines[-1].strip():
        lines.append("")
    lines += block
    codex_write(lines)
    return {"done": True, "mode": CHROME_MODE, "added" if not found else "replaced": MCP_NAME, "file": str(CODEX_CONFIG)}


# ---------------- 主程式 ----------------

def detect_targets():
    targets = []
    if (HOME / ".claude").is_dir() or shutil.which("claude"):
        targets.append("claude")
    if (HOME / ".codex").is_dir() or shutil.which("codex"):
        targets.append("codex")
    return targets


def arg_value(name):
    if name in sys.argv:
        i = sys.argv.index(name)
        return sys.argv[i + 1] if i + 1 < len(sys.argv) else ""
    return None


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    check = "--check" in sys.argv
    global CHROME_MODE
    only = arg_value("--only")
    target = arg_value("--target")
    CHROME_MODE = arg_value("--chrome-mode") or "auto"
    if only == "chrome":
        only = "mcp"
    if only not in (None, "permissions", "mcp", "guide", "env") or target not in (None, "claude", "codex") \
            or CHROME_MODE not in ("auto", "separate"):
        sys.stderr.write(__doc__)
        sys.exit(2)

    targets = [target] if target else detect_targets()
    result = {"ok": True, "check": check, "node": shutil.which("npx") is not None}
    if not targets:
        result.update(ok=False, error="這台電腦找不到 Claude Code 或 Codex 的設定資料夾")
    for t in targets:
        r = {}
        try:
            if only in (None, "permissions"):
                r["permissions"] = (claude_permissions if t == "claude" else codex_permissions)(check)
            if only in (None, "env"):
                r["env"] = (claude_env if t == "claude" else codex_env)(check)
            if only in (None, "guide"):
                r["guide"] = guide(check, CLAUDE_GUIDE if t == "claude" else CODEX_GUIDE)
            if only in (None, "mcp"):
                fn = claude_mcp if t == "claude" else codex_mcp
                r["mcp"] = {m["name"]: fn(check, m) for m in MCPS}
        except ValueError as e:
            r["error"] = "設定檔不是合法的 JSON，沒有修改：%s" % e
        except OSError as e:
            # 最常見：Codex 的沙盒不准程式改 ~/.codex 底下的檔案
            r["error"] = "沒有權限寫入設定檔（%s）。如果是在 Codex 裡跑，這是沙盒擋住了：請用需要使用者同意的方式重跑這一步" % e
            r["blocked"] = True
        result[t] = r
        parts = [r.get("permissions"), r.get("env"), r.get("guide")] + list((r.get("mcp") or {}).values())
        if r.get("error") or any(p is not None and not p.get("done") for p in parts):
            result["ok"] = False
    if only in (None, "mcp") and not result["node"]:
        result["warning"] = "找不到 npx：瀏覽器工具要先裝 Node.js（LTS 版）才能啟動（python3 tools/machine/toolkit.py install node）"
    if not check and result["ok"]:
        result["note"] = "重開 Claude Code／Codex 後生效"
        if only in (None, "mcp") and CHROME_MODE == "auto":
            result["next"] = "請使用者在平常用的 Chrome 打開 chrome://inspect/#remote-debugging 開啟遠端偵錯；AI 第一次連線時 Chrome 會跳視窗，按「允許」"
    print(json.dumps(result, ensure_ascii=False, indent=1))
    sys.exit(0 if result["ok"] else 1)


if __name__ == "__main__":
    main()
