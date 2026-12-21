"""받은 안내 HTML(모양이 매번 달라도 됨)에서 글과 사진을 뽑는다.

사용:  py -3 extract_source.py <받은.html> <작업폴더>
결과:  <작업폴더>/source/outline.md   — 글 순서대로(제목 #, 문단, 목록, 표, [사진 sNN: 설명])
       <작업폴더>/source/sNN.png       — 문서에 박힌 사진 전부(img data URI, CSS background, 장면 JSON 안 사진)
       <작업폴더>/source/scenes.md     — 1형 재생기 장면이 있으면 장면별 단계 설명과 사진 번호
"""
import base64, html, io, json, re, sys
from html.parser import HTMLParser
from pathlib import Path

try:
    from PIL import Image
except ImportError:
    Image = None

src = Path(sys.argv[1]); work = Path(sys.argv[2])
out = work / "source"; out.mkdir(parents=True, exist_ok=True)
text = src.read_text(encoding="utf-8", errors="replace")
seen = {}
count = 0


def save(uri, label):
    """data URI 하나를 sNN.png 로 저장하고 이름을 돌려준다(같은 사진은 한 번만)."""
    global count
    key = uri[-200:]
    if key in seen:
        return seen[key]
    m = re.match(r"data:image/(\w+);base64,(.+)", uri, re.S)
    if not m:
        return None
    raw = base64.b64decode(m.group(2))
    count += 1
    name = f"s{count:02d}"
    if Image:
        im = Image.open(io.BytesIO(raw))
        im.convert("RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB").save(out / f"{name}.png")
        size = f"{im.width}x{im.height}"
    else:
        (out / f"{name}.{m.group(1)}").write_bytes(raw); size = "?"
    seen[key] = f"{name} ({size}) {label}".strip()
    return seen[key]


# 1형 재생기 장면 데이터
scene_lines = []
for m in re.finditer(r'<script[^>]*type="application/json"[^>]*>(.*?)</script>', text, re.S):
    try:
        data = json.loads(m.group(1))
    except Exception:
        continue
    if not isinstance(data, dict):
        continue
    for sid, sc in data.items():
        if not isinstance(sc, dict) or "steps" not in sc:
            continue
        scene_lines.append(f"\n## 장면 {sid} · {sc.get('device','')} · {sc.get('title','')}")
        for k, st in enumerate(sc["steps"], 1):
            ref = save(st.get("img", ""), f"장면 {sid}-{k}") if str(st.get("img", "")).startswith("data:") else None
            box = st.get("box")
            scene_lines.append(f"{k}. [{st.get('action','')}] {re.sub('<[^>]+>','',st.get('caption',''))}"
                               f"  — 사진 {ref or '-'} · 좌표기준 {st.get('w')}x{st.get('h')} · box {box}")
if scene_lines:
    (out / "scenes.md").write_text("# 재생기 장면\n" + "\n".join(scene_lines), encoding="utf-8")


class P(HTMLParser):
    BLOCK = {"h1": "# ", "h2": "## ", "h3": "### ", "h4": "#### ", "h5": "##### ", "li": "- ", "p": "", "summary": "▸ ",
             "tr": "| ", "div": "", "section": "", "figcaption": "  ", "caption": ""}

    def __init__(self):
        super().__init__(); self.lines = []; self.cur = ""; self.skip = 0

    def flush(self):
        t = re.sub(r"\s+", " ", self.cur).strip()
        if t:
            self.lines.append(t)
        self.cur = ""

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("script", "style", "template", "noscript"):
            self.skip += 1; return
        if tag in self.BLOCK:
            self.flush(); self.cur = self.BLOCK[tag]
        if tag in ("td", "th"):
            self.cur += " "
        if tag == "br":
            self.cur += " / "
        if tag == "img" and str(a.get("src", "")).startswith("data:"):
            ref = save(a["src"], a.get("alt", ""))
            self.flush(); self.lines.append(f"[사진 {ref}]")
        st = a.get("style", "") or ""
        for u in re.findall(r"url\(['\"]?(data:image[^'\")]+)", st):
            ref = save(u, "배경 그림"); self.flush(); self.lines.append(f"[사진 {ref}]")
        if a.get("data-title") and tag in ("section", "div"):
            self.flush(); self.lines.append(f"\n=== 묶음: {a['data-title']} ===")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "template", "noscript"):
            self.skip = max(0, self.skip - 1); return
        if tag in ("td", "th"):
            self.cur += " |"
        if tag in self.BLOCK:
            self.flush()

    def handle_data(self, d):
        if not self.skip:
            self.cur += d


p = P(); p.feed(text); p.flush()
title = re.search(r"<title>(.*?)</title>", text, re.S)
head = f"# 원본: {src.name}\n제목: {html.unescape(title.group(1)).strip() if title else '-'}\n사진 {count}장\n\n"
(out / "outline.md").write_text(head + "\n".join(p.lines), encoding="utf-8")
sys.stdout.reconfigure(encoding="utf-8")
print(f"완료: 글 {len(p.lines)}줄 · 사진 {count}장 · 재생기 장면 {'있음' if scene_lines else '없음'} → {out}")
