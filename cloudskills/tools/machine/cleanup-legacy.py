#!/usr/bin/env python3
"""整理舊版留下的東西：2026-10-13 以前 CloudSkills 和公司 repo 分開裝（~/CloudSkills、~/.cloudskills/repos/）。
現在只裝一個公司 repo（裡面帶著 cloudskills/），舊的留著會跟新的搶著更新。

    python3 tools/machine/cleanup-legacy.py --check   # 只列出來（JSON），doctor 用
    python3 tools/machine/cleanup-legacy.py           # 改名備份，不刪

改名到哪：
  ~/CloudSkills                              → ~/CloudSkills-舊版備份-<時間>
  ~/.cloudskills/repos/、cloudskills_repo.txt、repos.txt → ~/.cloudskills/舊版備份-<時間>/
  ~/.cloudskills/secrets/GITHUB_DEPLOY_KEY_CloudSkills.txt → ~/.cloudskills/secrets/舊版備份-<時間>/（留在只有本人能讀的資料夾）
舊的每日更新排程不在這裡處理：doctor 會看到它指向別的資料夾，由 schedule-update.sh install 蓋掉。
只用標準函式庫，Windows 用原生 Python 跑。
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
HOME = Path.home()
CS_HOME = Path(os.environ.get("CLOUDSKILLS_HOME") or (HOME / ".cloudskills"))
SECRETS = CS_HOME / "secrets"


def git_root():
    try:
        r = subprocess.run(["git", "-C", str(REPO), "rev-parse", "--show-toplevel"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20)
        return Path(r.stdout.strip()).resolve() if r.returncode == 0 else REPO
    except (OSError, subprocess.SubprocessError):
        return REPO


def repo_name():
    """repo.txt 記的公司 repo 名稱；沒有就是空字串。"""
    try:
        for line in (CS_HOME / "repo.txt").read_text(encoding="utf-8").splitlines():
            if line.strip():
                return line.split()[0]
    except OSError:
        pass
    return ""


def found():
    """回傳 [(舊的路徑, 要搬到哪一類)]；類別：home、cs、secrets。"""
    out = []
    old = HOME / "CloudSkills"
    # 維護者自己的 CloudSkills 剛好放在 ~/CloudSkills 的話，那不是舊版
    if old.is_dir() and old.resolve() not in (REPO.resolve(), git_root()):
        out.append((old, "home"))
    for n in ("repos", "cloudskills_repo.txt", "repos.txt"):
        if (CS_HOME / n).exists():
            out.append((CS_HOME / n, "cs"))
    name = repo_name()
    if name and name != "CloudSkills":
        for n in ("GITHUB_DEPLOY_KEY_CloudSkills.txt", "GITHUB_DEPLOY_KEY_CloudSkills.txt.pub"):
            if (SECRETS / n).exists():
                out.append((SECRETS / n, "secrets"))
    return out


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    items = found()
    if "--check" in sys.argv:
        print(json.dumps({"ok": not items, "found": [str(p) for p, _ in items]}, ensure_ascii=False))
        return
    if not items:
        print("✓ 沒有舊版留下的東西")
        return
    ts = time.strftime("%Y%m%d%H%M%S")
    bad = 0
    for p, kind in items:
        if kind == "home":
            dest = p.with_name("%s-舊版備份-%s" % (p.name, ts))
        else:
            d = (CS_HOME if kind == "cs" else SECRETS) / ("舊版備份-%s" % ts)
            d.mkdir(parents=True, exist_ok=True)
            dest = d / p.name
        try:
            p.rename(dest)
            print("✓ %s → %s" % (p, dest))
        except OSError as e:
            # Windows 上檔案被開著（例如舊的排程正在跑）就搬不動
            print("✗ %s 搬不動（%s）。關掉用到它的程式後再跑一次" % (p, e))
            bad = 1
    print("舊的都改名留著，確認新版沒問題後可以自己刪。")
    sys.exit(bad)


if __name__ == "__main__":
    main()
