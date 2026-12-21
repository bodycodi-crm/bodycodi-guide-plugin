"""사진 설계표(shots.json)대로 가이드용 사진을 만든다 — 자르기, 빨간 상자, 번호 동그라미, 가리기, 휴대폰 화면 나란히.

사용:  py -3 annotate.py <작업폴더>/shots.json
shots.json:
{
  "out": "images",                       # 작업폴더 기준 결과 폴더
  "items": [
    {"name": "1-1-메뉴", "src": "capture/a.jpg",
     "crop": [x0, y0, x1, y1],             # 원본 픽셀 기준(선택)
     "boxes": [[x, y, w, h], ...],         # 원본 픽셀 기준 빨간 상자
     "marks": [[x, y, "1"], ...],          # 원본 픽셀 기준 번호 동그라미(선택)
     "hide":  [[x, y, w, h], ...],         # 흐리게 가릴 곳(이름·번호 등, 선택)
     "width": 1400},                       # 결과 최대 폭(선택)
    {"name": "2-1-회원앱", "phones": [{"src": "...", "boxes": [...], "crop": [...]}, ...], "height": 720},
    {"name": "3-0-만들기-움직임", "gif": "capture/make.gif", "frames": [0, 2, 5], "width": 1000, "duration": 1600, "last": 3000}
  ]
}
src 는 작업폴더 기준 상대 경로 또는 절대 경로.
"captures" 칸(선택)은 이 스크립트가 쓰지 않는 기록용 — 원본 캡처를 어디서 무엇을 눌러 찍었는지 적어 두어 화면이 바뀌면 다시 찍는다.
"""
import json, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

spec_path = Path(sys.argv[1]); work = spec_path.parent
spec = json.loads(spec_path.read_text(encoding="utf-8"))
OUT = work / spec.get("out", "images"); OUT.mkdir(parents=True, exist_ok=True)
RED = (240, 68, 56)  # 키트 v2 #F04438


def font(size):
    for f in ("malgunbd.ttf", "AppleSDGothicNeo.ttc", "NotoSansKR-Bold.otf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            continue
    return ImageFont.load_default()


def load(p):
    p = Path(p)
    return Image.open(p if p.is_absolute() else work / p).convert("RGB")


def draw_one(it):
    """키트 v2(12-04) 표시: 가는 빨간 선(2px · 둥근 모서리 · 옅은 번짐) + 작은 번호(지름 20px · 흰 테두리).
    굵기는 글 화면 폭(960) 기준 — 넓은 캡처는 줄어 보이니 그만큼 키움(K). 2배로 그린 뒤 줄여서 매끄럽게."""
    im = load(it["src"])
    for x, y, w, h in it.get("hide", []):
        region = im.crop((x, y, x + w, y + h)).filter(ImageFilter.GaussianBlur(8))
        im.paste(region, (x, y))
    cw = (it["crop"][2] - it["crop"][0]) if it.get("crop") else im.width
    mw = it.get("width")
    if mw and cw > mw:
        cw = mw  # 줄여서 저장하면 줄어든 크기 기준
    K = max(1.0, cw / 960) * ((it["crop"][2] - it["crop"][0]) / cw if it.get("crop") else im.width / cw)
    S = 2  # 2배로 그림
    big = im.resize((im.width * S, im.height * S), Image.LANCZOS).convert("RGBA")
    glow = Image.new("RGBA", big.size, (0, 0, 0, 0)); g = ImageDraw.Draw(glow)
    d = ImageDraw.Draw(big)
    pad = it.get("pad", 4) * K
    for b in it.get("boxes", []):
        x, y, w, h = b[:4]
        box = [(x - pad) * S, (y - pad) * S, (x + w + pad) * S, (y + h + pad) * S]
        g.rounded_rectangle(box, radius=8 * K * S, outline=(240, 68, 56, 36), width=round(6 * K * S))
    big = Image.alpha_composite(big, glow); d = ImageDraw.Draw(big)
    for b in it.get("boxes", []):
        x, y, w, h = b[:4]
        box = [(x - pad) * S, (y - pad) * S, (x + w + pad) * S, (y + h + pad) * S]
        d.rounded_rectangle(box, radius=8 * K * S, outline=RED, width=max(2, round(2 * K * S)))
    r = 10 * K * S
    f = font(round(12 * K * S))
    for x, y, n in it.get("marks", []):
        cx, cy = x * S, y * S
        w2 = round(2 * K * S)
        d.ellipse([cx - r - w2, cy - r - w2, cx + r + w2, cy + r + w2], fill="white")
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=RED)
        d.text((cx, cy), str(n), font=f, fill="white", anchor="mm")
    im = big.convert("RGB").resize((im.width, im.height), Image.LANCZOS)
    if it.get("crop"):
        im = im.crop(tuple(it["crop"]))
    if mw and im.width > mw:
        im = im.resize((mw, round(im.height * mw / im.width)), Image.LANCZOS)
    return im


