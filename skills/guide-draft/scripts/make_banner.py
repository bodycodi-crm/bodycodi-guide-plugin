"""가이드 새 기능 카드 이미지 3안을 만든다 — 기본 1350x1080(5:4 가로로 긴 모양 · 12-16 운영팀 피드백: 휴대폰에서 글씨가 작아 안 보임). 옛 2000x1000 은 banner.json 에 "format": "wide"

(옛 설명) 가이드 맨 위 메인 배너(2000x1000) — banner.json 문구 + 화면 사진 → banner/banner-A·B·C.html + .png

banner.json (작업폴더):
{
  "chip": "올인원 키오스크 QR 결제",            # NEW 옆 이름표
  "title": ["키오스크에서 고르고,", "[[휴대폰으로 바로]] 결제"],   # [[ ]] = 노란 강조
  "sub": ["첫 줄", "**굵게** 쓸 줄", "셋째 줄"],                 # ** ** = 굵게
  "steps": ["이용권 고르기", "QR 찍기", "휴대폰으로 결제"],
  "screens": ["source/a.png", "source/b.png"],   # 세로 화면 1~2장(앞 = 마지막), 휴대폰·키오스크 틀에 넣음
  "wide": "source/crm.png", "wide_crop": [x0,y0,x1,y1],   # (선택) CRM 같은 가로 화면 — B 안 브라우저 틀(원본 픽셀로 자르기)
  "card": {"small": "작은 글", "strong": "굵은 글 [[강조]]"},  # (선택) C 안 떠 있는 카드
  "frame": "phone" | "kiosk" | "browser",        # 세로 화면 틀 모양(browser = PC 화면만 있는 기능, screens 를 브라우저 창 1~3장으로)
  "toast": {"from": "바디코디 · 방금", "text": "리뷰 인증 완료! [[100P 적립]]"},
  "mosaic": [[이미지번호, x, y, w, h], ...]      # (선택) QR·이름 등 모자이크(원본 픽셀)
}
안: A 참고형(파랑 그라데이션 · 노랑 강조 · 세로 화면 2장 겹침 + 알림 카드) · B 밝은 형(연한 바탕 · 파랑 강조 · 브라우저 틀 + 세로 화면) · C 진한 형(남색 · 민트 강조 · 세로 화면 크게 + 떠 있는 카드)
파랑 · 노랑은 정해진 규칙이 아니다(사용자 11-02) — 안마다 색도 다르게.
"""
import json, re, sys, subprocess, base64, io, tempfile, shutil
from pathlib import Path
from PIL import Image

work = Path(sys.argv[1]); spec = json.load(open(work / "banner.json", encoding="utf-8"))
CARD = spec.get("format", "card") != "wide"   # 기본 = 새 기능 카드 1350x1080

# 새 기능 카드 규칙(12-16 운영팀 피드백): 보조 문구는 2줄 안 · 한 줄 24자 안(휴대폰에서도 읽히게 글씨를 키우는 대신 글을 줄인다)
if CARD:
    if len(spec["sub"]) > 2:
        sys.exit("카드 보조 문구(sub)는 2줄 안이에요. 지금 %d줄 → 핵심 2줄로 줄여 주세요." % len(spec["sub"]))
    longs = [s for s in spec["sub"] if len(re.sub(r"\*\*|\[\[|\]\]", "", s)) > 24]
    if longs:
        sys.exit("카드 보조 문구는 한 줄 24자 안이에요: " + " / ".join(longs))

# 촬영 센터 숫자 막기(대표님 11-06 수락): 「2명 찾았어요」처럼 테스트 센터 결과 수가 배너 문구에 들어가면
# 고객 센터마다 다른 숫자를 약속하는 셈 → 「명 · 건 · 개 · 곳」 숫자는 멈춘다.
# 정책으로 정해진 숫자(예: 100P 적립 · 3일 안)는 그대로 두고, 꼭 써야 하면 banner.json 에 "numbers_ok": true.
def _texts(v):
    if isinstance(v, str): yield v
    elif isinstance(v, list):
        for x in v: yield from _texts(x)
    elif isinstance(v, dict):
        for x in v.values(): yield from _texts(x)
if not spec.get("numbers_ok"):
    hits = [t for k in ("chip", "title", "sub", "steps", "toast", "card") for t in _texts(spec.get(k))
            if re.search(r"\d[\d,]*\s*(명|건|개|곳)", t)]
    if hits:
        sys.exit("배너 문구에 촬영 센터 숫자로 보이는 말이 있어요(고객마다 달라짐): " + " / ".join(hits)
                 + "\n→ 숫자를 빼거나, 정해진 숫자면 banner.json 에 \"numbers_ok\": true")
