"""content.html → 노션 마크다운(노션 연결로 페이지를 직접 만들 때).

사용:  py -3 to_notion_md.py <작업폴더> <uploads.json>
uploads.json: {"images/1-1-화면.png": "file-upload://<id>", ...}  (notion-create-file-upload 후 업로드한 결과)
결과:  <작업폴더>/notion.md  — notion-create-pages 의 content 로 그대로 넘긴다.
변환: h2→##, h3→###, ol/li→번호 목록(안의 설명·사진은 탭으로 들여 자식으로), ul→•,
      ⚠️ · ✅(💡) · ℹ️ 로 시작하는 문단→키트 상자 3종 콜아웃(꼭 확인해 주세요 빨강 · 이렇게 하면 편해요 초록 · 참고해 주세요 파랑), table→노션 표(첫 줄 머리), img→업로드한 사진.
guide.json 에 "related" 가 있으면 「관련 가이드」 인라인 목록용 related_view.json 도 만든다(맨 아래 참고).
"""
import json, re, sys
from html.parser import HTMLParser
from pathlib import Path

work = Path(sys.argv[1]); up = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
html_src = (work / "content.html").read_text(encoding="utf-8")
ESC = re.compile(r'([\\*~`$\[\]<>{}|^])')


def esc(t):
    return ESC.sub(r"\\\1", t)


# 가이드 디자인 키트 v2 상자 3종(12-04 대표님 「모두 통일」) — 가이드 사이트 build.js 와 같은 규칙
# 「⚠️ 알아 두세요 · …」(옛 원고) → 참고해 주세요 · ⚠️ 그 밖 → 꼭 확인해 주세요 · ✅ 💡 → 이렇게 하면 편해요 · ℹ️ → 참고해 주세요
KIT = {"note": ("ℹ️", "blue_bg", "참고해 주세요"), "tip": ("✅", "green_bg", "이렇게 하면 편해요"), "warn": ("⚠️", "red_bg", "꼭 확인해 주세요")}
KIT_HEAD = re.compile(r"^(알아 ?두세요|참고해 주세요|이렇게 하면 편해요|꼭 확인해 주세요|주의|팁|참고)\s*[·:]?\s*")


def kit_box(text):
    for mark, kind in (("⚠️", "warn"), ("✅", "tip"), ("💡", "tip"), ("ℹ️", "note")):
        if text.startswith(mark):
            body = text[len(mark):].strip()
            m = KIT_HEAD.match(body)
            if kind == "warn" and m and m.group(1).replace(" ", "") == "알아두세요":
                kind = "note"
            body = KIT_HEAD.sub("", body)
            icon, color, title = KIT[kind]
            return f'<callout icon="{icon}" color="{color}">\n\t**{title}** · {body}\n</callout>'
    return None


