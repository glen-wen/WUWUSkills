#!/usr/bin/env python3
"""量網頁的內容量：正文字數、段落數、圖數、同一頁重複用的圖。web-critique 用。

用法：
    python3 measure.py site/index.html                 一頁
    python3 measure.py site/*.html                     多頁（每頁一行，最後一行合計）
    python3 measure.py site/index.html --json          給 AI 讀

    Windows：py -3 measure.py site\\index.html

字數只算畫面上讀得到的字：不算 <script>、<style>、<svg>、<noscript>、
導覽列 <nav>、頁尾 <footer>、按鈕文字，也不算 alt。
中文一個字算一個，英文和數字一個單字算一個。

只用標準函式庫，Python 3.8 以上。
"""
import json
import os
import re
import sys
from html.parser import HTMLParser

SKIP = {"script", "style", "svg", "noscript", "nav", "footer", "button", "template"}
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


class Page(HTMLParser):
    """收集正文文字、段落、標題、圖。"""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.text = []
        self.sections = 0
        self.headings = 0
        self.images = []

    def _skipping(self):
        return any(t in SKIP for t in self.stack)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "section":
            self.sections += 1
        if tag in ("h1", "h2", "h3"):
            self.headings += 1
        if tag == "img" and a.get("src"):
            self.images.append(a["src"].split("?")[0])
        if tag == "source" and a.get("srcset"):
            pass  # 同一張圖的不同尺寸，不另外算
        if tag not in VOID:
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        # 容錯：往回找到對應的開頭
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i] == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        if not self._skipping():
            self.text.append(data)


def count_words(text):
    """中文一字一個，英文和數字一個單字一個。"""
    cjk = len(re.findall(r"[㐀-鿿豈-﫿]", text))
    latin = len(re.findall(r"[A-Za-z0-9]+(?:[''.-][A-Za-z0-9]+)*", text))
    return cjk, latin


def measure(path):
    """量一個 HTML 檔。

    @param {str} path HTML 檔的路徑
    @returns {dict} 字數、段落、標題、圖數、重複的圖
    """
    with open(path, encoding="utf-8", errors="replace") as f:
        p = Page()
        p.feed(f.read())
    cjk, latin = count_words("".join(p.text))
    seen, dup = set(), []
    for src in p.images:
        if src in seen and src not in dup:
            dup.append(src)
        seen.add(src)
    return {
        "file": path,
        "words": cjk + latin,
        "cjk": cjk,
        "latin_words": latin,
        "sections": p.sections,
        "headings": p.headings,
        "images": len(p.images),
        "unique_images": len(seen),
        "repeated_images": dup,
    }


def main(argv):
    as_json = "--json" in argv
    files = [a for a in argv if a != "--json"]
    if not files:
        print(__doc__)
        return 2
    missing = [f for f in files if not os.path.isfile(f)]
    if missing:
        print("找不到：" + "、".join(missing))
        return 2
    rows = [measure(f) for f in files]
    if as_json:
        print(json.dumps({"pages": rows, "total_words": sum(r["words"] for r in rows)}, ensure_ascii=False, indent=2))
        return 0
    for r in rows:
        line = f"{r['file']}：正文 {r['words']} 字、段落 {r['sections']}、標題 {r['headings']}、圖 {r['images']} 張（不同的 {r['unique_images']} 張）"
        if r["repeated_images"]:
            line += "；同一頁重複用了：" + "、".join(r["repeated_images"])
        print(line)
    if len(rows) > 1:
        print(f"合計正文 {sum(r['words'] for r in rows)} 字")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
