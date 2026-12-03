import json, sys, pathlib
sys.stdout.reconfigure(encoding="utf-8")
ROOT = pathlib.Path(r"C:\Users\lenovo\Documents\deepseek-harness\default-workspace\Mayuan-quiz")
B = ROOT / "build"
d = json.loads((B/"parsed.json").read_text(encoding="utf-8"))
A = json.loads((B/"answers.json").read_text(encoding="utf-8"))

missing, used = [], set()
for f in d["files"]:
    for q in f["questions"]:
        if q.get("ans"):
            continue
        key = f"{f['set']}|{q['sec']}|{q['no']}"
        if key in A:
            q["ans"] = A[key]["a"]
            q["exp"] = A[key].get("e", "")
            q["src"] = "ai"
            used.add(key)
        else:
            missing.append(key)
unused = [k for k in A if k not in used]
print("缺答案:", missing if missing else "无")
print("答案键未被使用:", unused if unused else "无")
# 校验答案合法性
bad = []
for f in d["files"]:
    for q in f["questions"]:
        if not q.get("ans"): continue
        if any(a not in q["opts"] for a in q["ans"]):
            bad.append((f["set"], q["no"], q["ans"], "".join(q["opts"])))
print("答案不在选项中:", bad if bad else "无")
(B/"final.json").write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
tot = sum(len(f["questions"]) for f in d["files"])
print("总题数:", tot, " 原创答案:", sum(1 for f in d["files"] for q in f["questions"] if q.get("src") != "ai"),
      " AI补答案:", sum(1 for f in d["files"] for q in f["questions"] if q.get("src") == "ai"))
