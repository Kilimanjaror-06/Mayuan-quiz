"""从 sharewh1.xuexi365.com 分享页提取内嵌的笔记正文（window.obj.noteDetail.content）。
用法: python fetch_share.py <url> <输出文件名(不含扩展名)>
"""
import sys, pathlib, json, re, urllib.request
sys.stdout.reconfigure(encoding="utf-8")

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUTDIR = ROOT / "build" / "src_text"

def extract(url: str) -> str:
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"})
    t = urllib.request.urlopen(req, timeout=40).read().decode("utf-8", errors="replace")
    i = t.find("noteDetail")
    if i < 0:
        raise SystemExit("页面里没有 noteDetail，可能是无效链接")
    seg = t[i:i + 400000]
    m = re.search(r'"content":"((?:[^"\\]|\\.)*)"', seg)
    if not m:
        raise SystemExit("没有找到 content 字段")
    return json.loads('"' + m.group(1) + '"')

if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit("用法: python fetch_share.py <url> <name>")
    url, name = sys.argv[1], sys.argv[2]
    content = extract(url)
    OUTDIR.mkdir(parents=True, exist_ok=True)
    p = OUTDIR / f"{name}.txt"
    p.write_text(content, encoding="utf-8")
    print(f"saved {p}  ({len(content)} chars)")
    print("---- 开头 ----")
    print(content[:220])
    print("---- 结尾 ----")
    print(content[-160:])