def phones(it):
    H = it.get("height", 720); gap = 28; badge = 44
    shots = [draw_one(p) for p in it["phones"]]
    shots = [s.resize((round(s.width * H / s.height), H), Image.LANCZOS) for s in shots]
    W = sum(s.width for s in shots) + gap * (len(shots) + 1)
    canvas = Image.new("RGB", (W, H + badge + gap * 2), "white")
    d = ImageDraw.Draw(canvas); f = font(26); x = gap
    for n, s in enumerate(shots, 1):
        cx = x + s.width // 2
        d.ellipse([cx - 18, gap - 6, cx + 18, gap + 30], fill=RED)
        d.text((cx, gap + 12), str(n), font=f, fill="white", anchor="mm")
        canvas.paste(s, (x, gap + badge))
        d.rounded_rectangle([x - 1, gap + badge - 1, x + s.width, gap + badge + H], radius=14, outline=(220, 224, 230), width=2)
        x += s.width + gap
    return canvas


def gif(it):
    """움직이는 그림: 고른 장면만, 같은 크기로 줄여서, 장면마다 머무는 시간 지정."""
    from PIL import ImageSequence
    src = Path(it["gif"]); src = src if src.is_absolute() else work / src
    frames = [f.convert("RGB") for f in ImageSequence.Iterator(Image.open(src))]
    # steps: [{"frame": k, "crop": [...], "caption": "…"}] — 장면마다 자르기·설명 띠. 없으면 frames + 공통 crop.
    steps = it.get("steps") or [{"frame": k, "crop": it.get("crop")} for k in (it.get("frames") or range(len(frames)))]
    W = it.get("width", 1000); bar = 64 if any(s.get("caption") for s in steps) else 0
    shots = []
    for s in steps:
        f = frames[s["frame"]]
        if s.get("crop"):
            f = f.crop(tuple(s["crop"]))
        f = f.resize((W, round(f.height * W / f.width)), Image.LANCZOS)
        shots.append((f, s.get("caption", "")))
    H = max(f.height for f, _ in shots)
    fnt = font(30)
    out = []
    for n, (f, cap) in enumerate(shots, 1):
        canvas = Image.new("RGB", (W, H + bar), "white")
        canvas.paste(f, (0, bar + (H - f.height) // 2))
        if bar:
            d = ImageDraw.Draw(canvas)
            d.rectangle([0, 0, W, bar], fill=(28, 36, 48))
            d.text((24, bar // 2), cap, font=fnt, fill="white", anchor="lm")
            d.text((W - 24, bar // 2), f"{n}/{len(shots)}", font=font(22), fill=(170, 180, 195), anchor="rm")
        out.append(canvas.quantize(colors=160, method=Image.Quantize.MEDIANCUT))
    dur = [it.get("duration", 1600)] * len(out)
    if it.get("last"):
        dur[-1] = it["last"]
    out[0].save(OUT / f"{it['name']}.gif", save_all=True, append_images=out[1:], duration=dur, loop=0, optimize=True)


for it in spec["items"]:
    if "gif" in it:
        gif(it); continue
    im = phones(it) if "phones" in it else draw_one(it)
    im.save(OUT / f"{it['name']}.png", optimize=True)
sys.stdout.reconfigure(encoding="utf-8")
print(f"완료: {len(spec['items'])}장 → {OUT}")
