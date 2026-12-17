#!/usr/bin/env python3
"""檢查提醒技能這組檔案有沒有接好。維護者改完技能後跑一次。

檢查：
1. nudge、nudge-scan、nudge-send 的 SKILL.md frontmatter 有效，name 跟資料夾同名。
2. 文件裡用反引號提到的技能名稱（nudge*、mnt-*）都找得到資料夾。
3. 文件裡提到的 references/、scripts/ 檔案都存在。
4. 文件沒有用破折號和箭頭。

用法：python3 skills/nudge/scripts/check.py
全部通過以代碼 0 結束，否則 1。
"""
import os
import re
import sys

SKILLS_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REPO = os.path.dirname(SKILLS_DIR)
NAMES = ("nudge", "nudge-scan", "nudge-send")
errors = []


def read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def check_frontmatter(name):
    """SKILL.md 開頭要有 name 和單行的 description。"""
    path = os.path.join(SKILLS_DIR, name, "SKILL.md")
    if not os.path.exists(path):
        errors.append("%s：沒有 SKILL.md" % name)
        return
    match = re.match(r"---\n(.*?)\n---\n", read(path), re.S)
    if not match:
        errors.append("%s：frontmatter 沒有用 --- 包起來" % name)
        return
    fields = {}
    for line in match.group(1).split("\n"):
        key, sep, value = line.partition(":")
        if not sep or not re.fullmatch(r"[a-z_-]+", key):
            errors.append("%s：frontmatter 有看不懂的行：%s" % (name, line[:30]))
            continue
        fields[key] = value.strip()
    if fields.get("name") != name:
        errors.append("%s：name 是 %r，要跟資料夾同名" % (name, fields.get("name")))
    description = fields.get("description", "")
    if len(description) < 20:
        errors.append("%s：description 太短或沒有" % name)
    if len(description) > 1024:
        errors.append("%s：description 超過 1024 字" % name)


def skill_exists(name):
    """技能在 skills/ 或 cloudskills/skills/ 底下找得到。"""
    return any(os.path.exists(os.path.join(base, name, "SKILL.md"))
               for base in (SKILLS_DIR, os.path.join(REPO, "cloudskills", "skills")))


def check_document(path):
    """檢查一份文件裡提到的技能名稱、檔案路徑、禁用符號。"""
    text = read(path)
    label = os.path.relpath(path, SKILLS_DIR)
    owner = os.path.join(SKILLS_DIR, label.split(os.sep)[0])
    for name in sorted(set(re.findall(r"`((?:nudge(?:-[a-z]+)?|mnt-[a-z]+))`", text))):
        if not skill_exists(name):
            errors.append("%s：提到的技能 %s 不存在" % (label, name))
    # 帶技能名稱的路徑，例如 nudge-send/scripts/log.py
    for skill, rest in set(re.findall(r"(nudge(?:-[a-z]+)?)[/\\]((?:scripts|references)[/\\][\w.-]+\.\w+)", text)):
        if not os.path.exists(os.path.join(SKILLS_DIR, skill, rest.replace("\\", "/"))):
            errors.append("%s：提到的檔案 %s/%s 不存在" % (label, skill, rest))
    # 不帶技能名稱的路徑，當作在這份文件所屬的技能裡
    for rest in set(re.findall(r"`((?:scripts|references)/[\w.-]+\.\w+)", text)):
        if not os.path.exists(os.path.join(owner, rest)):
            errors.append("%s：提到的檔案 %s 不存在" % (label, rest))
    # 同資料夾的參考文件，例如 `probe.md`
    for rest in set(re.findall(r"`([\w-]+\.md)`", text)):
        if rest == "SKILL.md" or rest.startswith("nudge-"):
            continue
        if not any(os.path.exists(os.path.join(folder, rest))
                   for folder in (os.path.dirname(path), os.path.join(owner, "references"))):
            errors.append("%s：提到的文件 %s 不存在" % (label, rest))
    for symbol, word in (("——", "破折號"), ("→", "箭頭")):
        if symbol in text:
            errors.append("%s：用了%s" % (label, word))


def main():
    documents = 0
    for name in NAMES:
        check_frontmatter(name)
        for folder, _, files in os.walk(os.path.join(SKILLS_DIR, name)):
            for filename in files:
                if filename.endswith(".md"):
                    check_document(os.path.join(folder, filename))
                    documents += 1
    if errors:
        print("有 %d 個問題：" % len(errors))
        for error in errors:
            print("- " + error)
        sys.exit(1)
    print("通過：3 支技能的 frontmatter 有效，%d 份文件裡提到的技能和檔案都存在。" % documents)


if __name__ == "__main__":
    main()
