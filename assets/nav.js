/* 시장 통계 공용 상단 메뉴 — 모든 페이지의 <body> 바로 뒤에서 불러온다.
   보드를 추가·이름 변경할 때는 아래 BOARDS만 고친다. */
(function () {
  var BOARDS = [
    { p: '',          t: '전체 보기' },
    { p: 'outbound/', t: '한국인 아웃바운드' },
    { p: 'airline/',  t: '항공사별 여객' },
    { p: 'routes/',   t: '공항별 노선' },
    { p: 'region/',   t: '국가·도시별' },
    { p: 'fuel/',     t: '유류할증료' },
    { p: 'fx/',       t: '환율' }
  ];
  /* 글자 크기: 페이지별 기본 배율 × 알약 단추 배율. 페이지들이 글자 크기를 px로 정해 두어 페이지 전체 배율(zoom)로 조절한다.
     기준은 한국인 아웃바운드 보드(2026-12-08 EJ: "아웃바운드가 가장 보기 좋다") — 본문(표·설명) 글자가 화면에서 약 14.4px(12.5px × 1.15)가 되도록
     각 보드 본문 글자(11.5~14.5px 구간의 글자 수 가중 평균)를 재서 맞췄다. 새 보드도 같은 방법으로 재서 넣는다.
     고른 값은 모든 보드에 같이 적용(브라우저에 기억). */
  var BASE = { '': 1.06, 'outbound/': 1.15, 'airline/': 1.15, 'routes/': 1.12, 'region/': 1.11, 'fuel/': 1.12, 'fx/': 1.13 };
  var NAV_BASE = 1.15; /* 상단 메뉴는 어느 보드에서나 같은 크기(아웃바운드 기준) — 페이지 배율을 되돌려 맞춘다 */
  var FS = [{ k: 'm', z: 1, n: '보통' }, { k: 'l', z: 1.15, n: '크게' }, { k: 'xl', z: 1.3, n: '아주 크게' }];
  var me = document.currentScript;
  if (!me || !document.body) return;
  var base = me.src.replace(/assets\/nav\.js(\?.*)?$/, '');
  var here = location.href.split('#')[0].split('?')[0].replace(/index\.html$/, '');
  var rel = here.indexOf(base) === 0 ? here.slice(base.length) : '';
  var cur = rel ? rel.split('/')[0] + '/' : '';
  var fsKey = 'm';
  try { fsKey = localStorage.getItem('mdFs') || 'm'; } catch (e) {}
  function fsZoom(k) { var f = FS.filter(function (x) { return x.k === k; })[0] || FS[0]; return (BASE[cur] || 1) * f.z; }
  function applyFs(k) {
    fsKey = k;
    document.documentElement.style.zoom = String(Math.round(fsZoom(k) * 1000) / 1000);
    try { localStorage.setItem('mdFs', k); } catch (e) {}
    var bs = document.querySelectorAll('.mdnav-fs button');
    for (var i = 0; i < bs.length; i++) bs[i].setAttribute('aria-pressed', String(bs[i].getAttribute('data-fs') === k));
    try { window.dispatchEvent(new Event('resize')); } catch (e) {}
  }
  document.documentElement.style.zoom = String(Math.round(fsZoom(fsKey) * 1000) / 1000);

  var css =
    '.mdnav{all:initial;display:block;background:#11233A;border-bottom:1px solid #22364C;' +
    'font-family:"IBM Plex Sans KR",-apple-system,BlinkMacSystemFont,"Segoe UI","Apple SD Gothic Neo","Malgun Gothic",sans-serif;}' +
    '.mdnav .mdnav-in{max-width:1120px;margin:0 auto;padding:9px 24px;display:flex;align-items:center;gap:14px;box-sizing:border-box}' +
    '.mdnav .mdnav-brand{flex:none;font-size:11px;font-weight:600;letter-spacing:.14em;text-transform:uppercase;color:#9FB3C8;white-space:nowrap}' +
    '.mdnav .mdnav-list{display:flex;gap:6px;min-width:0;flex:0 1 auto;overflow-x:auto;-webkit-overflow-scrolling:touch;scrollbar-width:none;margin:0;padding:0}' +
    '.mdnav .mdnav-list::-webkit-scrollbar{display:none}' +
    '.mdnav a.mdnav-b{all:unset;box-sizing:border-box;flex:none;cursor:pointer;display:inline-block;padding:6px 13px;border-radius:999px;' +
    'font-size:13.5px;line-height:1.4;font-weight:500;color:#DCE6F0;border:1px solid #33506E;white-space:nowrap;font-family:inherit}' +
    '.mdnav a.mdnav-b:hover{background:#1C3550;color:#fff}' +
    '.mdnav a.mdnav-b:focus-visible{outline:2px solid #6FAEE8;outline-offset:2px}' +
    '.mdnav a.mdnav-b[aria-current="page"]{background:#fff;color:#11233A;border-color:#fff;font-weight:700}' +
    '@media (prefers-color-scheme:dark){:root:not([data-theme="light"]) .mdnav{background:#0A131C;border-bottom-color:#22313F}}' +
    ':root[data-theme="dark"] .mdnav{background:#0A131C;border-bottom-color:#22313F}' +
    '.mdnav .mdnav-fs{flex:none;margin-left:auto;display:inline-flex;gap:3px;padding:3px;border:1px solid #33506E;border-radius:999px}' +
    '.mdnav .mdnav-fs button{all:unset;box-sizing:border-box;cursor:pointer;width:30px;height:26px;border-radius:999px;display:inline-flex;align-items:center;justify-content:center;color:#DCE6F0;font-family:inherit;font-weight:700;line-height:1}' +
    '.mdnav .mdnav-fs button:hover{background:#1C3550;color:#fff}' +
    '.mdnav .mdnav-fs button:focus-visible{outline:2px solid #6FAEE8;outline-offset:1px}' +
    '.mdnav .mdnav-fs button[aria-pressed="true"]{background:#fff;color:#11233A}' +
    '@media (max-width:640px){.mdnav .mdnav-in{padding:8px 16px}.mdnav .mdnav-brand{display:none}.mdnav .mdnav-fs button{width:26px}}' +
    '@media print{.mdnav{display:none}}';
  var style = document.createElement('style');
  style.textContent = css;
  document.head.appendChild(style);

  var bar = document.createElement('div');
  bar.className = 'mdnav';
  bar.style.zoom = String(Math.round(NAV_BASE / (BASE[cur] || 1) * 1000) / 1000);
  bar.setAttribute('role', 'navigation');
  bar.setAttribute('aria-label', '시장 통계 대시보드 이동');
  var html = '<div class="mdnav-in"><span class="mdnav-brand">Market Data</span><div class="mdnav-list">';
  BOARDS.forEach(function (b) {
    html += '<a class="mdnav-b" href="' + base + b.p + '"' + (b.p === cur ? ' aria-current="page"' : '') + '>' + b.t + '</a>';
  });
  html += '</div><div class="mdnav-fs" role="group" aria-label="글자 크기">';
  FS.forEach(function (f, i) {
    html += '<button type="button" data-fs="' + f.k + '" aria-pressed="' + (f.k === fsKey) + '" title="글자 ' + f.n + '" aria-label="글자 ' + f.n + '" style="font-size:' + [12, 15, 18][i] + 'px">가</button>';
  });
  bar.innerHTML = html + '</div></div>';
  bar.querySelector('.mdnav-fs').addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('button[data-fs]');
    if (b) applyFs(b.getAttribute('data-fs'));
  });
  document.body.insertBefore(bar, document.body.firstChild);
  var on = bar.querySelector('[aria-current="page"]');
  var list = bar.querySelector('.mdnav-list');
  if (on && list.scrollWidth > list.clientWidth) {
    list.scrollLeft = Math.max(0, on.offsetLeft - list.offsetLeft - (list.clientWidth - on.offsetWidth) / 2);
  }
})();
