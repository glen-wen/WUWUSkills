#!/usr/bin/env python3
"""網頁截圖：桌機和手機各截整頁和第一屏，共四張。web-critique 用。

用法：
    python3 shot.py <網址或 HTML 檔> <輸出資料夾> [--round 2] [--name 前綴] [--wait 1500]
    python3 shot.py "site/index.html?static" _web/shots     檔案後面可以帶參數
    python3 shot.py _web/style-options/a.html _web/shots --name style-a
                                                            檔名前面改用 style-a-，不用 r1-

    Windows：py -3 shot.py <網址或 HTML 檔> <輸出資料夾>

輸出（--round 2 的話檔名前面是 r2-，不給就是 r1-）：
    r1-desktop.png        桌機整頁（寬 1440）
    r1-desktop-fold.png   桌機第一屏（1440 x 900）
    r1-mobile.png         手機整頁（Pixel 7，寬 412）
    r1-mobile-fold.png    手機第一屏

做法：呼叫 Playwright 的命令列（npx -y playwright screenshot），不用另外安裝套件。
優先用這台電腦的 Chrome；沒有 Chrome 就用 Playwright 自己的瀏覽器，
那個還沒下載的話會失敗，照錯誤訊息跑一次 `npx -y playwright install chromium`。

整頁截圖不會真的捲動，所以「捲到才出現」的內容要在不捲動時也看得到，
web-build 有這條規定。

只用標準函式庫，Python 3.8 以上。需要 Node（npx）。
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

DESKTOP = "1440,900"
# 手機用 Android 的機型：iPhone 的機型設定會強制改用 WebKit，那個瀏覽器這台電腦不一定有
PHONE = "Pixel 7"


def has_chrome():
    """這台電腦有沒有裝 Chrome。"""
    candidates = [
        "/Applications/Google Chrome.app",
        os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
        os.path.expandvars(r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"),
        os.path.expandvars(r"%LocalAppData%\Google\Chrome\Application\chrome.exe"),
        "/usr/bin/google-chrome",
    ]
    return any(os.path.exists(c) for c in candidates)


def to_url(target):
    """網址原樣回傳；檔案路徑轉成 file:// 網址。"""
    if target.startswith(("http://", "https://", "file://")):
        return target
    # 檔案路徑後面可以帶 ?static 這類參數
    target, mark, query = target.partition("?")
    path = Path(target).expanduser().resolve()
    if path.is_dir():
        path = path / "index.html"
    if not path.is_file():
        fail("找不到這個檔案：%s" % path)
    return path.as_uri() + mark + query


def shoot(npx, url, out, extra, wait, channel):
    """截一張。回傳 (成功與否, 錯誤訊息)。"""
    cmd = [npx, "-y", "playwright", "screenshot", "-b", "chromium",
           "--wait-for-timeout", str(wait)]
    if channel:
        cmd += ["--channel", "chrome"]
    cmd += extra + [url, str(out)]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=180,
                             encoding="utf-8", errors="replace")
    except subprocess.TimeoutExpired:
        return False, "超過 180 秒沒有回應"
    if res.returncode != 0 or not out.is_file():
        return False, (res.stderr or res.stdout or "").strip()[-600:]
    return True, ""


def fail(msg):
    print(json.dumps({"ok": False, "error": msg}, ensure_ascii=False))
    sys.exit(2)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = [a for a in sys.argv[1:]]
    rnd, wait, name = "1", "1500", ""
    for flag in ("--round", "--wait", "--name"):
        if flag in args:
            i = args.index(flag)
            try:
                value = args[i + 1]
            except IndexError:
                fail("%s 後面要接數字" % flag)
            if flag == "--round":
                rnd = value
            elif flag == "--name":
                name = value
            else:
                wait = value
            del args[i:i + 2]
    if len(args) != 2:
        sys.stderr.write(__doc__)
        sys.exit(2)

    npx = shutil.which("npx")
    if not npx:
        fail("找不到 npx：這台電腦沒有 Node，用 mnt-setup 檢查一下；或改用 Playwright 瀏覽器工具截圖")
    url = to_url(args[0])
    outdir = Path(args[1]).expanduser().resolve()
    outdir.mkdir(parents=True, exist_ok=True)

    shots = [
        ("desktop", ["--viewport-size", DESKTOP, "--full-page"]),
        ("desktop-fold", ["--viewport-size", DESKTOP]),
        ("mobile", ["--device", PHONE, "--full-page"]),
        ("mobile-fold", ["--device", PHONE]),
    ]
    channel = has_chrome()
    done, errors = [], []
    prefix = name or ("r%s" % rnd)
    for shot, extra in shots:
        out = outdir / ("%s-%s.png" % (prefix, shot))
        ok, err = shoot(npx, url, out, extra, wait, channel)
        if not ok and channel:
            # Chrome 開不起來就改用 Playwright 自己的瀏覽器再試一次
            channel = False
            ok, err = shoot(npx, url, out, extra, wait, channel)
        if ok:
            done.append(str(out))
        else:
            errors.append({"shot": shot, "error": err})

    result = {"ok": not errors, "url": url, "files": done}
    if errors:
        result["errors"] = errors
        result["hint"] = ("如果錯誤提到 Executable doesn't exist，先跑一次："
                          "npx -y playwright install chromium；還是不行就改用 Playwright 瀏覽器工具截圖")
    print(json.dumps(result, ensure_ascii=False, indent=1))
    sys.exit(0 if not errors else 1)


if __name__ == "__main__":
    main()
