# -*- coding: utf-8 -*-
"""马原题库解析：把 src_text/*.txt 解析成结构化题目。

两种来源格式：
  1) 学习通「作业详情」导出（含 `我的答案:X 正确答案:Y`）—— 有答案
  2) 纯题目页面（无任何答案标注）—— 答案需人工/AI 补
"""
from __future__ import annotations

import html
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "build" / "src_text"
OUT = ROOT / "build"

# CJK 部首补充区里 NFKC 不处理的几个字
RADICAL_FIX = {
    "\u2EE2": "马", "\u2EC4": "西", "\u2EDA": "页", "\u2EA0": "民", "\u2ED4": "门",
}

# ---------------------------------------------------------------- 元数据
# (文件名主干, 章 id, 题组名, 是否有答案, 默认题型)
FILES = [
    ("导论选择题",           "0", "导论·选择题",      False, "single"),
    ("第一章选择题-网页版",     "1", "第一章·选择题",     False, "single"),
    ("1-唯物论",             "1", "唯物论·作业",       True,  "single"),
    ("唯物论加强",            "1", "唯物论·加强",       True,  "single"),
    ("辩证法",               "1", "辩证法·作业",       True,  "single"),
    ("辩证法加强",            "1", "辩证法·加强",       True,  "single"),
    ("认识论选择题",          "2", "认识论·选择题",     False, "single"),
    ("唯物史观选择题23下-无答案", "3", "唯物史观·选择题",   False, "single"),
    ("第四章单选题-网页版",     "4", "第四章·单选题",     False, "single"),
    ("第四章多选题（24）-无答案", "4", "第四章·多选题",    False, "multi"),
]

CHAPTERS = {
    "0": "导论 马克思主义是关于无产阶级和人类解放的科学",
    "1": "第一章 世界的物质性及发展规律",
    "2": "第二章 实践与认识及其发展规律",
    "3": "第三章 人类社会及其发展规律",
    "4": "第四章 资本主义的本质及规律",
}

# ---------------------------------------------------------------- 清洗规则
NOISE_RE = [
    re.compile(r"^=====\s*PAGE\s*\d+\s*=====$"),
    re.compile(r"^https?://sharewh1\.xuexi365\.com.*$"),
    re.compile(r"^页码/gid\d+/\d+$"),
    re.compile(r"^⻚码/gid\d+/\d+$"),
    re.compile(r"^\d{4}/\d{1,2}/\d{1,2}\s+\d{1,2}:\d{2}$"),
    re.compile(r"^一\.\s*(单选题|多选题|判断题)（共\d+题.*$"),
    re.compile(r"^题量:\s*\d+\s*满分:\s*\d+$"),
    re.compile(r"^作答时间:.*$"),
    re.compile(r"^智能分析$"),
    re.compile(r"^作业\d*\s*\S*$"),
    re.compile(r"^[\d.]+分$"),
    re.compile(r"^AI讲解$"),
    re.compile(r"^答案解析：?$"),
    re.compile(r"^作业详情$"),
    re.compile(r"^\d+(\s+\d+)*$"),          # 页码导航 "1 2 3" / "6 7"
    re.compile(r"^[\d.]+分\s*$"),
]
# 文本里混入的水印 / 干扰词
JUNK_WORDS = ["自考汉语言"]

RE_SECTION = re.compile(r"^(?:[一二三四五六七八九十]+\s*[、.．]?\s*)?(单项选择|多项选择|单项选择题|多项选择题|单选题|多选题|判断题|选择题)\s*题?\s*[:：]?$")
RE_Q_WORK = re.compile(r"^(\d{1,3})\s*[.、．]\s*[（(]\s*(单选题|多选题|判断题|填空题)\s*[)）]\s*(.*)$")
RE_Q_PLAIN = re.compile(r"^(\d{1,3})\s*[、.．,，]\s*(.*)$")
RE_OPT = re.compile(r"^([A-E])\s*[、.．]\s*(.*)$")
RE_ANS = re.compile(r"我的答案\s*[:：]\s*([A-E]*)\s*正确答案\s*[:：]\s*([A-E]+)")
RE_ANS2 = re.compile(r"正确答案\s*[:：]\s*([A-E]+)")

# 个别题目格式与四选一不符（如 A–L 分类题），直接剔除
EXCLUDE = {("认识论·选择题", 13), ("第四章·单选题", 32)}

