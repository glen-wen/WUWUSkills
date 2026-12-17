#!/usr/bin/env python3
"""檢查 skills/ 底下的技能有沒有寫對。加了或改了技能之後跑一次。

    python3 tools/check-skills.py

檢查：
  1. 每個技能資料夾有 SKILL.md，開頭有 name 和 description，name 跟資料夾同名、只有小寫英文、數字、連字號
  2. 資料夾和檔名都是英文
  3. 文件裡用反引號提到的技能名稱（web-xxx、cue-xxx、mnt-xxx…）真的存在
  4. 文件裡提到的 _shared/ 路徑、references/ 路徑真的存在
  5. web 總控的表裡列到的子技能，跟實際有的 web-* 資料夾一致
  6. 文件裡沒有破折號和箭頭

只用標準函式庫。
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"
CS_SKILLS = ROOT / "cloudskills" / "skills"
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,63}$")
PREFIXES = ("web", "cue", "mnt", "wuwu", "nudge")

errors = []


def err(where, msg):
    errors.append("%s：%s" % (where, msg))


def frontmatter(text):
    """回傳 SKILL.md 開頭 --- 之間的 key: value。"""
    if not text.startswith("---\n"):
        return {}
    end = text.find("\n---", 4)
    if end < 0:
        return {}
    out = {}
    for line in text[4:end].splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            out[k.strip()] = v.strip()
    return out


local = sorted(d.name for d in SKILLS.iterdir() if d.is_dir() and not d.name.startswith("_"))
shared = sorted(d.name for d in CS_SKILLS.iterdir() if d.is_dir() and not d.name.startswith("_")) if CS_SKILLS.is_dir() else []
known = set(local) | set(shared)

# 1. 每個技能的 SKILL.md
for name in local:
    f = SKILLS / name / "SKILL.md"
    if not f.is_file():
        err(name, "沒有 SKILL.md")
        continue
    fm = frontmatter(f.read_text(encoding="utf-8"))
    if fm.get("name") != name:
        err(name, "name 是 %r，要跟資料夾同名" % fm.get("name"))
    if not NAME_RE.match(name):
        err(name, "名稱只能用小寫英文、數字、連字號")
    if len(fm.get("description", "")) < 20:
        err(name, "description 沒寫或太短")
    if name in shared:
        err(name, "跟 CloudSkills 的技能同名，安裝時不會裝")

# 2. 資料夾和檔名都是英文
for p in SKILLS.rglob("*"):
    if "__pycache__" in p.parts:
        continue
    if not all(ord(c) < 128 for c in p.name):
        err(str(p.relative_to(ROOT)), "檔名或資料夾名稱有非英文字")

# 3、4、6. 逐檔看引用
skill_ref = re.compile(r"`((?:%s)(?:-[a-z0-9]+)+)`" % "|".join(PREFIXES))
shared_ref = re.compile(r"_shared/([A-Za-z0-9_./-]+)")
local_ref = re.compile(r"`(references/[A-Za-z0-9_./-]+)`")
for f in sorted(SKILLS.rglob("*.md")):
    rel = str(f.relative_to(ROOT))
    text = f.read_text(encoding="utf-8")
    for m in skill_ref.finditer(text):
        if m.group(1) not in known:
            err(rel, "提到不存在的技能 %s" % m.group(1))
    for m in shared_ref.finditer(text):
        target = m.group(1).rstrip("./")
        if target.startswith("mnt"):          # CloudSkills 的 _shared/mnt，不在這個資料夾
            continue
        if not (SKILLS / "_shared" / target).exists():
            err(rel, "提到不存在的路徑 _shared/%s" % target)
    if f.name == "SKILL.md":
        for m in local_ref.finditer(text):
            if not (f.parent / m.group(1).rstrip("/")).exists():
                err(rel, "提到不存在的路徑 %s" % m.group(1))
    for bad in ("——", "→"):
        if bad in text:
            err(rel, "有 %s（%d 處）" % (bad, text.count(bad)))

# 5. web 總控的表
web = SKILLS / "web" / "SKILL.md"
if web.is_file():
    listed = set(re.findall(r"`(web-[a-z]+)`", web.read_text(encoding="utf-8")))
    actual = {n for n in local if n.startswith("web-")}
    for n in sorted(actual - listed):
        err("web/SKILL.md", "有 %s 這支子技能，但總控沒有提到" % n)

print("公司技能 %d 支：%s" % (len(local), "、".join(local)))
if errors:
    print("\n有 %d 個問題：" % len(errors))
    for e in errors:
        print("  ✗ " + e)
    sys.exit(1)
print("✓ 名稱、說明、互相引用、_shared 路徑都對得上")
