"""원고(content.html) + 사진(images/) → 운영팀에 넘길 파일 네 가지.

사용:  py -3 build_outputs.py <작업폴더>
작업폴더:  guide.json  {"title","icon","date","checklist":[{"check","detail"}], "notes":["운영팀만 볼 메모"]}
           content.html  노션식 원고(h2·h3·p·ol/ul·table·img·a·b 만 사용)
           images/*.png
결과(<작업폴더>/전달/):
  <제목>.docx                — 운영팀이 고치는 원본(워드). 노션 「가져오기 → Word」로 사진까지 올라감
  <제목>-노션붙여넣기.html     — 크롬으로 열어 「전체 복사」 → 노션에 Ctrl+V
  <제목>-노션가져오기.zip      — 노션 「가져오기 → HTML」용(사진 포함, 붙여넣기에서 사진이 빠질 때)
  <제목>-운영팀-확인목록.docx  — 넘기기 전·올리기 전 확인할 것
"""
import base64, html, json, re, sys, zipfile
from html.parser import HTMLParser
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from PIL import Image

work = Path(sys.argv[1])
g = json.loads((work / "guide.json").read_text(encoding="utf-8"))
TITLE, ICON = g["title"], g.get("icon", "📘")
content = (work / "content.html").read_text(encoding="utf-8")
OUT = work / "전달"; OUT.mkdir(exist_ok=True)
safe = re.sub(r'[\\/:*?"<>|]', "", TITLE).replace(" ", "-")
sys.stdout.reconfigure(encoding="utf-8")
problems = []

# ---------- 검사: 깨진 사진·내부 용어·개인정보 ----------
for src in re.findall(r'<img[^>]+src="([^"]+)"', content):
    if not (work / src).exists():
        problems.append(f"사진 없음: {src}")
INTERNAL = ["배치", "API", "서버", "DB", "배포", "룰", "트리거", "파일럿", "개발팀", "QA", "E2E", "stage", "로컬", "배지", "패널", "시트", "토글", "플래그", "어드민"]
plain = re.sub(r"<[^>]+>", " ", content)
for w in INTERNAL:
    if re.search(rf"(?<![가-힣A-Za-z]){re.escape(w)}", plain):
        problems.append(f"고객이 모를 수 있는 말: 「{w}」")
if re.search(r"01[016789]-?\d{3,4}-?\d{4}", plain):
    problems.append("휴대폰 번호처럼 보이는 글자가 있음")


# ---------- 1) 노션 붙여넣기 페이지 ----------
def data_uri(src):
    mime = "gif" if src.lower().endswith(".gif") else "png"
    return f"data:image/{mime};base64," + base64.b64encode((work / src).read_bytes()).decode()


