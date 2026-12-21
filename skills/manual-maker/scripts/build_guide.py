"""안내 문서 조립기 — guide.json + body.html + 캡처 이미지 → 파일 하나짜리 HTML.

사용:  py -3 build_guide.py <작업폴더> [-o 결과.html] [--quality 72] [--max-width 1440]

작업폴더 구성
  guide.json  {"type":"steps|manual|slides",  (steps = 3형 한 장 단계 안내 · 기본, who/when/what/todo 추가)"audience":"internal|external","title","sub","description","date","scenes":{...}}
              (scenes 는 manual 만. slides 는 body.html 의 <section class="step"> 들)
  body.html   <main> 안에 들어갈 본문. 장면 자리는 <scene id="a1" tag="staff" who="직원 · CRM"></scene>
  shots/      캡처 PNG/JPG (step.img 는 작업폴더 기준 상대 경로)

step 필드: img, w, h, action(click|hover|type|look|none), x, y, box{x,y,w,h}|null,
           caption, url(데스크톱 주소줄 문구), text(type 일 때 입력값), note(선택)
"""
import argparse, base64, html, io, json, re, sys
from pathlib import Path

try:
    from PIL import Image
except ImportError:
    Image = None

HERE = Path(__file__).resolve().parent
SHELL = HERE.parent / "assets" / "shell.html"
SLIDES_SHELL = HERE.parent / "assets" / "slides-shell.html"
STEPS_SHELL = HERE.parent / "assets" / "steps-shell.html"
ACTIONS = {"click", "hover", "type", "look", "none"}
CURSOR_SVG = ('<svg viewBox="0 0 24 30" aria-hidden="true"><path d="M2 2 L2 24 L8 18.6 L12.2 28 L16.2 26.2 '
              'L12.1 17 L20.5 17 Z" fill="#fff" stroke="#101828" stroke-width="1.7" stroke-linejoin="round"/></svg>')


