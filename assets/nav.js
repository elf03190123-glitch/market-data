/* 시장 데이터 공용 상단 메뉴 — 모든 페이지의 <body> 바로 뒤에서 불러온다.
   보드를 추가·이름 변경할 때는 아래 BOARDS만 고친다. */
(function () {
  var BOARDS = [
    { p: '',          t: '전체 보기' },
    { p: 'outbound/', t: '한국인 아웃바운드' },
    { p: 'inbound/',  t: '방한 외국인' },
    { p: 'region/',   t: '국가·도시별' },
    { p: 'airline/',  t: '항공사별 여객' },
    { p: 'routes/',   t: '공항별 노선' },
    { p: 'fuel/',     t: '유류할증료' },
    { p: 'fx/',       t: '환율' },
    { p: 'econ/',     t: '경제지표' }
  ];
  /* 글자 크기: 페이지별 기본 배율 × 알약 단추 배율. 페이지들이 글자 크기를 px로 정해 두어 페이지 전체 배율(zoom)로 조절한다.
     기준은 한국인 아웃바운드 보드(2026-12-08 EJ: "아웃바운드가 가장 보기 좋다") — 본문(표·설명) 글자가 화면에서 약 14.4px(12.5px × 1.15)가 되도록
     각 보드 본문 글자(11.5~14.5px 구간의 글자 수 가중 평균)를 재서 맞췄다. 새 보드도 같은 방법으로 재서 넣는다.
     고른 값은 모든 보드에 같이 적용(브라우저에 기억). */
  var BASE = { '': 1.06, 'outbound/': 1.15, 'airline/': 1.15, 'routes/': 1.12, 'region/': 1.11, 'fuel/': 1.12, 'fx/': 1.13, 'econ/': 1.13, 'inbound/': 1.15 };
  var NAV_BASE = 1.15; /* 상단 메뉴는 어느 보드에서나 같은 크기(아웃바운드 기준) — 페이지 배율을 되돌려 맞춘다 */
  var FS = [{ k: 'm', z: 1, n: '보통' }, { k: 'l', z: 1.15, n: '크게' }, { k: 'xl', z: 1.3, n: '아주 크게' }];
  /* 언어(2026-12-09 EJ): 한국어 원문 + Google 번역(영어·번체 중국어·간체 중국어). 고른 값은 localStorage mdLang, 모든 보드 공통.
     한국어일 때는 Google 스크립트를 아예 불러오지 않는다. 번역은 googtrans 쿠키(/ko/en 등)로 페이지를 열 때 적용된다. */
  var LANGS = [{ k: 'ko', t: '한', n: '한국어' }, { k: 'en', t: 'EN', n: 'English' }, { k: 'zh-TW', t: '繁', n: '繁體中文' }, { k: 'zh-CN', t: '简', n: '简体中文' }];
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

  /* ---- 언어 ---- */
  /* 기본 언어 = 영어(2026-12-11 EJ: "마켓데이터 기본 보기를 영문으로"). 알약을 눌러 고른 값만 남는다.
     이 변경 전에 저장된 'ko'(예전 기본값 시절)는 한 번 무시하고 영어로 연다 — mdLangV '2'가 있으면 새 기준에서 고른 값. */
  var DEF_LANG = 'en';
  var lang = DEF_LANG;
  try {
    var sv = localStorage.getItem('mdLang');
    if (sv && (sv !== 'ko' || localStorage.getItem('mdLangV') === '2')) lang = sv;
  } catch (e) {}
  if (!LANGS.some(function (l) { return l.k === lang; })) lang = DEF_LANG;
  /* 보드 화면이 직접 번역하는 글자(그래프 SVG·다시 그리는 탭)가 읽는 현재 언어(2026-12-16) — 바뀌면 'mdlang' 이벤트 */
  window.MD_LANG = lang;
  function setGt(v) {
    var paths = ['/', location.pathname.replace(/[^\/]*$/, ''), base.replace(/^https?:\/\/[^\/]+/, '')];
    paths.forEach(function (p) {
      if (v) document.cookie = 'googtrans=' + v + '; path=' + p + '; max-age=31536000; SameSite=Lax';
      else document.cookie = 'googtrans=; path=' + p + '; expires=Thu, 01 Jan 1970 00:00:00 GMT';
    });
  }
  function loadGt() {
    if (window.__mdGtLoaded) return;
    window.__mdGtLoaded = true;
    var box = document.createElement('div');
    box.id = 'md-gt';
    box.style.cssText = 'position:absolute;left:-9999px;top:0;width:1px;height:1px;overflow:hidden';
    document.body.appendChild(box);
    window.mdGtInit = function () {
      try { new google.translate.TranslateElement({ pageLanguage: 'ko', includedLanguages: 'en,zh-TW,zh-CN', autoDisplay: false }, 'md-gt'); } catch (e) {}
      /* 가끔 첫 번역 요청이 실패해 한국어가 그대로 남는다 → 제목에 한글이 남아 있으면 몇 번 다시 요청한다 */
      var tries = 0;
      (function retry() {
        setTimeout(function () {
          if (lang === 'ko') return;
          var h = document.querySelector('h1') || document.body;
          var combo = document.querySelector('#md-gt select.goog-te-combo');
          if (!/[가-힣]/.test(h.textContent || '')) return;
          tries++;
          if (combo) { combo.value = lang; combo.dispatchEvent(new Event('change')); }
          if (tries < 4) retry();
        }, 3000);
      })();
    };
    var sc = document.createElement('script');
    sc.src = 'https://translate.google.com/translate_a/element.js?cb=mdGtInit';
    sc.async = true;
    document.head.appendChild(sc);
  }
  function applyLang(k) {
    if (k === lang) return;
    try { localStorage.setItem('mdLang', k); localStorage.setItem('mdLangV', '2'); } catch (e) {}
    if (k === 'ko') { setGt(''); location.reload(); return; }
    setGt('/ko/' + k);
    var combo = document.querySelector('#md-gt select.goog-te-combo');
    if (combo) {  // 이미 번역 중이면 다시 불러오지 않고 바로 바꾼다
      lang = k; markLang(); zhFont(k);
      window.MD_LANG = k; try { window.dispatchEvent(new CustomEvent('mdlang', {detail: k})); } catch (e) {}
      locSvg();
      combo.value = k; combo.dispatchEvent(new Event('change'));
    } else location.reload();
  }
  /* 중국어 글꼴(2026-12-09 EJ: "중국어 폰트가 이상하다"): 보드 글꼴(IBM Plex Sans KR)에는 중국어 글자가 없어
     윈도우 기본 글꼴이 섞여 보인다 → 중국어일 때만 Noto Sans TC(번체)·SC(간체)를 불러와 본문 전체에 쓴다.
     숫자용 고정폭(IBM Plex Mono)을 쓰는 규칙은 찾아서 그대로 둔다. 그래프(SVG) 글자는 건드리지 않는다. */
  var ZH = { 'zh-TW': { c: 'md-zh-tw', f: 'Noto Sans TC', q: 'Noto+Sans+TC' }, 'zh-CN': { c: 'md-zh-cn', f: 'Noto Sans SC', q: 'Noto+Sans+SC' } };
  var monoSeen = {};
  function keepMono() {  // 처음 한 번 + 페이지가 다 열린 뒤(나중에 붙는 masthead.css 등) 한 번 더. 새로 찾은 규칙만 더한다
    var sels = [];
    for (var i = 0; i < document.styleSheets.length; i++) {
      var rules;
      try { rules = document.styleSheets[i].cssRules; } catch (e) { continue; }  // 다른 도메인(Google Fonts) 시트는 읽을 수 없다
      if (!rules) continue;
      for (var j = 0; j < rules.length; j++) {
        var r = rules[j];
        if (r.style && /Mono|monospace/i.test(r.style.fontFamily || '') && r.selectorText) {
          r.selectorText.split(',').forEach(function (x) {
            x = x.trim();
            if (x && !monoSeen[x] && !/::|^html|^:root|^body$|^svg/.test(x)) { monoSeen[x] = 1; sels.push(x); }
          });
        }
      }
    }
    if (!sels.length) return;
    var css = '';
    ['md-zh-tw', 'md-zh-cn'].forEach(function (c) {
      var f = c === 'md-zh-tw' ? '"Noto Sans TC"' : '"Noto Sans SC"';
      css += sels.map(function (x) { return 'html.' + c + ':root ' + x; }).join(',') +
        '{font-family:"IBM Plex Mono",ui-monospace,' + f + ',monospace!important}';
    });
    var st = document.createElement('style');
    st.textContent = css;
    document.head.appendChild(st);
  }
  function zhFont(k) {
    var de = document.documentElement;
    de.classList.remove('md-zh-tw', 'md-zh-cn');
    var z = ZH[k];
    if (!z) return;
    de.classList.add(z.c);
    if (!document.getElementById('md-font-' + z.c)) {
      var ln = document.createElement('link');
      ln.id = 'md-font-' + z.c;
      ln.rel = 'stylesheet';
      ln.href = 'https://fonts.googleapis.com/css2?family=' + z.q + ':wght@400;500;600;700&display=swap';
      document.head.appendChild(ln);
    }
    keepMono();
    if (document.readyState !== 'complete') window.addEventListener('load', keepMono);
  }
  function markLang() {
    var bs = document.querySelectorAll('.mdnav-lang button');
    for (var i = 0; i < bs.length; i++) bs[i].setAttribute('aria-pressed', String(bs[i].getAttribute('data-lang') === lang));
  }
  /* 그래프(SVG) 안 월 표시(2026-12-23 EJ: "그래프 안에 한글로 있는 월 표시를 해당 언어의 월로"):
     Google 번역은 SVG 글자를 번역하지 않는다 → 글자 전체가 「N월」 또는 「N–M월(누계·누적)」인 SVG 글자만 여기서 바꾼다.
     보드 코드는 그대로 한국어로 그리고, 원문은 data-md-ko에 둔다. 새로 그린 그래프는 MutationObserver로, 언어 전환은 mdlang 직후 다시 바꾼다.
     자체 처리하는 보드(유류할증료·환율)는 영어·중국어일 때 이미 바뀐 글자를 그려서 여기 규칙에 걸리지 않는다. */
  var MON_EN = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  function monTo(ko, L) {
    var r = ko.match(/^(\d{1,2})월$/);
    if (r) { var m = +r[1]; if (m < 1 || m > 12) return null; return L === 'en' ? MON_EN[m - 1] : /^zh/.test(L) ? m + '月' : ko; }
    r = ko.match(/^(\d{1,2})\s*[–~\-]\s*(\d{1,2})월(?:\s*(누계|누적))?$/);
    if (r) {
      var a = +r[1], b = +r[2]; if (a < 1 || b > 12 || a > b) return null;
      if (L === 'en') return MON_EN[a - 1] + '–' + MON_EN[b - 1] + (r[3] ? ' YTD' : '');
      if (/^zh/.test(L)) return a + '–' + b + '月' + (r[3] ? (L === 'zh-CN' ? '累计' : '累計') : '');
      return ko;
    }
    return null;
  }
  function locSvg() {
    if (lang === 'ko') return;
    var els = document.querySelectorAll('svg text, svg tspan');
    for (var i = 0; i < els.length; i++) {
      var e = els[i];
      if (e.childElementCount) continue;
      var cur = (e.textContent || '').trim(), t = monTo(cur, lang);
      if (t != null && /[월]/.test(cur)) {  // 보드가 새로 그린 한국어 원문
        e.setAttribute('data-md-ko', cur); e.setAttribute('translate', 'no');
        if (t !== cur) e.textContent = t;
        continue;
      }
      var ko = e.getAttribute('data-md-ko');
      if (ko == null) continue;
      var want = monTo(ko, lang);
      if (want == null || cur === want) continue;
      // 다른 외국어로 바뀐 글자일 때만 다시 쓴다(보드가 같은 요소에 다른 글자를 쓴 경우는 건드리지 않음)
      if (cur === monTo(ko, 'en') || cur === monTo(ko, 'zh-TW') || cur === monTo(ko, 'zh-CN')) e.textContent = want;
      else e.removeAttribute('data-md-ko');
    }
  }
  var locT = null;
  function locSoon() { if (lang === 'ko' || locT) return; locT = setTimeout(function () { locT = null; locSvg(); }, 60); }
  if (lang !== 'ko' && window.MutationObserver) {
    new MutationObserver(function (ms) {
      for (var i = 0; i < ms.length; i++) {
        var n = ms[i].target;
        if (n && (n.ownerSVGElement || n.nodeName === 'svg' || (n.parentNode && n.parentNode.ownerSVGElement) || (ms[i].addedNodes.length && n.querySelector && n.querySelector('svg')))) { locSoon(); return; }
      }
    }).observe(document.documentElement, { childList: true, subtree: true, characterData: true });
    document.addEventListener('DOMContentLoaded', locSvg);
    window.addEventListener('load', locSvg);
  }
  if (lang === 'ko') { if (/(^|;\s*)googtrans=/.test(document.cookie)) setGt(''); }
  else { setGt('/ko/' + lang); loadGt(); zhFont(lang); }

  var css =
    '.mdnav{all:initial;display:block;background:#11233A;border-bottom:1px solid #22364C;' +
    'font-family:"IBM Plex Sans KR",-apple-system,BlinkMacSystemFont,"Segoe UI","Apple SD Gothic Neo","Malgun Gothic",sans-serif;}' +
    '.mdnav .mdnav-in{max-width:1120px;margin:0 auto;padding:9px 24px;display:flex;align-items:center;gap:14px;box-sizing:border-box}' +
    '.mdnav .mdnav-brand{flex:none;font-size:11px;font-weight:600;letter-spacing:.14em;text-transform:uppercase;color:#9FB3C8;white-space:nowrap}' +
    '.mdnav .mdnav-list{display:flex;gap:6px;min-width:0;flex:0 1 auto;overflow-x:auto;-webkit-overflow-scrolling:touch;scrollbar-width:none;margin:0;padding:0}' +
    '.mdnav .mdnav-list::-webkit-scrollbar{display:none}' +
    /* 좁은 창에서 메뉴 좌우 이동(2026-12-11 EJ: "구석 메뉴를 누를 수가 없어"): 넘치는 쪽에 ‹ › 단추, 마우스 끌기·휠로도 옆으로 움직인다 */
    '.mdnav .mdnav-lw{position:relative;display:flex;min-width:0;flex:0 1 auto}' +
    '.mdnav .mdnav-lw .mdnav-list{flex:1 1 auto}' +
    '.mdnav .mdnav-list.drag{cursor:grabbing}.mdnav .mdnav-list.drag a.mdnav-b{cursor:grabbing}' +
    '.mdnav .mdnav-arr{all:unset;box-sizing:border-box;position:absolute;top:0;bottom:0;width:38px;display:flex;align-items:center;cursor:pointer;z-index:1;color:#fff;font-family:inherit;font-size:20px;font-weight:700;line-height:1}' +
    '.mdnav .mdnav-arr[hidden]{display:none}' +
    '.mdnav .mdnav-arr span{display:inline-flex;align-items:center;justify-content:center;width:26px;height:26px;border-radius:999px;background:#1C3550;border:1px solid #4A6A8C}' +
    '.mdnav .mdnav-arr:hover span{background:#2A4A6C}' +
    '.mdnav .mdnav-arr:focus-visible span{outline:2px solid #6FAEE8;outline-offset:1px}' +
    '.mdnav .mdnav-arr.l{left:0;justify-content:flex-start;background:linear-gradient(to right,#11233A 60%,rgba(17,35,58,0))}' +
    '.mdnav .mdnav-arr.r{right:0;justify-content:flex-end;background:linear-gradient(to left,#11233A 60%,rgba(17,35,58,0))}' +
    '@media (prefers-color-scheme:dark){:root:not([data-theme="light"]) .mdnav .mdnav-arr.l{background:linear-gradient(to right,#0A131C 60%,rgba(10,19,28,0))}:root:not([data-theme="light"]) .mdnav .mdnav-arr.r{background:linear-gradient(to left,#0A131C 60%,rgba(10,19,28,0))}}' +
    ':root[data-theme="dark"] .mdnav .mdnav-arr.l{background:linear-gradient(to right,#0A131C 60%,rgba(10,19,28,0))}:root[data-theme="dark"] .mdnav .mdnav-arr.r{background:linear-gradient(to left,#0A131C 60%,rgba(10,19,28,0))}' +
    '.mdnav a.mdnav-b{all:unset;box-sizing:border-box;flex:none;cursor:pointer;display:inline-block;padding:6px 13px;border-radius:999px;' +
    'font-size:13.5px;line-height:1.4;font-weight:500;color:#DCE6F0;border:1px solid #33506E;white-space:nowrap;font-family:inherit}' +
    '.mdnav a.mdnav-b:hover{background:#1C3550;color:#fff}' +
    '.mdnav a.mdnav-b:focus-visible{outline:2px solid #6FAEE8;outline-offset:2px}' +
    '.mdnav a.mdnav-b[aria-current="page"]{background:#fff;color:#11233A;border-color:#fff;font-weight:700}' +
    '@media (prefers-color-scheme:dark){:root:not([data-theme="light"]) .mdnav{background:#0A131C;border-bottom-color:#22313F}}' +
    ':root[data-theme="dark"] .mdnav{background:#0A131C;border-bottom-color:#22313F}' +
    '.mdnav .mdnav-lang{flex:none;margin-left:auto;display:inline-flex;gap:3px;padding:3px;border:1px solid #33506E;border-radius:999px}' +
    '.mdnav .mdnav-lang button{all:unset;box-sizing:border-box;cursor:pointer;min-width:30px;height:26px;padding:0 7px;border-radius:999px;display:inline-flex;align-items:center;justify-content:center;color:#DCE6F0;font-family:inherit;font-size:12.5px;font-weight:700;line-height:1}' +
    '.mdnav .mdnav-lang button:hover{background:#1C3550;color:#fff}' +
    '.mdnav .mdnav-lang button:focus-visible{outline:2px solid #6FAEE8;outline-offset:1px}' +
    '.mdnav .mdnav-lang button[aria-pressed="true"]{background:#fff;color:#11233A}' +
    '.mdnav .mdnav-lang + .mdnav-fs{margin-left:0}' +
    /* Google 번역의 위쪽 띠·말풍선·마우스 강조를 숨긴다 */
    'iframe.skiptranslate,.goog-te-banner-frame,#goog-gt-tt,.goog-te-balloon-frame,.VIpgJd-ZVi9od-ORHb-OEVmcd,.VIpgJd-ZVi9od-aZ2wEe-wOHMyf{display:none!important;visibility:hidden!important}' +
    'body{top:0!important}' +
    'html.md-zh-tw body *:not(svg):not(svg *){font-family:"Noto Sans TC","IBM Plex Sans KR","Microsoft JhengHei","PingFang TC",sans-serif!important}' +
    'html.md-zh-cn body *:not(svg):not(svg *){font-family:"Noto Sans SC","IBM Plex Sans KR","Microsoft YaHei","PingFang SC",sans-serif!important}' +
    '.goog-text-highlight,.VIpgJd-yAWNEb-VIpgJd-fmcmS-sn54Q{background:none!important;box-shadow:none!important}' +
    '.mdnav .mdnav-fs{flex:none;margin-left:auto;display:inline-flex;gap:3px;padding:3px;border:1px solid #33506E;border-radius:999px}' +
    '.mdnav .mdnav-fs button{all:unset;box-sizing:border-box;cursor:pointer;width:30px;height:26px;border-radius:999px;display:inline-flex;align-items:center;justify-content:center;color:#DCE6F0;font-family:inherit;font-weight:700;line-height:1}' +
    '.mdnav .mdnav-fs button:hover{background:#1C3550;color:#fff}' +
    '.mdnav .mdnav-fs button:focus-visible{outline:2px solid #6FAEE8;outline-offset:1px}' +
    '.mdnav .mdnav-fs button[aria-pressed="true"]{background:#fff;color:#11233A}' +
    /* 휴대폰 폭: 보드 단추는 첫 줄 전체, 언어·글자 크기는 둘째 줄 오른쪽 */
    '@media (max-width:640px){.mdnav .mdnav-in{padding:8px 16px;gap:8px;flex-wrap:wrap;row-gap:7px}.mdnav .mdnav-lw{flex:1 1 100%}.mdnav .mdnav-brand{display:none}.mdnav .mdnav-fs button{width:26px}.mdnav .mdnav-lang button{min-width:26px;padding:0 5px}}' +
    '@media print{.mdnav{display:none}}';
  var style = document.createElement('style');
  style.textContent = css;
  document.head.appendChild(style);
  /* 메뉴 글꼴(IBM Plex Sans KR)을 페이지가 안 불러오면(아웃바운드·항공사·전체 보기) 윈도우 기본 글꼴로 그려져
     메뉴 글자 크기가 달라 보인다(2026-12-09 EJ) → 여기서 직접 불러온다. 페이지 본문 글꼴은 건드리지 않는다. */
  var hasPlex = [].some.call(document.querySelectorAll('link[rel="stylesheet"]'), function (l) { return /IBM\+Plex\+Sans\+KR/.test(l.href); });
  if (!hasPlex) {
    var fl = document.createElement('link');
    fl.rel = 'stylesheet';
    fl.href = 'https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+KR:wght@500;600;700&display=swap';
    document.head.appendChild(fl);
  }

  var bar = document.createElement('div');
  bar.className = 'mdnav';
  bar.style.zoom = String(Math.round(NAV_BASE / (BASE[cur] || 1) * 1000) / 1000);
  bar.setAttribute('role', 'navigation');
  bar.setAttribute('aria-label', '시장 데이터 대시보드 이동');
  var html = '<div class="mdnav-in"><span class="mdnav-brand">Market Data</span><div class="mdnav-lw">' +
    '<button type="button" class="mdnav-arr l notranslate" translate="no" aria-label="메뉴 왼쪽으로" title="메뉴 왼쪽으로" hidden><span>‹</span></button>' +
    '<div class="mdnav-list">';
  BOARDS.forEach(function (b) {
    html += '<a class="mdnav-b" href="' + base + b.p + '"' + (b.p === cur ? ' aria-current="page"' : '') + '>' + b.t + '</a>';
  });
  html += '</div><button type="button" class="mdnav-arr r notranslate" translate="no" aria-label="메뉴 오른쪽으로" title="메뉴 오른쪽으로" hidden><span>›</span></button></div>';
  html += '<div class="mdnav-lang notranslate" translate="no" role="group" aria-label="언어 Language">';
  LANGS.forEach(function (l) {
    html += '<button type="button" data-lang="' + l.k + '" aria-pressed="' + (l.k === lang) + '" title="' + l.n + '" aria-label="' + l.n + '" lang="' + l.k + '">' + l.t + '</button>';
  });
  html += '</div><div class="mdnav-fs notranslate" translate="no" role="group" aria-label="글자 크기">';
  FS.forEach(function (f, i) {
    html += '<button type="button" data-fs="' + f.k + '" aria-pressed="' + (f.k === fsKey) + '" title="글자 ' + f.n + '" aria-label="글자 ' + f.n + '" style="font-size:' + [12, 15, 18][i] + 'px">가</button>';
  });
  bar.innerHTML = html + '</div></div>';
  bar.querySelector('.mdnav-fs').addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('button[data-fs]');
    if (b) applyFs(b.getAttribute('data-fs'));
  });
  bar.querySelector('.mdnav-lang').addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('button[data-lang]');
    if (b) applyLang(b.getAttribute('data-lang'));
  });
  document.body.insertBefore(bar, document.body.firstChild);
  var on = bar.querySelector('[aria-current="page"]');
  var list = bar.querySelector('.mdnav-list');
  if (on && list.scrollWidth > list.clientWidth) {
    list.scrollLeft = Math.max(0, on.offsetLeft - list.offsetLeft - (list.clientWidth - on.offsetWidth) / 2);
  }
  /* 좌우 이동: ‹ › 단추(넘치는 쪽에만 보임), 마우스로 끌기, 세로 휠 → 가로 이동. 휴대폰은 손가락으로 밀면 된다 */
  var arrL = bar.querySelector('.mdnav-arr.l'), arrR = bar.querySelector('.mdnav-arr.r');
  function arrows() {
    var max = list.scrollWidth - list.clientWidth;
    arrL.hidden = !(max > 2 && list.scrollLeft > 2);
    arrR.hidden = !(max > 2 && list.scrollLeft < max - 2);
  }
  function step(d) { list.scrollBy({ left: d * Math.max(120, list.clientWidth * 0.7), behavior: 'smooth' }); }
  arrL.addEventListener('click', function () { step(-1); });
  arrR.addEventListener('click', function () { step(1); });
  list.addEventListener('scroll', arrows, { passive: true });
  window.addEventListener('resize', arrows);
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(arrows);
  window.addEventListener('load', arrows);
  arrows();
  list.addEventListener('wheel', function (e) {
    var max = list.scrollWidth - list.clientWidth;
    if (max <= 2 || Math.abs(e.deltaX) > Math.abs(e.deltaY)) return;
    var d = e.deltaY * (e.deltaMode === 1 ? 32 : 1);
    if ((d < 0 && list.scrollLeft <= 0) || (d > 0 && list.scrollLeft >= max - 1)) return;  // 끝까지 갔으면 페이지를 내린다
    e.preventDefault();
    list.scrollLeft += d;
  }, { passive: false });
  var drag = null, moved = false;
  list.addEventListener('pointerdown', function (e) {
    if (e.pointerType !== 'mouse' || e.button !== 0 || list.scrollWidth <= list.clientWidth + 2) return;
    drag = { x: e.clientX, s: list.scrollLeft }; moved = false;
  });
  window.addEventListener('pointermove', function (e) {
    if (!drag) return;
    var dx = e.clientX - drag.x;
    if (!moved && Math.abs(dx) < 6) return;
    moved = true; list.classList.add('drag');
    list.scrollLeft = drag.s - dx;
  });
  window.addEventListener('pointerup', function () {
    if (!drag) return;
    drag = null; list.classList.remove('drag');
    setTimeout(function () { moved = false; }, 0);
  });
  list.addEventListener('click', function (e) { if (moved) { e.preventDefault(); e.stopPropagation(); } }, true);
  list.addEventListener('dragstart', function (e) { e.preventDefault(); });
})();