embedded = re.sub(r'<img src="(images/[^"]+)"', lambda m: f'<img src="{data_uri(m.group(1))}"', content)
preview = re.sub(r"<img [^>]+>", lambda m: f'<figure class="shot">{m.group(0)}<button type="button" class="imgcopy">이 사진만 복사</button></figure>', embedded)
page = f"""<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(TITLE)} — 노션 붙여넣기용</title><meta name="date" content="{g.get('date','')}">
<style>:root{{--ink:#37352f;--mut:#787774;--line:#e9e9e7;--soft:#f7f6f3;--blue:#2383e2}}
body{{margin:0;background:var(--soft);color:var(--ink);font:16px/1.65 -apple-system,BlinkMacSystemFont,"Segoe UI","Apple SD Gothic Neo","Malgun Gothic",sans-serif;word-break:keep-all}}
.bar{{position:sticky;top:0;z-index:5;background:#fffbe6;border-bottom:1px solid #f1e3a6;padding:14px 16px}}
.bar .in{{max-width:900px;margin:0 auto;display:flex;flex-wrap:wrap;gap:10px 16px;align-items:center}}
.bar ol{{margin:0;padding-left:20px;font-size:14.5px;flex:1 1 420px}}
.bar button{{font:inherit;font-weight:700;background:var(--blue);color:#fff;border:0;border-radius:8px;padding:12px 22px;cursor:pointer}}
.msg{{font-size:14px;color:#0f7b6c;font-weight:600;min-height:1em}}
.page{{max-width:900px;margin:24px auto 80px;background:#fff;border-radius:4px;padding:48px 64px;box-shadow:0 1px 3px rgba(15,15,15,.08)}}
@media (max-width:700px){{.page{{padding:28px 18px;margin:12px 8px 60px}}}}
.icon{{font-size:64px;line-height:1}} h1.t{{font-size:40px;margin:8px 0 18px}}
h2{{font-size:24px;margin:2em 0 .4em}} h3{{font-size:20px;margin:1.4em 0 .3em}} p{{margin:4px 0}} li{{margin:6px 0}}
table{{border-collapse:collapse;width:100%;margin:12px 0;font-size:15px}} th,td{{border:1px solid var(--line);padding:7px 9px;text-align:left;vertical-align:top}} th{{background:var(--soft)}}
img{{max-width:100%;display:block;margin:8px 0;border-radius:4px}} figure.shot{{margin:6px 0;position:relative}}
.imgcopy{{position:absolute;top:10px;right:10px;font:inherit;font-size:13px;background:rgba(255,255,255,.95);border:1px solid var(--line);border-radius:6px;padding:4px 10px;cursor:pointer}}
a{{color:var(--blue)}}</style></head><body>
<div class="bar"><div class="in"><ol>
<li>노션에서 새 페이지를 만들고 제목 <b>{html.escape(TITLE)}</b>, 아이콘 {ICON} 를 넣습니다.</li>
<li><b>「전체 복사」</b>를 누르고 노션 본문 첫 줄에서 <b>Ctrl+V</b>.</li>
<li>사진이 빠진 자리는 그 사진의 「이 사진만 복사」 → 그 자리에 Ctrl+V. 다 빠지면 같은 폴더의 zip 을 노션 「가져오기 → HTML」로.</li>
</ol><div><button type="button" id="copyAll">전체 복사</button><div class="msg" id="msg"></div></div></div></div>
<article class="page"><div class="icon">{ICON}</div><h1 class="t">{html.escape(TITLE)}</h1>{preview}</article>
<template id="clean">{embedded}</template>
<script>
const msg=t=>{{const m=document.getElementById('msg');m.textContent=t;clearTimeout(msg.t);msg.t=setTimeout(()=>m.textContent='',4000)}};
document.getElementById('copyAll').onclick=async()=>{{const h=document.getElementById('clean').innerHTML,t=document.querySelector('.page').innerText;
try{{await navigator.clipboard.write([new ClipboardItem({{'text/html':new Blob([h],{{type:'text/html'}}),'text/plain':new Blob([t],{{type:'text/plain'}})}})]);msg('복사했습니다. 노션에 붙여넣으세요.')}}
catch(e){{const b=document.createElement('div');b.innerHTML=h;b.style.cssText='position:fixed;left:-99999px;top:0';document.body.appendChild(b);const r=document.createRange();r.selectNodeContents(b);const s=getSelection();s.removeAllRanges();s.addRange(r);document.execCommand('copy');s.removeAllRanges();b.remove();msg('복사했습니다. 노션에 붙여넣으세요.')}}}};
document.querySelectorAll('.imgcopy').forEach(b=>b.onclick=async()=>{{try{{const blob=await(await fetch(b.previousElementSibling.src)).blob();await navigator.clipboard.write([new ClipboardItem({{[blob.type]:blob}})]);msg('사진을 복사했습니다.')}}catch(e){{msg('사진에서 마우스 오른쪽 → 이미지 복사를 써 주세요.')}}}});
</script></body></html>"""
(OUT / f"{safe}-노션붙여넣기.html").write_text(page, encoding="utf-8")