def encode(path: Path, quality: int, max_w: int, crop=None):
    """이미지를 webp data URI 로. 원본 픽셀 크기(w,h)도 돌려준다(좌표 기준)."""
    raw = path.read_bytes()
    if Image is None:
        mime = "png" if path.suffix.lower() == ".png" else "jpeg"
        return f"data:image/{mime};base64," + base64.b64encode(raw).decode(), None
    im = Image.open(io.BytesIO(raw))
    if crop:  # 3형: 필요한 부분만 잘라 글자를 크게(좌표는 원본 픽셀 x,y,w,h)
        x, y, w, h = crop
        im = im.crop((x, y, min(x + w, im.width), min(y + h, im.height)))
    size = im.size
    if im.mode not in ("RGB", "RGBA"):
        im = im.convert("RGB")
    if im.width > max_w:
        im = im.resize((max_w, round(im.height * max_w / im.width)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "WEBP", quality=quality, method=6)
    return "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode(), size


def strip_tags(s):
    return re.sub(r"<[^>]+>", "", s or "")


def player(sid, sc, tag, who):
    title = html.escape(sc["title"])
    phone = sc["device"] == "phone"
    s0 = sc["steps"][0]
    ratio = f'{s0.get("w", 390)}/{s0.get("h", 844)}'
    chrome = "" if phone else '<div class="pl-chrome"><i></i><i></i><i></i><span class="pl-url"></span></div>'
    cursor = "" if phone else CURSOR_SVG
    steps = "".join(f"<li>{html.escape(strip_tags(st.get('caption')))}</li>" for st in sc["steps"])
    return (
        f'<section class="pl {sc["device"]}" data-scene="{sid}" id="scene-{sid}" aria-label="{title}">'
        f'<div class="pl-body"><div class="pl-stage"><div class="pl-frame">{chrome}'
        f'<div class="pl-screen" style="aspect-ratio:{ratio}" role="img" aria-label="{title} 화면 캡처">\n'
        f'<img class="pl-img" alt=""><img class="pl-img" alt=""><div class="pl-hl"></div><div class="pl-ripple"></div>'
        f'<div class="pl-cursor">{cursor}</div><div class="pl-chip"><small>입력</small><b></b></div></div></div></div>'
        f'<div class="pl-side"><div class="pl-meta"><span class="tag t-{tag}">{html.escape(who)}</span> <b>{title}</b></div>'
        f'<div class="pl-capwrap"><div class="pl-count"></div><div class="pl-cap"></div><div class="pl-note" hidden></div></div>\n'
        f'<div class="pl-bar"><i></i></div>\n'
        f'<div class="pl-ctrl"><button type="button" data-act="play" aria-label="재생">재생</button>'
        f'<button type="button" data-act="prev">이전</button><button type="button" data-act="next">다음</button>'
        f'<button type="button" data-act="first">처음부터</button><button type="button" data-act="speed">속도: 빠르게</button></div>\n'
        f'<ol class="pl-steps">{steps}</ol></div></div></section>'
    )


def fill_shots(root, body, a, errs, warns, cache):
    """<div class="shot"> 안 <img src="shots/..">를 webp 로 넣고, 크기에 맞춰 aspect-ratio 를 정하고,
    <span class="mark" data-px="x,y"> 의 픽셀 좌표를 % 로 바꾼다(2형 · 3형 같이 씀)."""
    def shot(m):
        open_tag, inner = m.group(1), m.group(2)
        inner_all = inner
        size = None
        origin = (0, 0)
        def img(mm):
            nonlocal size, origin
            src = mm.group(2)
            cm = re.search(r'data-crop="([^"]+)"', mm.group(0) + inner_all[mm.end():mm.end() + 200].split(">")[0])
            crop = tuple(int(float(v)) for v in cm.group(1).split(",")) if cm else None
            if src.startswith("data:") or src.startswith("http"):
                return mm.group(0)
            p = root / src
            if not p.exists():
                errs.append(f"이미지 없음 {src}"); return mm.group(0)
            key = (src, crop)
            if key not in cache:
                cache[key] = encode(p, a.quality, a.max_width, crop)
            uri, sz = cache[key]
            if size is None and crop:
                origin = crop[:2]
            size = size or sz
            return f'{mm.group(1)}{uri}{mm.group(3)}'
        inner = re.sub(r'(<img\b[^>]*?src=")([^"]+)(")', img, inner)
        if size:
            def mark(mk):
                x, y = (float(v) for v in mk.group(2).split(","))
                x, y = x - origin[0], y - origin[1]
                if not (0 <= x <= size[0] and 0 <= y <= size[1]):
                    warns.append(f"번호 표시 {mk.group(2)} 가 이미지({size[0]}x{size[1]}) 밖")
                pos = f"left:{x / size[0] * 100:.1f}%;top:{y / size[1] * 100:.1f}%;"
                rest = mk.group(1) + mk.group(3)
                if 'style="' in rest:
                    return rest.replace('style="', 'style="' + pos, 1)
                return rest.rstrip(">") + f' style="{pos}">'
            inner = re.sub(r'(<span\b[^>]*?)\sdata-px="([^"]+)"([^>]*>)', mark, inner)
            def box(bx):  # 3형 빨간 상자: data-box="x,y,w,h"(원본 픽셀)
                x, y, w, h = (float(v) for v in bx.group(2).split(","))
                x, y = x - origin[0], y - origin[1]
                pos = (f"left:{x / size[0] * 100:.1f}%;top:{y / size[1] * 100:.1f}%;"
                       f"width:{w / size[0] * 100:.1f}%;height:{h / size[1] * 100:.1f}%;")
                return bx.group(1) + f' style="{pos}"' + bx.group(3)
            inner = re.sub(r'(<span\b[^>]*?)\sdata-box="([^"]+)"([^>]*>)', box, inner)
            if "aspect-ratio" not in open_tag:
                if 'style="' in open_tag:
                    open_tag = open_tag.replace('style="', f'style="aspect-ratio:{size[0]}/{size[1]};', 1)
                else:
                    open_tag = open_tag[:-1] + f' style="aspect-ratio:{size[0]}/{size[1]}">'
        return open_tag + inner + "</div>"
    return re.sub(r'(<div class="shot\b[^>]*>)(.*?)</div>', shot, body, flags=re.S)


def build_slides(root, g, body, a, errs, warns, cache):
    """2형: 사진 넣기 + 장 수 · 「만든 방법」 장 검사."""
    body = fill_shots(root, body, a, errs, warns, cache)
    if body.count('class="step"') < 2:
        errs.append('슬라이드(<section class="step" data-title="…">)가 2장 미만')
    if g.get("audience") != "external" and 'data-title="만든 방법"' not in body:
        errs.append('내부용 문서에는 마지막 장 <section class="step" data-title="만든 방법"> 이 필요 (고객용이면 guide.json 에 "audience":"external")')
    return body


def build_steps(root, g, body, a, errs, warns, cache):
    """3형 한 장 단계 안내: 사진 넣기 + 카드 · 「만든 방법」 · 맨 위 3줄 · 지라 번호 검사."""
    body = fill_shots(root, body, a, errs, warns, cache)
    if len(re.findall(r'<section class="card\b', body)) < 2:
        errs.append('카드(<section class="card" data-title="짧은 이름">)가 2개 미만')
    if g.get("audience") != "external" and 'id="method"' not in body:
        errs.append('내부용 문서에는 마지막 카드 <section class="card" id="method" data-title="만든 방법" data-nonum> 이 필요 (고객용이면 "audience":"external")')
    if len(g.get("todo", [])) > 3:
        warns.append("「하실 일」이 3개를 넘음 — 3개 이내로 줄이기")
    for k in ("who", "when", "what"):
        if not g.get(k):
            warns.append(f"guide.json {k}(맨 위 3줄 중 하나)가 비어 있음")
    head = " ".join(str(g.get(k, "")) for k in ("title", "sub", "who", "when", "what"))
    if re.search(r"(DEV|CS|EHCQ)\d{0,2}-\d+", head):
        warns.append("맨 위에 지라 번호가 보임 — 「만든 방법」 카드로 옮기기")
    if re.search(r"<h2>[^<]{45,}</h2>", body):
        warns.append("카드 제목이 45자를 넘는 것이 있음 — 결론 한 줄로 줄이기")
    return body


def steps_head(g):
    three = "".join(f'<div><small>{lab}</small><b>{html.escape(g[k])}</b></div>'
                    for k, lab in (("who", "누가"), ("when", "언제"), ("what", "무엇을 하면 되나")) if g.get(k))
    todo = "".join(f"<li>{html.escape(x)}</li>" for x in g.get("todo", []))
    return ((f'<div class="three">{three}</div>' if three else ""),
            (f'<section class="todo"><h2>하실 일</h2><ol>{todo}</ol></section>' if todo else ""))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("-o", "--out")
    ap.add_argument("--quality", type=int, default=72)
    ap.add_argument("--max-width", type=int, default=None, help="기본 1440 · 3형은 1200(파일을 가볍게)")
    a = ap.parse_args()
    root = Path(a.dir)
    g = json.loads((root / "guide.json").read_text(encoding="utf-8"))
    if a.max_width is None:
        a.max_width = 1200 if g.get("type") == "steps" else 1440
    body = (root / "body.html").read_text(encoding="utf-8")
    scenes = g.get("scenes", {})
    errs, warns = [], []
    cache = {}
    kind = g.get("type", "manual")
    if kind != "steps" and not {"slides": SLIDES_SHELL}.get(kind, SHELL).exists():
        print('오류: 직원판은 3형(guide.json "type":"steps")만 들어 있습니다.'); sys.exit(1)
    slides = kind in ("slides", "steps")  # 장면 재생기 · 개요 탭 검사를 하지 않는 형태
    if kind == "slides":
        body = build_slides(root, g, body, a, errs, warns, cache)
    elif kind == "steps":
        body = build_steps(root, g, body, a, errs, warns, cache)
    for sid, sc in scenes.items():
        if sc.get("device") not in ("desktop", "phone"):
            errs.append(f"{sid}: device 는 desktop|phone")
        for k, st in enumerate(sc.get("steps", []), 1):
            tag = f"{sid}#{k}"
            if st.get("action") not in ACTIONS:
                errs.append(f"{tag}: action={st.get('action')}")
            if st.get("action") in ("click", "hover", "type") and (st.get("x") is None or st.get("y") is None):
                errs.append(f"{tag}: {st['action']} 인데 x,y 없음")
            if st.get("action") == "type" and not (st.get("text") and st.get("box")):
                errs.append(f"{tag}: type 은 text 와 box 가 필요")
            if not st.get("caption"):
                warns.append(f"{tag}: caption 비어 있음")
            img = st.get("img", "")
            if img.startswith("data:"):
                continue
            p = root / img
            if not p.exists():
                errs.append(f"{tag}: 이미지 없음 {img}"); continue
            if img not in cache:
                cache[img] = encode(p, a.quality, a.max_width)
            uri, size = cache[img]
            st["img"] = uri
            if size:
                st.setdefault("w", size[0]); st.setdefault("h", size[1])
                if (st["w"], st["h"]) != size:
                    warns.append(f"{tag}: w,h({st['w']}x{st['h']})가 실제 이미지({size[0]}x{size[1]})와 다름 — 좌표 기준 확인")
            b = st.get("box")
            if b and (b["x"] < 0 or b["y"] < 0 or b["x"] + b["w"] > st["w"] + 2 or b["y"] + b["h"] > st["h"] + 2):
                warns.append(f"{tag}: box 가 화면 밖으로 나감")

    used = []
    def sub_scene(m):
        attrs = dict(re.findall(r'(\w+)="([^"]*)"', m.group(1)))
        sid = attrs.get("id")
        if sid not in scenes:
            errs.append(f"본문의 장면 {sid} 이 guide.json 에 없음"); return m.group(0)
        used.append(sid)
        return player(sid, scenes[sid], attrs.get("tag", "staff"), attrs.get("who", ""))
    body = re.sub(r"<scene\s+([^>]*)>\s*</scene>", sub_scene, body)
    for sid in scenes:
        if sid not in used:
            warns.append(f"guide.json 장면 {sid} 이 본문에 놓이지 않음(재생기가 데이터 없이 남지 않도록 빼거나 배치)")

    if not slides and g.get("audience") != "external" and 'id="method"' not in body:
        errs.append('「만든 방법」 패널(<section class="panel" id="method" data-title="만든 방법">)이 없음 — 필수')
    if not slides and 'id="overview"' not in body:
        warns.append("개요 패널(id=overview)이 없음 — 첫 탭은 개요를 권장")

    for w in warns:
        print("주의:", w)
    if errs:
        for e in errs:
            print("오류:", e)
        sys.exit(1)

    shell = {"slides": SLIDES_SHELL, "steps": STEPS_SHELL}.get(kind, SHELL).read_text(encoding="utf-8")
    three, todo = steps_head(g)
    shell = (shell.replace("{{THREE}}", three).replace("{{TODO}}", todo)
                  .replace("{{AUDIENCE}}", " · 센터 · 고객용" if g.get("audience") == "external" else " · 내부용"))
    data = json.dumps(scenes, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    out = (shell.replace("{{TITLE}}", html.escape(g["title"]))
                .replace("{{DESCRIPTION}}", html.escape(g.get("description", ""), quote=True))
                .replace("{{DATE}}", g.get("date", ""))
                .replace("{{SUB}}", html.escape(g.get("sub", "")))
                .replace("{{SCENES}}", data)
                .replace("{{BODY}}", body))
    dst = Path(a.out) if a.out else root / f'{g["title"].replace(" ", "-")}.html'
    dst.write_text(out, encoding="utf-8")
    mb = dst.stat().st_size / 1e6
    print(f"완료: {dst}  ({mb:.1f}MB, 장면 {len(scenes)}개, 이미지 {len(cache)}장)")
    if mb > 15:
        print("주의: 15MB 초과 — --quality 를 낮추거나 --max-width 1200 으로 줄이기")


if __name__ == "__main__":
    main()
