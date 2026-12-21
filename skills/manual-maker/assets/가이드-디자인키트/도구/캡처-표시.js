// 캡처 위 표시 그리기 (가이드 디자인 키트 v2 · 12-04)
// 가는 빨간 선(2px · 둥근 모서리 · 옅은 번짐) + 작은 번호(20px · 흰 테두리)를 캡처 위에 얹어 PNG 로 저장해요.
// 쓰는 법: node 캡처-표시.js <표시목록.json>
//   표시목록.json = [{ "src": "원본 캡처.png", "out": "저장할.png", "crop": [x1,y1,x2,y2],
//                     "boxes": [[x,y,w,h,"1"], ...] }]   (좌표는 원본 캡처 기준 · 번호는 상자 왼쪽 위에 붙어요)
//   "margin": 둘레 흰 여백(기본 12). "scale": 선 · 번호 배율(기본 = 캡처 폭 ÷ 960, 1 아래로는 안 내려감). 번호 자리를 바꾸려면 상자 다섯째 칸 뒤에 "tr"(오른쪽 위) 를 더해요.
// 필요한 것: playwright(창 없는 크롬). 사진은 2배 해상도로 저장돼요.
const fs = require('fs'), path = require('path');
let pw; try { pw = require('playwright'); } catch (e) { pw = require(process.env.PLAYWRIGHT_PATH || 'playwright'); }
const list = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const base = path.dirname(path.resolve(process.argv[2]));
const C = '#F04438';
(async () => {
  const b = await pw.chromium.launch({ channel: 'chrome' });
  const p = await b.newPage({ deviceScaleFactor: 2 });
  for (const it of list) {
    const [x1, y1, x2, y2] = it.crop, W = x2 - x1, H = y2 - y1, K = it.scale ?? Math.max(1, W / 960), M = Math.round((it.margin ?? 12) * K);  // K = 넓은 캡처는 글 화면(960)에서 줄어드니 선 · 번호를 그만큼 키움  // M = 번호가 잘리지 않게 둘레에 두는 흰 여백
    const img = 'data:image/png;base64,' + fs.readFileSync(path.resolve(base, it.src)).toString('base64');
    const marks = it.boxes.map(([x, y, w, h, n, pos]) => {
      const pad = 4 * K, L = x - x1 - pad, T = y - y1 - pad, BW = w + pad * 2, BH = h + pad * 2, R = 10 * K;
      const nx = pos === 'tr' ? L + BW - R : L - R, ny = T - R;
      return `<div style="position:absolute;left:${L}px;top:${T}px;width:${BW}px;height:${BH}px;border:${2 * K}px solid ${C};border-radius:${8 * K}px;box-shadow:0 0 0 ${4 * K}px rgba(240,68,56,.14)"></div>` +
        `<div style="position:absolute;left:${nx}px;top:${ny}px;width:${2 * R}px;height:${2 * R}px;border-radius:50%;background:${C};color:#fff;font:700 ${12 * K}px/${2 * R}px 'Pretendard Variable',Pretendard,'Malgun Gothic',sans-serif;text-align:center;box-shadow:0 0 0 ${2 * K}px #fff,0 1px 3px rgba(16,24,40,.25)">${n}</div>`;
    }).join('');
    await p.setViewportSize({ width: W + M * 2, height: H + M * 2 });
    await p.setContent(`<body style="margin:0;background:#fff"><div style="position:relative;margin:${M}px;width:${W}px;height:${H}px;background:url(${img}) -${x1}px -${y1}px no-repeat">${marks}</div></body>`);
    await p.screenshot({ path: path.resolve(base, it.out) });
    console.log('저장', it.out, (W + M * 2) + 'x' + (H + M * 2));
  }
  await b.close();
})();
