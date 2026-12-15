#!/usr/bin/env python3
"""總檢查：這台電腦的 CloudSkills 裝好了沒、還缺哪幾件事。只看，不改任何東西。

    python3 tools/machine/doctor.py          # 一張表＋「要做的事」
    python3 tools/machine/doctor.py --json   # 給 AI 讀：items（每一項）、actions（照順序要做的事）

安裝（mnt-setup）＝ doctor → 照 actions 做 → 再 doctor，全部 ✓ 才算裝好。
檢查＝只跑 doctor。兩邊用同一張表。

六類，照這個順序檢查，也照這個順序補：
  1 軟體     知識庫（knowledge/components.json）裡預設要裝的
  2 金鑰     平台金鑰、公司 repo 的下載鑰匙
  3 技能包   這台的技能包 repo 是 git、CloudSkills 和公司的 skill 都已裝到 AI 讀的資料夾、沒有舊版留下的東西
  4 GitHub   repo 指向 GitHub、用這台的下載鑰匙連得上，之後能每天更新
  5 AI 設定  少問同意、白話的工作習慣、兩個瀏覽器工具
  6 平台＋更新 連得上回報平台、每天自動更新已設定
Windows 用原生 Python 跑。只用標準函式庫。
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
HOME = Path.home()
CS_HOME = Path(os.environ.get("CLOUDSKILLS_HOME") or (HOME / ".cloudskills"))
SECRETS = CS_HOME / "secrets"
IS_WINDOWS = os.name == "nt"


# 子程序一律用 UTF-8：繁中 Windows 預設是 cp950，中文輸出會讓 Python 讀不回來（blue 那台就當掉）
UTF8 = {"PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}


def run(cmd, timeout=40, env=None):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout,
                           env={**os.environ, "GIT_TERMINAL_PROMPT": "0", **UTF8, **(env or {})})
        return r.returncode, (r.stdout + r.stderr).strip()
    except (OSError, subprocess.SubprocessError) as e:
        return 127, str(e)


def find_bash():
    """Windows 的原生 Python 找不到 Git Bash 的話，從 git.exe 的位置推回去。"""
    b = shutil.which("bash")
    if b and not (IS_WINDOWS and "system32" in b.lower()):  # Windows 的 System32\bash.exe 是 WSL，不能用
        return b
    git = shutil.which("git")
    if git:
        for cand in (Path(git).parents[1] / "bin" / "bash.exe", Path(git).parents[1] / "usr" / "bin" / "bash.exe"):
            if cand.exists():
                return str(cand)
    return None


def py_json(script, *args):
    rc, out = run([sys.executable, str(HERE / script), *args], timeout=120)
    try:
        return json.loads(out)
    except ValueError:
        return {}


def read_lines(p):
    try:
        return [l.split() for l in p.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]
    except OSError:
        return []


def detect_targets():
    t = []
    if (HOME / ".claude").is_dir() or shutil.which("claude"):
        t.append("claude")
    if (HOME / ".codex").is_dir() or shutil.which("codex"):
        t.append("codex")
    return t


# 每個要做的事：照這個順序做。needs_user＝要使用者提供東西（隨身碟或安裝碼）或去找維護者
ACTIONS = {
    "install_tools":  {"title": "補裝缺少的軟體", "cmd": "python3 tools/machine/toolkit.py install"},
    "import_keys":    {"title": "放金鑰（要隨身碟上這台的資料夾，或維護者給的安裝碼）", "needs_user": True,
                       "cmd": "bash tools/machine/import-secrets.sh <隨身碟上這台的資料夾>  或  python3 tools/machine/redeem.py <安裝碼>"},
    "connect_github": {"title": "把技能包接上 GitHub（之後才能每天更新）", "cmd": "bash tools/machine/connect-github.sh"},
    "cleanup_legacy": {"title": "整理舊版留下的資料夾（改名備份，不刪）", "cmd": "python3 tools/machine/cleanup-legacy.py"},
    "install_skills": {"title": "安裝技能包到 AI 讀的資料夾", "cmd": "bash tools/machine/install-local.sh"},
    "ask_admin_keys": {"title": "請維護者確認 GitHub 上有這台的下載鑰匙", "needs_user": True,
                       "cmd": "（維護者電腦）python3 tools/admin/machines.py"},
    "agent_defaults": {"title": "設定少問同意、講白話、裝兩個瀏覽器工具", "cmd": "python3 tools/machine/agent-defaults.py"},
    "ask_admin_token": {"title": "請維護者換一把平台金鑰（這台的金鑰錯了或被停用）", "needs_user": True,
                        "cmd": "（維護者電腦）跟 Claude 說「幫 <代號> 換金鑰」"},
    "check_network":  {"title": "確認這台電腦能上網、公司網路沒擋 GitHub／Cloudflare", "needs_user": True, "cmd": ""},
    "schedule":       {"title": "設定每天 08:30 自動更新", "cmd": "bash tools/machine/schedule-update.sh install 08:30"},
}
ORDER = list(ACTIONS)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    as_json = "--json" in sys.argv
    items, need = [], set()

    def item(group, name, ok, detail="", action=None):
        items.append({"group": group, "name": name, "ok": bool(ok), "detail": detail})
        if not ok and action:
            need.add(action)

    # 1 軟體
    tk = py_json("toolkit.py", "check", "--json")
    for it in tk.get("items", []):
        if it.get("mcp"):
            continue
        if not it["ok"] and not it.get("required"):
            continue  # 選配沒裝不算
        item("1 軟體", it["name"], it["ok"], it["detail"], "install_tools")

    # 2 金鑰
    repo_line = (read_lines(CS_HOME / "repo.txt") or [[]])[0]   # 發電腦時記的：<repo 名稱> <網址>
    item("2 金鑰", "平台金鑰", (SECRETS / "PLATFORM_TOKEN.txt").is_file() and (SECRETS / "PLATFORM_TOKEN.txt").stat().st_size > 0,
         "", "import_keys")
    if len(repo_line) >= 2 and (repo_line[1].startswith("git@") or repo_line[1].startswith("ssh://")):
        k = SECRETS / ("GITHUB_DEPLOY_KEY_%s.txt" % repo_line[0])
        item("2 金鑰", "下載鑰匙：%s" % repo_line[0], k.is_file(), "", "import_keys")

    # 3 技能包
    is_git = run(["git", "-C", str(REPO), "rev-parse", "--git-dir"])[0] == 0
    root = Path(run(["git", "-C", str(REPO), "rev-parse", "--show-toplevel"])[1]) if is_git else REPO
    label = root.name if root != REPO else "CloudSkills"
    item("3 技能包", "%s 是用 git 管理的" % label, is_git, str(root), "connect_github")
    head = run(["git", "-C", str(root), "rev-parse", "--short", "HEAD"])[1] if is_git else ""
    installed_ver = (CS_HOME / "VERSION").read_text(encoding="utf-8").strip() if (CS_HOME / "VERSION").exists() else ""
    dests = [HOME / ".claude" / "skills"] + ([HOME / ".agents" / "skills"] if "codex" in detect_targets() else [])
    maintainer = (CS_HOME / "maintainer").exists()
    skill_dirs = [REPO / "skills"] + ([root / "skills"] if root != REPO and (root / "skills").is_dir() else [])
    skills = [p.name for sd in skill_dirs for p in sd.iterdir() if p.is_dir() and not p.name.startswith("_")
              and (maintainer or not (p / "MAINTAINER_ONLY").exists())]
    missing = [str(d / s) for d in dests for s in skills if not (d / s / "SKILL.md").exists()]
    item("3 技能包", "skill 已裝進 AI（CloudSkills%s）" % ("＋%s" % root.name if root != REPO else ""),
         not missing and installed_ver.split("+")[0].split("-")[0] == head,
         "版本 %s" % installed_ver if not missing else "缺 %d 個" % len(missing), "install_skills")

    legacy = py_json("cleanup-legacy.py", "--check")
    item("3 技能包", "沒有舊版留下的東西", legacy.get("ok", True), "、".join(legacy.get("found", [])), "cleanup_legacy")

    # 4 GitHub
    origin = run(["git", "-C", str(root), "remote", "get-url", "origin"])[1] if is_git else ""
    # 有 repo.txt（發電腦時記的網址）就跟它比；沒有（例如維護者自己的開發用電腦）就看是不是 GitHub
    on_github = (origin == repo_line[1]) if len(repo_line) >= 2 else ("github.com" in origin)
    item("4 GitHub", "%s 接上 GitHub" % label, on_github, origin or "沒有", "connect_github")
    if on_github:
        rc, out = run(["git", "-C", str(root), "ls-remote", "origin", "HEAD"])
        item("4 GitHub", "%s 連得上 GitHub（每天更新要用）" % label, rc == 0, "" if rc == 0 else out[-120:],
             "ask_admin_keys" if "Permission denied" in out or "not found" in out.lower() else "check_network")

    # 5 AI 設定
    targets = detect_targets()
    if not targets:
        item("5 AI 設定", "找到 Claude Code 或 Codex", False, "先裝 AI 本體", None)
    ad = py_json("agent-defaults.py", "--check") if targets else {}
    for t in targets:
        r = ad.get(t, {})
        label = "Claude" if t == "claude" else "Codex"
        item("5 AI 設定", "%s：少問同意" % label, (r.get("permissions") or {}).get("done"), r.get("error", ""), "agent_defaults")
        item("5 AI 設定", "%s：Python 用 UTF-8（Windows 中文不出錯）" % label, (r.get("env") or {}).get("done"), "", "agent_defaults")
        item("5 AI 設定", "%s：講白話、說清楚檔案放哪" % label, (r.get("guide") or {}).get("done"), "", "agent_defaults")
        for name, m in (r.get("mcp") or {}).items():
            # 只看得到設定有沒有寫進去，看不到 AI 有沒有真的載入；真的能不能用以驗收「用 Chrome 打開 google.com」為準
            item("5 AI 設定", "%s：瀏覽器工具 %s 設定已寫入" % (label, name), m.get("done"), "", "agent_defaults")

    # 6 平台＋更新
    if (SECRETS / "PLATFORM_TOKEN.txt").exists() and (CS_HOME / "shared" / "mnt" / "mnt.py").exists():
        rc, out = run([sys.executable, str(CS_HOME / "shared" / "mnt" / "mnt.py"), "health"], timeout=30)
        try:
            h = json.loads(out.splitlines()[-1])
        except (ValueError, IndexError):
            h = {"ok": False, "error": out[-120:]}
        if h.get("ok"):
            item("6 平台＋更新", "連得上回報平台", True, "這台是 %s" % h.get("agent_id"))
        else:
            st = h.get("status")
            item("6 平台＋更新", "連得上回報平台", False, h.get("error", ""),
                 "ask_admin_token" if st in (401, 403) else "check_network")
    else:
        item("6 平台＋更新", "連得上回報平台", False, "還沒有金鑰或還沒裝 skill", None)
    bash = find_bash()
    if bash:
        rc, out = run([bash, str(HERE / "schedule-update.sh"), "status"])
        item("6 平台＋更新", "每天自動更新", out.startswith("已設定"), out[:80], "schedule")
    else:
        item("6 平台＋更新", "每天自動更新", False, "找不到 bash（要先裝 Git）", "install_tools")

    actions = [dict(id=a, **ACTIONS[a]) for a in ORDER if a in need]
    ok = all(i["ok"] for i in items)
    if as_json:
        print(json.dumps({"ok": ok, "items": items, "actions": actions}, ensure_ascii=False, indent=1))
    else:
        group = None
        for i in items:
            if i["group"] != group:
                group = i["group"]
                print("\n" + group)
            print("  %s %s%s" % ("✓" if i["ok"] else "✗", i["name"], "  " + i["detail"] if i["detail"] else ""))
        print()
        if ok:
            print("全部都好了。")
        else:
            print("要做的事（照順序）：")
            for n, a in enumerate(actions, 1):
                print("  %d. %s%s" % (n, a["title"], "　← 要使用者幫忙" if a.get("needs_user") else ""))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