# 源文件个别题目排版错乱，按 (题组, 原题号) 直接改正
PATCHES = {
    ("第四章·多选题", 9): {
        "stem": "具体劳动和抽象劳动的区别是（ ）",
        "opts": {
            "A": "具体劳动是劳动的具体形式，抽象劳动是一般人类劳动",
            "B": "具体劳动是体力劳动，抽象劳动是脑力劳动",
            "C": "具体劳动反映人与自然的关系，抽象劳动反映社会生产关系",
            "D": "具体劳动不是使用价值的唯一源泉，抽象劳动是价值的唯一源泉",
        },
    },
}

# 一行里可能同时挤着：题干结尾、选项、下一题题号 —— 在这些边界处切分
SPLIT_RE = re.compile(r"(?<=[\s）)。，、；：])(?=(?:[A-E]|\d{1,3})\s*[、.．])")

# 学习通作业页的噪声标记，可能黏在正文中间，先按它切开再丢弃
SPLIT_NOISE_RE = re.compile(
    r"答案解析\s*[:：]?|AI讲解|作业详情"
    r"|[一二三四五]\s*[\.．]\s*(?:单选题|多选题|判断题|填空题)\s*[（(][^）)]*[）)]"
)


def norm_char(t: str) -> str:
    t = html.unescape(t)
    t = unicodedata.normalize("NFKC", t)
    for a, b in RADICAL_FIX.items():
        t = t.replace(a, b)
    for w in JUNK_WORDS:
        t = t.replace(w, "")
    t = t.replace("•", "·")
    return t


def is_noise(s: str) -> bool:
    return any(r.match(s) for r in NOISE_RE)


def split_inline_options(line: str):
    """把 'B、xxxC、yyy' 这种粘在一起的选项拆开。"""
    marks = list(re.finditer(r"[A-E]\s*[、.．]", line))
    if len(marks) < 2:
        return [line]
    parts, start = [], 0
    for m in marks[1:]:
        parts.append(line[start:m.start()].strip())
        start = m.start()
    parts.append(line[start:].strip())
    return [p for p in parts if p]


def next_opt(cur):
    """当前题目下一个应出现的选项字母（用于容错缺标点的选项行）。"""
    if not cur or not cur["opts"]:
        return "A"
    last = max(cur["opts"].keys())
    return chr(ord(last) + 1) if last < "E" else None


def parse_txt(text: str, default_sec: str = "single"):
    """返回 [{'no','sec','stem','opts','ans','my'}...]"""
    lines = [norm_char(x).strip() for x in text.splitlines()]
    qs = []
    cur = None
    sec = default_sec
    phase = "stem"      # stem | opts
    expected = 1        # 下一题应出现的题号

    def push():
        nonlocal cur
        if cur and cur["stem"]:
            qs.append(cur)
        cur = None

    def handle(chunk: str):
        """处理一个被切分出来的片段。"""
        nonlocal cur, sec, phase, expected

        s = chunk.strip()
        if not s or is_noise(s):
            return

        # ---- 先识别结构性标记（它们会重置「跳过解析区」状态）----
        ms = RE_SECTION.match(s)
        if ms:
            word = ms.group(1)
            if word == "选择题":
                return
            push()
            sec = "multi" if "多" in word else "single"
            expected = 1
            phase = "stem"
            return

        m = RE_Q_WORK.match(s)
        if m:
            push()
            cur = {"no": int(m.group(1)), "sec": m.group(2), "stem": m.group(3).strip(),
                   "opts": {}, "ans": None, "my": ""}
            expected = cur["no"] + 1
            phase = "stem"
            return

        m = RE_Q_PLAIN.match(s)
        if m and not RE_OPT.match(s):
            no = int(m.group(1))
            if no == expected or (cur is None and no == 1):
                push()
                cur = {"no": no, "sec": sec, "stem": m.group(2).strip(),
                       "opts": {}, "ans": None, "my": ""}
                expected = no + 1
                phase = "stem"
                return

        # ---- 已经读到答案：后面的「简析/点拨」段落整体丢弃，避免污染选项 ----
        m = RE_ANS.search(s)
        if m and cur is not None:
            cur["my"] = m.group(1)
            cur["ans"] = m.group(2)
            return
        m = RE_ANS2.search(s)
        if m and cur is not None and not cur.get("ans"):
            cur["ans"] = m.group(1)
            return
        if cur is not None and cur.get("ans"):
            return

        if cur is None:
            return

        # 选项
        m = RE_OPT.match(s)
        fallback = False
        if not m and cur is not None and s:
            # 少数选项丢了标点（如 "C 交换价值的基础" / "D有使用价值…"）
            nxt = next_opt(cur)
            m2 = re.match(r"^([A-E])\s*(.*)$", s)
            if nxt and m2 and m2.group(1) == nxt and m2.group(2) and not m2.group(2)[0].isascii():
                m, fallback = m2, True
        if m:
            if fallback:
                cur["opts"][m.group(1)] = m.group(2).strip()
            else:
                for part in split_inline_options(s):
                    mo = RE_OPT.match(part)
                    if mo:
                        cur["opts"][mo.group(1)] = mo.group(2).strip()
            phase = "opts"
            return

        # 续行
        if phase == "opts" and cur["opts"]:
            last = max(cur["opts"].keys())
            cur["opts"][last] = cur["opts"][last] + s
        else:
            cur["stem"] = cur["stem"] + s

    for line in lines:
        for piece in SPLIT_NOISE_RE.split(line):
            for chunk in SPLIT_RE.split(piece):
                handle(chunk)

    push()
    return qs