out = work / "banner"; out.mkdir(exist_ok=True)
CHROME = next((c for c in (r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                           r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
                           r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                           "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
               if Path(c).exists()), "chrome")  # 크롬이 없으면 엣지

def img_uri(rel, idx=None, crop=None):
    im = Image.open(work / rel).convert("RGB")
    if crop: im = im.crop(tuple(crop))
    for m in spec.get("mosaic", []):
        if idx is not None and m[0] == idx:
            _, x, y, w, h = m
            box = im.crop((x, y, x + w, y + h)); sw, sh = max(1, w // 18), max(1, h // 18)
            im.paste(box.resize((sw, sh), Image.BILINEAR).resize((w, h), Image.NEAREST), (x, y))
    if im.width > 1400: im = im.resize((1400, int(im.height * 1400 / im.width)), Image.LANCZOS)
    b = io.BytesIO(); im.save(b, "JPEG", quality=92)
    return "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()

def fmt(t):
    t = re.sub(r"\[\[(.+?)\]\]", r'<em>\1</em>', t)
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)

screens = [img_uri(p, i, spec.get("screens_crop")) for i, p in enumerate(spec["screens"])]
wide = img_uri(spec["wide"], 99, spec.get("wide_crop")) if spec.get("wide") else None
card = spec.get("card") or {"small": spec["steps"][-1], "strong": spec["chip"]}
kiosk = spec.get("frame") == "kiosk"
toast = spec.get("toast")


THEMES = {
 "A": ":root{--bg:radial-gradient(1200px 800px at 85% 10%,rgba(120,160,255,.55),transparent 60%),linear-gradient(120deg,#2742E6 0%,#3A5CF0 55%,#5E8BF8 100%);--fg:#FFFFFF;--fg2:rgba(255,255,255,.92);--hl:#FFD23F;--hlink:#191F28;--line:rgba(255,255,255,.28);--chip:rgba(255,255,255,.12);--ringc:rgba(255,255,255,.08);--tst:#2742E6}",
 "B": ":root{--bg:radial-gradient(1100px 760px at 88% 20%,#DCE7FF,transparent 65%),linear-gradient(120deg,#F7F9FC 0%,#EEF3FF 100%);--fg:#191F28;--fg2:#4E5968;--hl:#004FEC;--hlink:#FFFFFF;--line:#D5DEEE;--chip:#FFFFFF;--ringc:rgba(0,79,236,.07);--tst:#004FEC}",
 "C": ":root{--bg:radial-gradient(1100px 760px at 85% 15%,rgba(0,200,170,.22),transparent 60%),linear-gradient(120deg,#0E1630 0%,#142251 100%);--fg:#FFFFFF;--fg2:rgba(255,255,255,.80);--hl:#3DDBB8;--hlink:#0E1630;--line:rgba(255,255,255,.18);--chip:rgba(255,255,255,.06);--ringc:rgba(61,219,184,.10);--tst:#004FEC}",
}
CARD_CSS = """
html,body{width:1350px;height:1080px}
.ring{display:none}
.left{left:72px;top:72px;width:1206px}
.logo{font-size:48px}
.pill{font-size:36px}.pill i{font-size:32px}
h1{margin-top:44px;font-size:112px;line-height:1.12;letter-spacing:-3.5px}
.sub{margin-top:30px;font-size:50px;line-height:1.4}
.steps{display:none}
.toast strong{font-size:44px}.toast small{font-size:30px}
.card strong{font-size:44px}.card small{font-size:30px}
"""
CSS = """
@import url('https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/static/pretendard.css');
:root{--ink:#191F28;--sub:#4E5968}
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:2000px;height:1000px;overflow:hidden}
body{font-family:Pretendard,'Noto Sans KR','Malgun Gothic',sans-serif;color:var(--fg);background:var(--bg);position:relative}
.ring{position:absolute;border:2px solid var(--ringc);border-radius:50%}
.left{position:absolute;left:130px;top:128px;width:1050px;z-index:5}
.brand{display:flex;align-items:center;gap:32px}
.logo{font-size:52px;font-weight:700;letter-spacing:-1px;color:var(--fg)}
.bar{width:2px;height:44px;background:var(--line)}
.pill{display:flex;align-items:center;gap:16px;padding:10px 28px 10px 12px;border:2px solid var(--line);border-radius:999px;background:var(--chip);font-size:32px;font-weight:700}
.pill i{font-style:normal;background:var(--hl);color:var(--hlink);border-radius:999px;padding:6px 18px;font-size:28px;font-weight:800}
h1{margin-top:52px;font-size:104px;line-height:1.14;font-weight:800;letter-spacing:-3px}
h1 em{font-style:normal;color:var(--hl)}
.toast em{font-style:normal;color:var(--tst)}
.sub{margin-top:40px;font-size:36px;line-height:1.58;font-weight:500;color:var(--fg2);letter-spacing:-.5px}
.sub b{font-weight:800;color:var(--fg)}
.steps{position:absolute;left:130px;bottom:128px;display:flex;gap:20px;z-index:5}
.step{display:flex;align-items:center;gap:20px;padding:22px 32px 22px 26px;border:2px solid var(--line);border-radius:20px;background:var(--chip);font-size:34px;font-weight:700;letter-spacing:-.5px}
.step span{width:46px;height:46px;border-radius:50%;background:var(--hl);color:var(--hlink);display:flex;align-items:center;justify-content:center;font-size:28px;font-weight:800}
.dev{position:absolute;background:#0B0D12;padding:14px;border-radius:64px;box-shadow:0 40px 90px rgba(10,20,80,.45)}
.dev .scr{width:100%;height:100%;border-radius:52px;overflow:hidden;background:#fff}
.dev .scr img{width:100%;display:block}
.dev.kiosk{border-radius:36px;padding:16px}.dev.kiosk .scr{border-radius:22px}
.notch{position:absolute;top:30px;left:50%;transform:translateX(-50%);width:150px;height:40px;background:#0B0D12;border-radius:20px;z-index:2}
.toast{position:absolute;display:flex;align-items:center;gap:28px;padding:30px 44px 30px 30px;background:#fff;border-radius:34px;box-shadow:0 30px 70px rgba(10,20,80,.35);z-index:6;color:var(--ink)}
.toast .ic{width:74px;height:74px;border-radius:20px;background:#004FEC;color:#fff;font-size:15px;font-weight:700;display:flex;align-items:center;justify-content:center}
.toast small{display:block;font-size:26px;color:var(--sub);font-weight:500;margin-bottom:6px}
.toast strong{font-size:36px;font-weight:800;letter-spacing:-.5px}
.win{position:absolute;background:#fff;border-radius:22px;overflow:hidden;box-shadow:0 40px 90px rgba(10,20,80,.45)}
.win .tb{height:46px;background:#EEF1F6;display:flex;align-items:center;gap:10px;padding-left:20px}
.win .tb i{width:14px;height:14px;border-radius:50%;background:#C9CFD8}
.win img{width:100%;display:block}
.card{position:absolute;background:#fff;border-radius:26px;box-shadow:0 30px 70px rgba(10,20,80,.35);color:var(--ink);padding:28px 34px;z-index:6}
.card small{display:block;font-size:24px;color:var(--sub);margin-bottom:8px}
.card strong{font-size:34px;font-weight:800}
.card em{font-style:normal;color:#004FEC}
"""

def device(src, x, y, w, h, rot=0, z=3, kio=kiosk):
    notch = '' if kio else '<div class="notch"></div>'
    return (f'<div class="dev{" kiosk" if kio else ""}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;'
            f'transform:rotate({rot}deg);z-index:{z}">{notch}<div class="scr"><img src="{src}"></div></div>')

def toast_html(x, y):
    if not toast: return ''
    return (f'<div class="toast" style="left:{x}px;top:{y}px"><div class="ic">bodycodi</div><div>'
            f'<small>{toast.get("from","바디코디 · 방금")}</small><strong>{fmt(toast["text"])}</strong></div></div>')

left = (f'<div class="left"><div class="brand"><div class="logo">bodycodi</div><div class="bar"></div>'
        f'<div class="pill"><i>NEW</i>{spec["chip"]}</div></div>'
        f'<h1>{"<br>".join(fmt(t) for t in spec["title"])}</h1>'
        f'<div class="sub">{"<br>".join(fmt(t) for t in spec["sub"])}</div></div>'
        f'<div class="steps">' + "".join(f'<div class="step"><span>{i+1}</span>{s}</div>' for i, s in enumerate(spec["steps"])) + '</div>')
rings = '<div class="ring" style="left:1050px;top:-500px;width:1700px;height:1700px"></div><div class="ring" style="left:1300px;top:-250px;width:1200px;height:1200px"></div>'

W, H = (560, 1000) if kiosk else (520, 1060)
CW, CH = (560, 1000) if kiosk else (470, 960)   # 카드: 화면 아래쪽이 카드 밖으로 잘려 나가 보이게
front = screens[-1]; back = screens[0] if len(screens) > 1 else None
variants = {
  "A": (device(back, 1290, 120, W, H, -6, 2) if back else '') + device(front, 1500, 190, W, H, 0, 3) + toast_html(1210, 740),
  "B": ((f'<div class="win" style="left:1180px;top:170px;width:900px;z-index:2"><div class="tb"><i></i><i></i><i></i></div><img src="{wide}"></div>' if wide else '')
        + device(front, 1560, 300, int(W*.78), int(H*.78), 0, 3) + toast_html(1150, 790)),
  "C": (device(front, 1420, 110, int(W*1.05), int(H*1.05), 0, 3)
        + (f'<div class="card" style="left:1170px;top:470px"><small>{card["small"]}</small><strong>{fmt(card["strong"])}</strong></div>')
        + toast_html(1220, 760)),
}
if CARD:
    front = screens[-1]; back = screens[0] if len(screens) > 1 else None
    variants = {
      "A": (device(back, 580, 680, CW, CH, -6, 2) if back else '') + device(front, 800, 720, CW, CH, 0, 3) + toast_html(72, 820),
      "B": ((f'<div class="win" style="left:72px;top:620px;width:760px;z-index:2"><div class="tb"><i></i><i></i><i></i></div><img src="{wide}"></div>' if wide else '')
            + device(front, 880, 700, int(CW*.82), int(CH*.82), 0, 3) + toast_html(72, 860)),
      "C": device(front, 820, 680, CW, CH, 0, 3)
           + (f'<div class="card" style="left:72px;top:640px"><small>{card["small"]}</small><strong>{fmt(card["strong"])}</strong></div>')
           + toast_html(72, 860),
    }
if spec.get("frame") == "browser":
    # PC 화면만 있는 기능(CRM 화면): 휴대폰 대신 브라우저 창. screens = 가로 화면 1~3장(뒤→앞)
    def win(src, x, y, w, z, rot=0):
        return (f'<div class="win" style="left:{x}px;top:{y}px;width:{w}px;z-index:{z};transform:rotate({rot}deg)">'
                f'<div class="tb"><i></i><i></i><i></i></div><img src="{src}"></div>')
    s0 = screens[0]; s1 = screens[1] if len(screens) > 1 else screens[0]; s2 = screens[2] if len(screens) > 2 else s1
    if CARD:
        variants = {
          "A": win(s0, 60, 600, 700, 2, -3) + win(s1, 520, 640, 760, 3) + toast_html(72, 880),
          "B": win(s1, 60, 600, 760, 2) + win(s2, 640, 700, 640, 3) + toast_html(72, 900),
          "C": win(s2, 380, 600, 900, 3)
               + (f'<div class="card" style="left:72px;top:700px"><small>{card["small"]}</small><strong>{fmt(card["strong"])}</strong></div>')
               + toast_html(72, 900),
        }
    else: variants = {
      "A": win(s0, 1230, 110, 900, 2, -3) + win(s1, 1330, 330, 860, 3) + toast_html(1200, 780),
      "B": win(s1, 1200, 170, 960, 2) + win(s2, 1560, 520, 620, 3) + toast_html(1240, 800),
      "C": win(s2, 1280, 150, 900, 3)
           + (f'<div class="card" style="left:1190px;top:560px"><small>{card["small"]}</small><strong>{fmt(card["strong"])}</strong></div>')
           + toast_html(1260, 790),
    }

for k, body in variants.items():
    html = f'<!doctype html><html lang="ko"><head><meta charset="utf-8"><style>{THEMES[k]}{CSS}{CARD_CSS if CARD else ''}</style></head><body>{rings}{left}{body}</body></html>'
    p = out / f"banner-{k}.html"; p.write_text(html, encoding="utf-8")
    png = out / f"banner-{k}.png"
    # 크롬은 한글 경로에 사진을 못 쓴다(2026-11-02) — 영문 임시 폴더에서 찍고 옮긴다
    tmp = Path(tempfile.mkdtemp()); th = tmp / "b.html"; th.write_text(html, encoding="utf-8")
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1",
                    "--window-size=1350,1080" if CARD else "--window-size=2000,1000", "--virtual-time-budget=4000", f"--screenshot={tmp / 'b.png'}", th.as_uri()],
                   check=True, capture_output=True)
    shutil.copy(tmp / "b.png", png); shutil.rmtree(tmp, ignore_errors=True)
    print("만듦", png.name)