class C(HTMLParser):
    def __init__(self):
        super().__init__(); self.out = []; self.buf = None; self.bold = False; self.href = None; self.link_text = ""
        self.lists = []; self.in_li_text = False; self.table = None; self.cell = None; self.kind = None

    # ---- 글 조각 ----
    def add(self, s):
        if self.cell is not None:
            self.cell.append(s)
        elif self.buf is not None:
            self.buf.append(s)

    def start(self, kind):
        self.flush(); self.buf = []; self.kind = kind

    def flush(self):
        if self.buf is None:
            return
        text = re.sub(r"[ \t\r\n]+", " ", "".join(self.buf)).strip()
        self.buf = None
        if not text:
            return
        depth = max(0, len(self.lists) - 1)
        ind = "\t" * depth
        k = self.kind
        if k == "h2":
            self.out.append(f"## {text}")
        elif k == "h3":
            self.out.append(f"### {text}")
        elif k == "li":
            lst = self.lists[-1]
            mark = f"{lst['n']}." if lst["type"] == "ol" else "-"
            self.out.append(f"{ind}{mark} {text}")
        elif k == "li-child":
            self.out.append(f"{ind}\t{text}")
        else:
            box = kit_box(text)
            if box:
                self.out.append(box)
            else:
                self.out.append(text)

    def handle_starttag(self, tag, a):
        a = dict(a)
        if tag in ("h2", "h3"):
            self.start(tag)
        elif tag == "p":
            if self.cell is not None:
                return
            if self.lists:
                lst = self.lists[-1]
                if not lst["has_text"]:
                    lst["has_text"] = True; self.start("li")
                else:
                    self.start("li-child")
            else:
                self.start("p")
        elif tag in ("ol", "ul"):
            self.flush(); self.lists.append({"type": tag, "n": int(a.get("start", 1)) - 1, "has_text": False})
        elif tag == "li":
            self.flush(); self.lists[-1]["n"] += 1; self.lists[-1]["has_text"] = False
        elif tag == "img":
            self.flush()
            src = up.get(a.get("src", ""))
            if src:
                ind = "\t" * len(self.lists) if self.lists else ""
                self.out.append(f'{ind}<image src="{src}"></image>')
            else:
                self.out.append(f"(사진 없음: {a.get('src')})")
        elif tag == "table":
            self.flush(); self.table = []
        elif tag == "tr":
            self.table.append([])
        elif tag in ("td", "th"):
            self.cell = []
        elif tag == "b":
            self.add("**")
        elif tag == "mark":  # 기존 페이지의 색 바탕 이름표: <mark>[결제 주기]</mark>, <mark class="yellow">…</mark>
            self.add(f'<span color="{(a.get("class") or "blue")}_bg">**')
        elif tag == "a":
            self.href = a.get("href"); self.add("[")
        elif tag == "br":
            self.add("<br>")

    def handle_endtag(self, tag):
        if tag in ("h2", "h3"):
            self.flush()
        elif tag == "p" and self.cell is None:
            self.flush()
        elif tag == "li":
            self.flush()
        elif tag in ("ol", "ul"):
            self.flush(); self.lists.pop()
        elif tag in ("td", "th"):
            self.table[-1].append(re.sub(r"\s+", " ", "".join(self.cell)).strip()); self.cell = None
        elif tag == "table":
            rows = ['<table header-row="true">']
            for r in self.table:
                rows.append("\t<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>")
            rows.append("</table>")
            self.out.append("\n".join(rows)); self.table = None
        elif tag == "b":
            self.add("**")
        elif tag == "mark":
            self.add("**</span>")
        elif tag == "a":
            self.add(f"]({self.href})"); self.href = None

    def handle_data(self, d):
        if self.buf is None and self.cell is None:
            if not d.strip():
                return
            if self.lists:
                lst = self.lists[-1]
                self.start("li" if not lst["has_text"] else "li-child"); lst["has_text"] = True
            else:
                self.start("p")
        self.add(esc(d))


c = C(); c.feed(html_src); c.flush()
# 번호 목록 사이에 낀 표·콜아웃·문단은 앞 단계의 자식으로 들여 번호가 이어지게 한다
lines = "\n".join(c.out).split("\n")
num = re.compile(r"^(\d+)\. ")
items = [(i, int(m.group(1))) for i, l in enumerate(lines) for m in [num.match(l)] if m]
for (i1, n1), (i2, n2) in zip(items, items[1:]):
    if n2 == n1 + 1:
        moved = False  # 지금 줄이 들여 넣은 표·콜아웃의 속줄인지
        for j in range(i1 + 1, i2):
            l = lines[j]
            if not l or l.startswith("#"):
                moved = False; continue
            if not l.startswith("\t"):
                lines[j] = "\t" + l; moved = True
            elif moved:
                lines[j] = "\t" + l

