# -*- coding: utf-8 -*-
"""個資紅線的強制點。規則本體見同層 REDLINES.md，測試見 tests/test_redlines.py，三份是一組。

處理個資的腳本一律用這裡的函式輸出，不要自己 print()：

    from redline import safe_summary, safe_error, assert_no_values

    print(safe_summary({"處理": 100, "待確認": 8}, output=out_path))

遮罩規則不在這裡重寫，一律轉呼叫 mnt.py 的 mask()，保持單一來源。
"""
import datetime
import importlib.util
import json
import re
from pathlib import Path

__all__ = [
    "RedlineViolation", "mask", "mask_strict", "assert_no_pii", "assert_no_values",
    "safe_summary", "safe_error", "safe_output_name", "assert_safe_output_path",
    "is_sync_folder", "assert_safe_storage",
]


class RedlineViolation(Exception):
    """違反個資紅線。訊息本身一律不含原文。"""


# ---------- 遮罩：轉呼叫 mnt.py，不另外維護一份規則 ----------
# repo 裡是 skills/_shared/pii/，裝到機器上是 ~/.cloudskills/shared/pii/，
# 兩種版面下 mnt.py 都在 ../mnt/mnt.py，所以用相對路徑找就好。
# 用 spec_from_file_location 而不是改 sys.path：避免同名模組互相蓋掉。
_MNT_PATH = Path(__file__).resolve().parent.parent / "mnt" / "mnt.py"
_spec = importlib.util.spec_from_file_location("_redline_mnt", _MNT_PATH)
if _spec is None or _spec.loader is None:  # pragma: no cover
    raise ImportError("找不到 mnt.py：%s" % _MNT_PATH)
_mnt = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mnt)
mask = _mnt.mask


# ---------- 遮罩 ----------
# MRZ 和交錯格式證號的規則已經補進 mnt.py（2026-10-25），所以這裡不再自己留一份。
# mask_strict 保留這個名字是因為腳本都呼叫它：萬一將來又發現 mnt.py 補不了的缺口
# （例如只在這個工具會遇到的格式），補在這裡就好，呼叫端不用改。
mask_strict = mask


# ---------- 紅線 1、3：甲類（遮得掉的）不得原樣輸出 ----------
def assert_no_pii(text, where=""):
    """文字裡有遮罩規則命中的個資就拋錯。錯誤訊息只放遮罩後的版本。"""
    s = text if isinstance(text, str) else str(text)
    masked = mask_strict(s)
    if masked != s:
        raise RedlineViolation(
            "紅線 1/3：%s 含有可辨識的個資（遮罩後：%s）" % (where or "輸出", masked[:120])
        )
    return s


# ---------- 紅線 2：乙類（遮不掉的）不得離開本機檔案 ----------
_PURE_DIGITS = re.compile(r"^\d+$")


def assert_no_values(text, values, where=""):
    """已知的欄位值出現在輸出裡就拋錯。

    限制（刻意的，見 REDLINES.md 第 5 節）：太短或純數字的值查不了。
    血糖 96 和「處理 96 份」分不出來，誤判比漏判更糟，所以跳過；
    純數字靠 safe_summary() 只收整數來結構性擋住。
    """
    s = text if isinstance(text, str) else str(text)
    for v in values:
        if v is None:
            continue
        one = str(v).strip()
        if len(one) < 2 or _PURE_DIGITS.match(one):
            continue
        if one in s:
            raise RedlineViolation(
                "紅線 2：%s 含有欄位值（%d 字，內容已隱去）" % (where or "輸出", len(one))
            )
    return s


# ---------- 紅線 5：輸出檔名不得含個資 ----------
_SAFE_NAME = re.compile(r"^\d{8}-[a-z0-9]{1,16}\.[a-z0-9]{1,8}$")


def safe_output_name(batch, ext="xlsx", today=None):
    """產生 20261025-batch01.xlsx 這種檔名。非英數一律去掉，不會夾帶人名。"""
    day = (today or datetime.date.today()).strftime("%Y%m%d")
    tag = re.sub(r"[^a-z0-9]", "", str(batch).lower())[:16] or "batch"
    suf = re.sub(r"[^a-z0-9]", "", str(ext).lower())[:8] or "bin"
    return "%s-%s.%s" % (day, tag, suf)