# ---------- 2) 노션 가져오기 zip ----------
with zipfile.ZipFile(OUT / f"{safe}-노션가져오기.zip", "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr(f"{TITLE}.html", f'<!doctype html><html><head><meta charset="utf-8"><title>{html.escape(TITLE)}</title></head><body><h1>{html.escape(TITLE)}</h1>{content}</body></html>')
    for p in sorted(list((work / "images").glob("*.png")) + list((work / "images").glob("*.gif"))):
        z.write(p, f"images/{p.name}")


# ---------- 3) 워드(.docx) ----------
class Blocks(HTMLParser):
    """content.html 을 문단 단위로 나눈다: (종류, 글조각들, 추가정보)."""

    def __init__(self):
        super().__init__(); self.out = []; self.runs = None; self.fmt = []; self.lists = []; self.table = None; self.cell = None; self.href = None

    def start_runs(self, kind, extra=None):
        self.end_runs(); self.runs = []; self.kind = kind; self.extra = extra or {}

    def end_runs(self):
        if self.runs is not None:
            if any(t.strip() for t, *_ in self.runs):
                self.out.append((self.kind, self.runs, self.extra))
            self.runs = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("h1", "h2", "h3", "h4"):
            self.start_runs(tag)
        elif tag == "p":
            if self.cell is not None:
                return
            if self.lists:
                lst = self.lists[-1]
                first = not lst["used_p"]; lst["used_p"] = True
                self.start_runs("li" if first else "li-cont", {"list": lst})
            else:
                self.start_runs("p")
        elif tag in ("ol", "ul"):
            self.end_runs(); self.lists.append({"type": tag, "start": int(a.get("start", 1)), "id": None, "used_p": False})
        elif tag == "li":
            self.end_runs(); self.lists[-1]["used_p"] = False
        elif tag == "img":
            self.end_runs(); self.out.append(("img", a.get("src"), {"list": self.lists[-1] if self.lists else None}))
        elif tag == "table":
            self.end_runs(); self.table = []
        elif tag == "tr":
            self.table.append([])
        elif tag in ("td", "th"):
            self.cell = {"head": tag == "th", "runs": []}; self.runs_saved = self.runs; self.runs = self.cell["runs"]
        elif tag == "b":
            self.fmt.append("b")
        elif tag == "a":
            self.href = a.get("href")
        elif tag == "br" and self.runs is not None:
            self.runs.append(("\n", False, None))

    def handle_endtag(self, tag):
        if tag in ("h1", "h2", "h3", "h4", "p") and self.cell is None:
            self.end_runs()
        elif tag == "li":
            self.end_runs()
        elif tag in ("ol", "ul"):
            self.end_runs(); self.lists.pop()
        elif tag in ("td", "th"):
            self.table[-1].append(self.cell); self.runs = None; self.cell = None
        elif tag == "table":
            self.out.append(("table", self.table, {})); self.table = None
        elif tag == "b" and self.fmt:
            self.fmt.pop()
        elif tag == "a":
            self.href = None

    def handle_data(self, d):
        if self.runs is None:
            if not d.strip():
                return
            if self.lists and self.cell is None:
                lst = self.lists[-1]; first = not lst["used_p"]; lst["used_p"] = True
                self.start_runs("li" if first else "li-cont", {"list": lst})
            else:
                self.start_runs("p")
        self.runs.append((re.sub(r"\s+", " ", d), "b" in self.fmt, self.href))


def add_hyperlink(par, text, url, bold):
    rid = par.part.relate_to(url, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink", is_external=True)
    h = OxmlElement("w:hyperlink"); h.set(qn("r:id"), rid)
    r = OxmlElement("w:r"); rpr = OxmlElement("w:rPr")
    for tagname, val in (("w:color", "2383E2"), ("w:u", "single")):
        e = OxmlElement(tagname); e.set(qn("w:val"), val); rpr.append(e)
    if bold:
        rpr.append(OxmlElement("w:b"))
    r.append(rpr); t = OxmlElement("w:t"); t.text = text; t.set(qn("xml:space"), "preserve"); r.append(t); h.append(r)
    par._p.append(h)


def fill(par, runs):
    first = True
    for text, bold, href in runs:
        if first:
            text = text.lstrip(); first = False
        if href:
            add_hyperlink(par, text, href, bold)
        elif text == "\n":
            par.add_run().add_break()
        else:
            par.add_run(text).bold = bold


def new_numbering(doc, start):
    """번호 목록마다 목록 틀(abstractNum)을 따로 복사해 start 부터 센다.
    같은 틀을 여러 목록이 나눠 쓰면 워드가 중간(사진·설명 문단 뒤)에서 번호를 1로 다시 시작하는 일이 있었다(2026-10-21)."""
    import copy
    numbering = doc.part.numbering_part.numbering_definitions._numbering
    style = doc.styles["List Number"]
    num_id_old = style.element.pPr.numPr.numId.val
    abstract = numbering.xpath(f'./w:num[@w:numId="{num_id_old}"]/w:abstractNumId')[0].get(qn("w:val"))
    src = numbering.xpath(f'./w:abstractNum[@w:abstractNumId="{abstract}"]')[0]
    new_abs = max(int(a.get(qn("w:abstractNumId"))) for a in numbering.xpath("./w:abstractNum")) + 1
    clone = copy.deepcopy(src); clone.set(qn("w:abstractNumId"), str(new_abs))
    for tag in ("w:nsid", "w:tmpl", "w:numStyleLink", "w:styleLink"):
        for e in clone.findall(qn(tag)):
            clone.remove(e)
    for lvl in clone.findall(qn("w:lvl")):
        if lvl.get(qn("w:ilvl")) == "0" and lvl.find(qn("w:start")) is not None:
            lvl.find(qn("w:start")).set(qn("w:val"), str(start))
    numbering.xpath("./w:abstractNum")[-1].addnext(clone)  # abstractNum 은 num 보다 앞에 있어야 한다
    new_id = max(int(n.get(qn("w:numId"))) for n in numbering.xpath("./w:num")) + 1
    num = OxmlElement("w:num"); num.set(qn("w:numId"), str(new_id))
    an = OxmlElement("w:abstractNumId"); an.set(qn("w:val"), str(new_abs)); num.append(an)
    numbering.append(num)
    return new_id


def set_num(par, num_id):
    ppr = par._p.get_or_add_pPr(); np_ = OxmlElement("w:numPr")
    il = OxmlElement("w:ilvl"); il.set(qn("w:val"), "0"); ni = OxmlElement("w:numId"); ni.set(qn("w:val"), str(num_id))
    np_.append(il); np_.append(ni)
    ps = ppr.find(qn("w:pStyle"))
    (ps.addnext(np_) if ps is not None else ppr.insert(0, np_))  # 순서: pStyle 바로 뒤


def widths(table, cms, size=None):
    """표 칸 너비(cm)를 정하고, 글자 크기를 줄일 수 있다."""
    table.autofit = False
    for row in table.rows:
        for c, w in zip(row.cells, cms):
            c.width = Cm(w)
            if size:
                for par in c.paragraphs:
                    for r in par.runs:
                        r.font.size = Pt(size)


doc = Document()
st = doc.styles["Normal"]; st.font.name = "맑은 고딕"; st.font.size = Pt(10.5)
st.element.rPr.rFonts.set(qn("w:eastAsia"), "맑은 고딕")
for sec in doc.sections:
    sec.left_margin = sec.right_margin = Cm(2)
doc.add_heading(f"{ICON} {TITLE}", 0)
bp = Blocks(); bp.feed(content); bp.end_runs()
usable = doc.sections[0].page_width - doc.sections[0].left_margin - doc.sections[0].right_margin
for kind, data, extra in bp.out:
    if kind in ("h1", "h2", "h3", "h4"):
        level = {"h1": 1, "h2": 1, "h3": 2, "h4": 3}[kind]
        fill(doc.add_heading(level=level), data)
    elif kind == "p":
        fill(doc.add_paragraph(), data)
    elif kind in ("li", "li-cont"):
        lst = extra["list"]
        if kind == "li":
            par = doc.add_paragraph(style="List Number" if lst["type"] == "ol" else "List Bullet")
            if lst["type"] == "ol":
                if lst["id"] is None:
                    lst["id"] = new_numbering(doc, lst["start"])
                set_num(par, lst["id"])
        else:
            par = doc.add_paragraph(); par.paragraph_format.left_indent = Cm(0.63)
        fill(par, data)
    elif kind == "img":
        p = work / data
        if p.exists():
            w, h = Image.open(p).size
            width = min(usable, int(usable * (0.55 if h > w * 0.9 else 1.0)), w * 9525)  # 작은 사진은 원래 크기보다 키우지 않음
            par = doc.add_paragraph(); par.alignment = WD_ALIGN_PARAGRAPH.CENTER
            if extra.get("list"):
                par.paragraph_format.left_indent = Cm(0.63)
            par.add_run().add_picture(str(p), width=width)
    elif kind == "table":
        cols = max(len(r) for r in data)
        t = doc.add_table(rows=len(data), cols=cols); t.style = "Table Grid"
        for i, row in enumerate(data):
            for j, cell in enumerate(row):
                c = t.cell(i, j); c.paragraphs[0].text = ""
                fill(c.paragraphs[0], [(x, b or cell["head"], hr) for x, b, hr in cell["runs"]])
        doc.add_paragraph()
doc.core_properties.title = TITLE
doc.save(OUT / f"{safe}.docx")

# ---------- 4) 운영팀 확인 목록 ----------
ck = Document()
for sec in ck.sections:
    sec.left_margin = sec.right_margin = Cm(2)
ck.styles["Normal"].font.name = "맑은 고딕"; ck.styles["Normal"].element.rPr.rFonts.set(qn("w:eastAsia"), "맑은 고딕")
ck.add_heading(f"{TITLE} — 운영팀 확인 목록", 0)
ck.add_paragraph(f"초안 작성일 {g.get('date','')} · 이 문서는 운영팀 내부용입니다(고객에게 보내지 않음).")
ck.add_heading("넘겨받은 파일", 1)
for name, what in ((f"{safe}.docx", "고칠 원본. 워드에서 고친 뒤 노션 「가져오기 → Word」로 올리면 사진까지 들어갑니다."),
                   (f"{safe}-노션붙여넣기.html", "고칠 것이 없으면 크롬으로 열어 「전체 복사」 → 노션 Ctrl+V."),
                   (f"{safe}-노션가져오기.zip", "붙여넣기에서 사진이 빠질 때 노션 「가져오기 → HTML」로.")):
    ck.add_paragraph(f"{name} — {what}", style="List Bullet")
base = [("화면이 지금 운영 CRM 과 같은지", "메뉴 이름·버튼 이름·사진을 실제 화면과 한 번 대조"),
        ("고객이 모를 말이 없는지", "내부·개발 용어, 테스트용 이름(QA·테스트·개발팀 등)이 글이나 사진에 남았는지"),
        ("개인정보가 없는지", "사진 속 회원 이름·전화번호·담당자 이름이 가려졌는지"),
        ("링크가 열리는지", "본문 속 crm-guide 링크를 눌러 확인"),
        ("올릴 자리와 제목·아이콘", "crm-guide 어느 메뉴 아래에 올릴지, 기존 페이지를 바꿀지 새로 만들지"),
        ("올린 뒤 모양", "노션에서 번호 목록·표·사진 크기가 깨지지 않았는지")]
t = ck.add_table(rows=1, cols=3); t.style = "Table Grid"
for c, txt in zip(t.rows[0].cells, ("확인", "무엇을", "보는 법")):
    c.text = txt; c.paragraphs[0].runs[0].bold = True
for chk, how in base + [(x["check"], x.get("detail", "")) for x in g.get("checklist", [])]:
    r = t.add_row().cells; r[0].text = "☐"; r[1].text = chk; r[2].text = how
widths(t, [1.0, 4.6, 11.4], 9.5)
ev_path = work / "evidence.json"
if ev_path.exists():
    ev = json.loads(ev_path.read_text(encoding="utf-8"))
    bad = [e for e in ev if e.get("verdict") != "맞음"]
    ck.add_heading("근거 대조표", 1)
    from collections import Counter
    cnt = " · ".join(f"{k} {v}" for k, v in Counter(e.get("verdict", "") for e in ev).items())
    ck.add_paragraph(f"원고 문장 {len(ev)}개를 코드·운영 화면 문구와 대조했습니다({cnt}). 「다름」이 남아 있으면 원고를 고치고, 「확인 못 함」은 담당자에게 확인해 주세요.")
    if any(e.get("verdict") == "다름" and not e.get("fixed") for e in ev):
        problems.append("근거 대조에서 「다름」이 남아 있음 — 원고에 반영 필요")
    et = ck.add_table(rows=1, cols=4); et.style = "Table Grid"
    for c, txt in zip(et.rows[0].cells, ("문장", "판정", "근거", "고칠 점")):
        c.text = txt; c.paragraphs[0].runs[0].bold = True
    for e in sorted(ev, key=lambda e: 0 if e.get("verdict") != "맞음" else 1):
        r = et.add_row().cells
        r[0].text = e.get("claim", ""); r[1].text = e.get("verdict", ""); r[2].text = e.get("source", ""); r[3].text = e.get("fix", "")
    widths(et, [4.6, 1.8, 5.0, 5.6], 8.5)
if g.get("notes"):
    ck.add_heading("작성하며 알게 된 것 (내부 참고)", 1)
    for n in g["notes"]:
        ck.add_paragraph(n, style="List Bullet")
if problems:
    ck.add_heading("자동 검사에서 걸린 것", 1)
    for n in problems:
        ck.add_paragraph(n, style="List Bullet")
ck.save(OUT / f"{safe}-운영팀-확인목록.docx")

print(f"완료 → {OUT}")
for p in sorted(OUT.iterdir()):
    print(f"  {p.name}  ({p.stat().st_size/1e6:.1f}MB)")
if problems:
    print("자동 검사:", *problems, sep="\n  - ")
