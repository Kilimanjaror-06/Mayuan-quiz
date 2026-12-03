import sys, pathlib
sys.stdout.reconfigure(encoding="utf-8")
from pypdf import PdfReader

SRC = pathlib.Path(r"E:\Desktop\6-Ziliao\马原题目")
OUT = pathlib.Path(r"C:\Users\lenovo\Documents\deepseek-harness\default-workspace\Mayuan-quiz\build\src_text")
OUT.mkdir(parents=True, exist_ok=True)
rows = []
for p in sorted(SRC.glob("*.pdf")):
    try:
        rd = PdfReader(str(p))
        parts = []
        for i, pg in enumerate(rd.pages):
            try:
                t = pg.extract_text() or ""
            except Exception as e:
                t = f"[[err p{i+1}: {e}]]"
            parts.append(f"\n===== PAGE {i+1} =====\n" + t)
        text = "".join(parts)
        cjk = sum(1 for ch in text if "\u4e00" <= ch <= "\u9fff")
        (OUT / (p.stem + ".txt")).write_text(text, encoding="utf-8")
        rows.append((p.name, len(rd.pages), len(text), cjk, "TEXT" if cjk > 50 else "IMAGE/SCAN"))
    except Exception as e:
        rows.append((p.name, -1, 0, 0, f"FAIL {e}"))
for r in rows:
    print(f"{r[0]:36s} pages={r[1]:3d} chars={r[2]:7d} cjk={r[3]:7d} {r[4]}")
