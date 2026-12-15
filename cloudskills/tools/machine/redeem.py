#!/usr/bin/env python3
"""安裝碼：沒有隨身碟時，用一組一次性的安裝碼從平台換到這台電腦的金鑰。

員工電腦（還沒有 CloudSkills 時，從平台下載這支來跑）：
    python3 redeem.py <安裝碼>                    # 換到金鑰，存到 ~/.cloudskills/incoming/<電腦代號>/
    python3 redeem.py <安裝碼> --platform <網址>  # 平台網址（預設用下面的 DEFAULT_PLATFORM）

維護者（issue-machine.sh 自動呼叫，不用手動跑）：
    python3 redeem.py --encrypt <資料夾> <安裝碼>  # 把資料夾裡的金鑰檔加密，印出要存到平台的密文

怎麼保護：
- 金鑰在維護者電腦上就用安裝碼加密，平台只存密文；沒有安裝碼，連平台本身也解不開。
- 安裝碼只能換一次，24 小時沒用就失效；平台會擋同一個 IP 一直猜。
- 加密：PBKDF2-HMAC-SHA256（20 萬次）推出金鑰，SHA-256 計數器模式產生密鑰流，HMAC-SHA256 驗證。
  全部是 Python 內建的 hashlib／hmac，Windows 上不用另外裝東西。
只用標準函式庫，Python 3.8 以上。
"""
import base64
import hashlib
import hmac
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

DEFAULT_PLATFORM = "https://cloudskills-platform.glenwen.workers.dev"
ITER = 200_000
ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"  # 去掉容易念錯、看錯的 0 O 1 I


def normalize(code):
    """使用者輸入的安裝碼：去掉空白和連字號、轉大寫。"""
    return "".join(ch for ch in code.upper() if ch in ALPHABET)


def new_code(n=10):
    import secrets
    raw = "".join(secrets.choice(ALPHABET) for _ in range(n))
    return "%s-%s-%s" % (raw[:4], raw[4:8], raw[8:])


def code_hash(code):
    """平台用來找這筆的雜湊（跟加密用的金鑰不同）。用 PBKDF2 算，拿到資料庫也沒辦法快速猜安裝碼。"""
    return hashlib.pbkdf2_hmac("sha256", normalize(code).encode(), b"cloudskills-install-lookup", ITER).hex()


def _keys(code, salt):
    k = hashlib.pbkdf2_hmac("sha256", normalize(code).encode(), salt, ITER, dklen=64)
    return k[:32], k[32:]


def _stream(key, nonce, n):
    out, i = bytearray(), 0
    while len(out) < n:
        out += hashlib.sha256(key + nonce + i.to_bytes(8, "big")).digest()
        i += 1
    return bytes(out[:n])


def encrypt(data, code):
    salt, nonce = os.urandom(16), os.urandom(16)
    ek, mk = _keys(code, salt)
    ct = bytes(a ^ b for a, b in zip(data, _stream(ek, nonce, len(data))))
    tag = hmac.new(mk, salt + nonce + ct, hashlib.sha256).digest()
    return base64.b64encode(b"CS1" + salt + nonce + tag + ct).decode()


def decrypt(blob, code):
    raw = base64.b64decode(blob)
    if raw[:3] != b"CS1":
        raise ValueError("格式不對")
    salt, nonce, tag, ct = raw[3:19], raw[19:35], raw[35:67], raw[67:]
    ek, mk = _keys(code, salt)
    if not hmac.compare_digest(tag, hmac.new(mk, salt + nonce + ct, hashlib.sha256).digest()):
        raise ValueError("安裝碼不對，解不開")
    return bytes(a ^ b for a, b in zip(ct, _stream(ek, nonce, len(ct))))


FILES = ("PLATFORM_TOKEN.txt", "repo.txt")


def pack(folder):
    """把資料夾裡要帶到那台電腦的檔案包成 JSON（鎖頭 .pub 不帶）。"""
    folder = Path(folder)
    files = {}
    for p in sorted(folder.iterdir()):
        if p.name in FILES or (p.name.startswith("GITHUB_DEPLOY_KEY") and p.suffix == ".txt"):
            files[p.name] = p.read_text(encoding="utf-8")
    return json.dumps({"agent_id": folder.name, "files": files}, ensure_ascii=False).encode()


def out(obj, code=0):
    print(json.dumps(obj, ensure_ascii=False))
    sys.exit(code)


def redeem(code, platform):
    req = urllib.request.Request(platform.rstrip("/") + "/redeem", method="POST",
                                 data=json.dumps({"code_hash": code_hash(code)}).encode(),
                                 headers={"Content-Type": "application/json", "User-Agent": "cloudskills-redeem/1"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            body = json.loads(r.read())
    except urllib.error.HTTPError as e:
        try:
            body = json.loads(e.read())
        except ValueError:
            body = {}
        msg = {404: "安裝碼不對、已經用過、或超過 24 小時，請維護者重發一組",
               429: "猜錯太多次，等一小時再試，或請維護者確認安裝碼"}.get(e.code, body.get("error", "平台回 %s" % e.code))
        out({"ok": False, "status": e.code, "error": msg}, 1)
    except (urllib.error.URLError, OSError) as e:
        out({"ok": False, "error": "連不上平台：%s（這台電腦能上網嗎？）" % getattr(e, "reason", e)}, 1)

    try:
        data = json.loads(decrypt(body["blob"], code))
    except (KeyError, ValueError) as e:
        out({"ok": False, "error": str(e)}, 1)

    home = Path(os.environ.get("CLOUDSKILLS_HOME") or (Path.home() / ".cloudskills"))
    dest = home / "incoming" / data["agent_id"]
    dest.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(dest, 0o700)
    except OSError:
        pass
    for name, content in data["files"].items():
        p = dest / Path(name).name
        p.write_text(content, encoding="utf-8", newline="\n")
        try:
            os.chmod(p, 0o600)
        except OSError:
            pass
    out({"ok": True, "agent_id": data["agent_id"], "folder": str(dest), "files": sorted(data["files"]),
         "next": "把這個資料夾當成「隨身碟上這台的資料夾」繼續安裝"})


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    a = sys.argv[1:]
    if len(a) == 3 and a[0] == "--encrypt":
        print(json.dumps({"code_hash": code_hash(a[2]), "blob": encrypt(pack(a[1]), a[2])}))
        return
    if a and a[0] == "--new-code":
        print(new_code())
        return
    if not a or a[0].startswith("--"):
        sys.stderr.write(__doc__)
        sys.exit(2)
    platform = a[a.index("--platform") + 1] if "--platform" in a else os.environ.get("CLOUDSKILLS_URL", DEFAULT_PLATFORM)
    if len(normalize(a[0])) != 10:
        out({"ok": False, "error": "安裝碼是 10 碼（例：K7QF-3MXA-PV），請再確認一次"}, 2)
    redeem(a[0], platform)


if __name__ == "__main__":
    main()