def clean_qs(qs):
    """收尾清理：选项按 ABCD 排序、去掉题干里重复的作答字母。"""
    out = []
    for q in qs:
        q["opts"] = dict(sorted(q["opts"].items()))
        # 题干里 (B) 这种内联作答痕迹 -> （ ）
        my = q.get("my") or ""
        if my and len(my) == 1:
            q["stem"] = re.sub(r"[（(]\s*" + my + r"\s*[)）]", "（ ）", q["stem"])
        # 去掉题干开头的 [单选题] / [多选题] 标记
        q["stem"] = re.sub(r"^\[(单选题|多选题)\]\s*", "", q["stem"]).strip()
        for k in list(q["opts"]):
            q["opts"][k] = q["opts"][k].strip()
        out.append(q)
    return out


def main():
    payload = []
    report = []
    for stem_name, ch, set_name, has_ans, default_sec in FILES:
        f = SRC / (stem_name + ".txt")
        if not f.exists():
            report.append(f"  !! 缺文件 {f.name}")
            continue
        qs = clean_qs(parse_txt(f.read_text(encoding="utf-8"), default_sec))
        dropped = [q for q in qs if len(q["opts"]) < 2 or len(q["stem"]) < 3]
        qs = [q for q in qs if not (len(q["opts"]) < 2 or len(q["stem"]) < 3)]
        for q in qs:
            patch = PATCHES.get((set_name, q["no"]))
            if patch:
                if "stem" in patch:
                    q["stem"] = patch["stem"]
                if "opts" in patch:
                    q["opts"] = dict(patch["opts"])
        excluded = [q for q in qs if (set_name, q["no"]) in EXCLUDE]
        qs = [q for q in qs if (set_name, q["no"]) not in EXCLUDE]
        with_ans = sum(1 for q in qs if q.get("ans"))
        for q in qs:
            q["ch"] = ch
            q["set"] = set_name
            q["srcHasAns"] = bool(has_ans)
        payload.append({"file": stem_name, "ch": ch, "set": set_name, "questions": qs})
        nums = [q["no"] for q in qs]
        gap = [n for i, n in enumerate(nums) if i and n != nums[i - 1] + 1]
        report.append(f"  {stem_name:26s} ch{ch}  {len(qs):3d} 题  带答案={with_ans:3d}  "
                      f"{'✓' if has_ans else '✗ 需补答案'}"
                      f"{'  断号@' + str(gap) if gap else ''}"
                      f"{'  丢弃' + str([d['stem'][:12] for d in dropped]) if dropped else ''}")

    total = sum(len(p["questions"]) for p in payload)
    need = sum(1 for p in payload for q in p["questions"] if not q.get("ans"))
    print("解析结果")
    print("\n".join(report))
    print(f"  合计 {total} 题，其中 {need} 题缺答案")

    (OUT / "parsed.json").write_text(
        json.dumps({"chapters": CHAPTERS, "files": payload}, ensure_ascii=False, indent=1),
        encoding="utf-8")

    # 检查可疑项
    bad = [(p["set"], q["no"], len(q["opts"]), q["stem"][:24])
           for p in payload for q in p["questions"] if len(q["opts"]) < 2]
    if bad:
        print("\n可疑：选项少于 2 个")
        for b in bad:
            print("   ", b)


if __name__ == "__main__":
    main()