# ---- 기존 crm-guide 페이지 모양으로 꾸미기(구독제 업그레이드 페이지 기준, 2026-10-15) ----
def style(lines):
    out, i, n = [], 0, len(lines)
    first_h2 = next((k for k, l in enumerate(lines) if l.startswith("## ")), n)
    # 1) 맨 위 소개 제목: ### → 굵은 글(자동 목차에 끼지 않게)
    # 2) 소개의 「이모지 **기능**」+「→ 설명」 줄들 → 회색 네모칸(콜아웃) 하나로
    # 3) 👇 줄 다음의 손으로 쓴 목차(1️⃣…❓) → 누르면 그 구간으로 이동하는 노션 자동 목차
    feat = []
    while i < first_h2:
        l = lines[i]
        if i == 0 and l.startswith("### "):
            out.append(f"**{l[4:].strip()}**"); i += 1; continue  # 제목처럼 굵게, 자동 목차에는 안 들어가게 일반 글
        if re.match(r"^\S+ \*\*.+\*\*$", l) and i + 1 < first_h2 and lines[i + 1].startswith("→"):
            feat.append(f"\t{l}"); feat.append(f"\t{lines[i + 1]}<br>"); i += 2; continue
        if feat:
            out.append('<callout color="gray_bg">'); out += feat; out.append("</callout>"); feat = []
        if l.startswith("👇"):
            out.append("---"); out.append(l); i += 1
            while i < first_h2 and re.match(r"^(\d️⃣|❓)", lines[i]):
                i += 1
            out.append('<table_of_contents color="gray"/>')
            continue
        out.append(l); i += 1
    if feat:
        out.append('<callout color="gray_bg">'); out += feat; out.append("</callout>")
    # 4) 큰 구간(##) 앞에 가로줄
    # 5) 자주 묻는 질문: 제목 바로 아래 회색 안내 「질문 앞의 ▶ 화살표를 누르면 답이 보여요.」 + 질문은 모두 토글.
    # 노션 토글은 화살표만 눌러야 열리고(공개 사이트에서 질문 글자를 눌러도 안 열림), 「처음부터 열린 토글」은 저장할 수 없다
    # (열림 상태는 보는 사람마다 따로, 공개 사이트는 늘 닫힘) — 2026-10-22 확인 · 사용자 결정.
    in_faq = False
    while i < n:
        l = lines[i]
        if l.startswith("## "):
            out.append("---"); out.append(l); in_faq = "❓" in l; i += 1
            if in_faq:
                out.append('<span color="gray">질문 앞의 ▶ 화살표를 누르면 답이 보여요.</span>')
            continue
        if in_faq and re.match(r"^\*\*Q\. .+\*\*$", l):
            q = l.strip("*").strip(); i += 1
            body = []
            while i < n and not lines[i].startswith(("**Q. ", "## ")) and not lines[i].startswith("궁금한 점은"):
                body.append("\t" + lines[i]); i += 1
            out.append(f"<details>\n<summary>**{q}**</summary>"); out += body; out.append("</details>")
            continue
        out.append(l); i += 1
    return out



lines = style(lines)
md = "\n".join(lines)
md = md.replace("** **", " ").replace("****", "")
# **「카드 변경 중」**으로 처럼 굵은 글이 문장부호로 끝나고 바로 글자가 붙으면 노션이 굵게 못 읽고 별표가 그대로 보인다(2026-10-21)
# → 낫표·괄호를 굵은 글 밖으로 뺀다: 「**카드 변경 중**」으로
md = re.sub(r"\*\*([「『(\[])([^*\n]+?)([」』)\]])\*\*", r"\1**\2**\3", md)
md = re.sub(r"\*\*(\\\[)([^*\n]+?)(\\\])\*\*", r"\1**\2**\3", md)  # **\[버튼\]**과 → \[**버튼**\]과
(work / "notion.md").write_text(md, encoding="utf-8")
sys.stdout.reconfigure(encoding="utf-8")
print(f"완료: {len(c.out)}블록 → {work / 'notion.md'}")

# ---- 「관련 가이드」 인라인 목록(옆 패널로 열림, 2026-10-15 확인) ----
# 마크다운으로는 못 넣는다 → 페이지를 만든 뒤 notion-create-view 로 맨 끝에 붙인다.
# guide.json 에 "related": "문자" (제목에 들어갈 낱말) 가 있으면 그 호출 값을 related_view.json 으로 남긴다.
gj = work / "guide.json"
rel = json.loads(gj.read_text(encoding="utf-8")).get("related") if gj.exists() else None
if rel:
    call = {"data_source_id": "collection://987b7186-5e6f-450f-80ba-9ee1b1d4189b",  # 바디코디 공지사항
            "parent_page_id": "<만든 페이지 id>", "name": "관련 가이드", "type": "list",
            "configure": f'FILTER "" CONTAINS "{rel}"'}  # 제목 속성 이름이 빈 문자열("")
    (work / "related_view.json").write_text(json.dumps(call, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"다음: 페이지 생성 후 notion-create-view 로 「관련 가이드」 목록 추가 → {work / 'related_view.json'}")
