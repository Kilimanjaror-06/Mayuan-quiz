# -*- coding: utf-8 -*-
"""把 final.json 组装成站点数据并注入模板，生成单文件 index.html。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build"
TEMPLATE = BUILD / "template.html"
SITE = ROOT / "index.html"

CHAPTER_META = {
    "0": ("导论", "导论 马克思主义是关于无产阶级和人类解放的科学"),
    "1": ("第一章", "第一章 世界的物质性及发展规律"),
    "2": ("第二章", "第二章 实践与认识及其发展规律"),
    "3": ("第三章", "第三章 人类社会及其发展规律"),
    "4": ("第四章", "第四章 资本主义的本质及规律"),
}
ORDER = ["0", "1", "2", "3", "4"]


def main():
    data = json.loads((BUILD / "final.json").read_text(encoding="utf-8"))

    # 按章聚合
    by_ch = {c: [] for c in ORDER}
    for f in data["files"]:
        by_ch[f["ch"]].extend(f["questions"])

    chapters = []
    for cid in ORDER:
        short, title = CHAPTER_META[cid]
        qs = by_ch[cid]
        out = []
        for i, q in enumerate(qs, start=1):
            out.append({
                "id": f"{cid}-{i}",
                "n": i,
                "no": q["no"],
                "set": q["set"],
                "sec": q["sec"],
                "type": "multi" if len(q["ans"]) > 1 else "single",
                "stem": q["stem"],
                "opts": dict(sorted(q["opts"].items())),
                "ans": list(q["ans"]),
                "exp": q.get("exp") or "",
                "src": q.get("src") or "paper",
            })
        chapters.append({"id": cid, "short": short, "title": title, "questions": out})

    all_q = [q for c in chapters for q in c["questions"]]
    payload = {
        "meta": {"title": "马原刷题", "version": "2026.12",
                 "source": "马原选择题 PDF（10 份）"},
        "chapters": chapters,
        "stats": {
            "chapters": len(chapters),
            "questions": len(all_q),
            "single": sum(1 for q in all_q if q["type"] == "single"),
            "multi": sum(1 for q in all_q if q["type"] == "multi"),
            "ai": sum(1 for q in all_q if q["src"] == "ai"),
        },
    }

    html = TEMPLATE.read_text(encoding="utf-8")
    blob = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    if "</script" in blob.lower():
        raise SystemExit("题库文本中出现 </script，需要转义")
    html = html.replace("__QB_JSON__", blob)
    SITE.write_text(html, encoding="utf-8")

    st = payload["stats"]
    print(f"章节 {st['chapters']} 个 | 题目 {st['questions']} 道"
          f"（单选 {st['single']} / 多选 {st['multi']}）| AI 补答案 {st['ai']} 道")
    for c in chapters:
        sets = {}
        for q in c["questions"]:
            sets[q["set"]] = sets.get(q["set"], 0) + 1
        detail = "，".join(f"{k} {v}" for k, v in sets.items())
        print(f"  {c['short']:<5} {len(c['questions']):>3} 题  {detail}")
    print(f"✅ {SITE}  ({SITE.stat().st_size/1024:.0f} KB)")


if __name__ == "__main__":
    main()