def assert_safe_output_path(path):
    name = str(path).replace("\\", "/").rsplit("/", 1)[-1]
    if not _SAFE_NAME.match(name):
        raise RedlineViolation(
            "紅線 5：輸出檔名必須是「日期-批次.副檔名」，請用 safe_output_name() 產生"
        )
    return path


# ---------- 紅線 7：不得放進雲端同步或版控目錄 ----------
_SYNC_MARKERS = (
    "onedrive", "icloud drive", "com~apple~clouddocs", "dropbox",
    "google drive", "googledrive", "creative cloud files", "坚果云", "堅果雲",
)


def is_sync_folder(path):
    low = str(path).replace("\\", "/").lower()
    return any(m in low for m in _SYNC_MARKERS)


_WIN_DRIVE = re.compile(r"^[A-Za-z]:/")


def assert_safe_storage(path):
    """原始掃描檔、結果檔、對照表只能放在不會自動上傳、也沒有版控的地方。"""
    text = str(path).replace("\\", "/")
    p = Path(text)
    # D:/... 在 Mac 上會被當成相對路徑，往上找就找到跑測試那台的 repo。
    # 磁碟機代號開頭一律視為絕對路徑；真正的相對路徑才用 cwd 展開。
    if not _WIN_DRIVE.match(text) and not p.is_absolute():
        p = (Path.cwd() / p).resolve()
    if is_sync_folder(p):
        raise RedlineViolation("紅線 7：這個位置會自動同步到雲端，不能放個資檔案")
    # Path(".") 要排掉：在 POSIX 上 Path("D:/x") 是相對路徑，它的最後一個 parent
    # 就是 cwd，會誤判成「在 git 目錄下」。真正的相對路徑上面已經展開成絕對路徑了。
    dot = Path(".")
    for parent in [p] + [x for x in p.parents if x != dot]:
        try:
            if (parent / ".git").exists():
                raise RedlineViolation("紅線 7：這個位置在 git 版控目錄下，不能放個資檔案")
        except OSError:
            break
    return path


# ---------- 紅線 1：stdout 只能有統計與路徑 ----------
_COUNT_KEY = re.compile(r"^[一-鿿A-Za-z0-9_ ]{1,20}$")


def safe_summary(counts, output=None, where="stdout"):
    """產出給 stdout 的 JSON。值只收整數——這是乙類個資進不來的結構性保證。

    要帶輸出路徑就用 output=，檔名會被驗過（紅線 5）。
    """
    if not isinstance(counts, dict):
        raise RedlineViolation("紅線 1：統計必須是 dict")
    out = {}
    for key, val in counts.items():
        if not isinstance(key, str) or not _COUNT_KEY.match(key):
            raise RedlineViolation("紅線 1：統計的鍵只能是短的中英數名稱")
        if isinstance(val, bool) or not isinstance(val, int):
            raise RedlineViolation(
                "紅線 1：統計「%s」的值必須是整數，收到 %s。"
                "欄位內容只能寫進本機檔案，不能進 stdout" % (key, type(val).__name__)
            )
        out[key] = val
    if output is not None:
        path = str(output).replace("\\", "/")
        assert_safe_output_path(path)
        assert_no_pii(path, "輸出路徑")
        out["輸出"] = path
    return json.dumps(out, ensure_ascii=False)


# ---------- 紅線 4：例外訊息不得原樣回報 ----------
# 連續 2 個以上的中日韓字一律換成「…」：中文姓名是 2–4 字，這樣擋得到；
# 函式庫的錯誤訊息幾乎都是英文，技術資訊不會被吃掉。
_CJK_RUN = re.compile(r"[㐀-鿿豈-﫿]{2,}")


def safe_error(exc, where=""):
    """例外 → 可以安全回報的摘要。只留型別、位置，訊息過遮罩並去掉中文片段。"""
    raw = str(exc)
    msg = _CJK_RUN.sub("…", mask_strict(raw))
    return {
        "型別": type(exc).__name__,
        "位置": where or "?",
        "訊息": msg[:120],
    }
