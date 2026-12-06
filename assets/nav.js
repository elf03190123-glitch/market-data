/* 시장 통계 공용 상단 메뉴 — 모든 페이지의 <body> 바로 뒤에서 불러온다.
   보드를 추가·이름 변경할 때는 아래 BOARDS만 고친다. */
(function () {
  var BOARDS = [
    { p: '',          t: '전체 보기' },
    { p: 'outbound/', t: '한국인 아웃바운드' },
    { p: 'airline/',  t: '항공사별 여객' },
    { p: 'routes/',   t: '공항별 노선' },
    { p: 'region/',   t: '국가·도시별' },
    { p: 'fuel/',     t: '유류할증료' }
  ];
  var me = document.currentScript;
  if (!me || !document.body) return;
  var base = me.src.replace(/assets\/nav\.js(\?.*)?$/, '');
  var here = location.href.split('#')[0].split('?')[0].replace(/index\.html$/, '');
  var rel = here.indexOf(base) === 0 ? here.slice(base.length) : '';
  var cur = rel ? rel.split('/')[0] + '/' : '';

  var css =
    '.mdnav{all:initial;display:block;background:#11233A;border-bottom:1px solid #22364C;' +
    'font-family:"IBM Plex Sans KR",-apple-system,BlinkMacSystemFont,"Segoe UI","Apple SD Gothic Neo","Malgun Gothic",sans-serif;}' +
    '.mdnav .mdnav-in{max-width:1120px;margin:0 auto;padding:9px 24px;display:flex;align-items:center;gap:14px;box-sizing:border-box}' +
    '.mdnav .mdnav-brand{flex:none;font-size:11px;font-weight:600;letter-spacing:.14em;text-transform:uppercase;color:#9FB3C8;white-space:nowrap}' +
    '.mdnav .mdnav-list{display:flex;gap:6px;overflow-x:auto;-webkit-overflow-scrolling:touch;scrollbar-width:none;margin:0;padding:0}' +
    '.mdnav .mdnav-list::-webkit-scrollbar{display:none}' +
    '.mdnav a.mdnav-b{all:unset;box-sizing:border-box;flex:none;cursor:pointer;display:inline-block;padding:6px 13px;border-radius:999px;' +
    'font-size:13.5px;line-height:1.4;font-weight:500;color:#DCE6F0;border:1px solid #33506E;white-space:nowrap;font-family:inherit}' +
    '.mdnav a.mdnav-b:hover{background:#1C3550;color:#fff}' +
    '.mdnav a.mdnav-b:focus-visible{outline:2px solid #6FAEE8;outline-offset:2px}' +
    '.mdnav a.mdnav-b[aria-current="page"]{background:#fff;color:#11233A;border-color:#fff;font-weight:700}' +
    '@media (prefers-color-scheme:dark){:root:not([data-theme="light"]) .mdnav{background:#0A131C;border-bottom-color:#22313F}}' +
    ':root[data-theme="dark"] .mdnav{background:#0A131C;border-bottom-color:#22313F}' +
    '@media (max-width:640px){.mdnav .mdnav-in{padding:8px 16px}.mdnav .mdnav-brand{display:none}}' +
    '@media print{.mdnav{display:none}}';
  var style = document.createElement('style');
  style.textContent = css;
  document.head.appendChild(style);

  var bar = document.createElement('div');
  bar.className = 'mdnav';
  bar.setAttribute('role', 'navigation');
  bar.setAttribute('aria-label', '시장 통계 대시보드 이동');
  var html = '<div class="mdnav-in"><span class="mdnav-brand">AVIAREPS Korea · Market Data</span><div class="mdnav-list">';
  BOARDS.forEach(function (b) {
    html += '<a class="mdnav-b" href="' + base + b.p + '"' + (b.p === cur ? ' aria-current="page"' : '') + '>' + b.t + '</a>';
  });
  bar.innerHTML = html + '</div></div>';
  document.body.insertBefore(bar, document.body.firstChild);
  var on = bar.querySelector('[aria-current="page"]');
  var list = bar.querySelector('.mdnav-list');
  if (on && list.scrollWidth > list.clientWidth) {
    list.scrollLeft = Math.max(0, on.offsetLeft - list.offsetLeft - (list.clientWidth - on.offsetWidth) / 2);
  }
})();
