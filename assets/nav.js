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
  /* 2026-12-31 작업공간 규칙(EJ 2026-12-24): 알약 하나에 「가」 5칸. 예전 키 m·l·xl은 그대로 유지 */
  var FS = [{ k: 'xs', z: 0.9, n: '작게' }, { k: 'm', z: 1, n: '보통' }, { k: 'l', z: 1.15, n: '크게' }, { k: 'xl', z: 1.3, n: '아주 크게' }, { k: 'xxl', z: 1.5, n: '가장 크게' }];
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
    window.MD_FS = fsMul();
    try { window.dispatchEvent(new Event('resize')); window.dispatchEvent(new Event('mdfs')); } catch (e) {}
    setTimeout(svgFs, 150);
  }
  document.documentElement.style.zoom = String(Math.round(fsZoom(fsKey) * 1000) / 1000);
  /* 알약 배율(보통 1). 보드가 그래프 글자를 직접 맞출 때 쓴다(항공사별 축 글자) — 바뀌면 mdfs 이벤트 */
  window.MD_FS = (FS.filter(function (x) { return x.k === fsKey; })[0] || FS[1]).z;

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
      trPend = {}; trFly = {}; trLoad(); setTimeout(locSvg, 0);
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
  /* 2026-12-23 EJ: "그래프 안 도시 이름·'월'·다른 항목이 언어를 바꿔도 한글 그대로" → 월 말고도 SVG 안 한글 글자를 모두 바꾼다.
     ① 규칙: 월(monTo), 「901만」 같은 만·억 숫자(영어 9.01M, 중국어 901万/萬), 「2019년」, 「이름 + 숫자」는 나눠서.
     ② 자주 나오는 그래프 문구는 SVG_DICT(짧고 정확하게).
     ③ 나머지(나라·도시·항공사 이름, 범례 등)는 Google 번역(페이지 번역과 같은 엔진)에 묶어서 한 번에 물어보고
        브라우저에 기억한다(localStorage mdTr|언어). 페이지 번역기(element.js)는 처음 연 뒤 새로 그린 글자를 번역하지 않아서 따로 묻는다.
     원문은 data-md-ko, 넣은 글자는 data-md-t. 보드가 같은 자리에 새 글자를 쓰면(data-md-t와 다름) 새 원문으로 본다. */
  var SVG_DICT = {
    '전년비': ['YoY', '年比', '同比'],
    '전년 대비': ['YoY', '較去年', '同比'],
    '전체 출국자': ['All departures', '全體出境旅客', '全体出境旅客'],
    '전체 입국자': ['All arrivals', '全體入境旅客', '全体入境旅客'],
    '2019년 동기 = 100%': ['Same period 2019 = 100%', '2019年同期 = 100%', '2019年同期 = 100%'],
    '2019년 수준': ['2019 level', '2019年水準', '2019年水平'],
    '회복 완료 · 성장': ['Recovered · Growing', '已恢復 · 成長', '已恢复 · 增长'],
    '미회복 · 축소': ['Not recovered · Shrinking', '未恢復 · 萎縮', '未恢复 · 萎缩'],
    '아시아': ['Asia', '亞洲', '亚洲'], '아메리카': ['Americas', '美洲', '美洲'], '미주': ['Americas', '美洲', '美洲'],
    '유럽': ['Europe', '歐洲', '欧洲'], '오세아니아': ['Oceania', '大洋洲', '大洋洲'], '대양주': ['Oceania', '大洋洲', '大洋洲'],
    '아프리카': ['Africa', '非洲', '非洲'], '중동·중앙아시아': ['Middle East · Central Asia', '中東 · 中亞', '中东 · 中亚'],
    '중동': ['Middle East', '中東', '中东'], '교포': ['Overseas Koreans', '海外僑胞', '海外侨胞'],
    '국적사': ['Korean carriers', '韓國航空公司', '韩国航空公司'], '외항사': ['Foreign carriers', '外國航空公司', '外国航空公司'],
    '출발': ['Departures', '出發', '出发'], '도착': ['Arrivals', '抵達', '抵达'], '합계': ['Total', '合計', '合计'], '전체': ['All', '全部', '全部'],
    '기타': ['Others', '其他', '其他'], '(미상)': ['(Unknown)', '(不明)', '(不明)'],
    /* 경제지표 범례 — Google이 「흑자」를 black checkers로 옮겼음(2027-01-02) */
    '흑자': ['Surplus', '順差', '顺差'], '적자': ['Deficit', '逆差', '逆差'],
    /* 기계 번역이 틀리게 준 이름(2026-12-23 점검) */
    '청주': ['Cheongju', '清州', '清州'], '대구': ['Daegu', '大邱', '大邱'], '김해': ['Gimhae', '金海', '金海'], '김포': ['Gimpo', '金浦', '金浦'], '인천': ['Incheon', '仁川', '仁川'],
    '영국': ['UK', '英國', '英国'], '미국': ['USA', '美國', '美国'], '장기평균': ['Long-term avg', '長期平均', '长期平均'],
    /* 허브 목록 머리 글자(2026-12-31, Google이 renewal·Post로 옮김) */
    '기준월': ['Reference month', '基準月', '基准月'], '기준일': ['Reference date', '基準日', '基准日'], '갱신': ['Updated', '更新日', '更新日'], '게시': ['Release', '發布', '发布'], '게시 주기': ['Release cycle', '發布週期', '发布周期'], '관광 수요 · 출입국': ['Travel Demand · Arrivals & Departures', '旅遊需求・出入境', '旅游需求・出入境'],
    '칭기즈칸(신 울란바토르) 국제공항': ['Chinggis Khaan Intl (Ulaanbaatar)', '成吉思汗國際機場(烏蘭巴托)', '成吉思汗国际机场(乌兰巴托)'], '세부': ['Cebu', '宿霧', '宿务'], '팡라로': ['Panglao', '邦勞', '邦劳'],
    '상해/홍차우': ['Shanghai/Hongqiao', '上海/虹橋', '上海/虹桥'], '송산': ['Songshan', '松山', '松山'], '델리': ['Delhi', '德里', '德里'],
    '석가장(스좌장)': ['Shijiazhuang', '石家莊', '石家庄'], '이창': ['Yichang', '宜昌', '宜昌'],
    '수안나폼(방콕)': ['Suvarnabhumi (Bangkok)', '蘇凡納布(曼谷)', '素万那普(曼谷)'],
    '전일본항공': ['All Nippon Airways', '全日空', '全日空'], '사천항공': ['Sichuan Airlines', '四川航空', '四川航空'],
    '룽에어': ['Loong Air', '長龍航空', '长龙航空'],
    '국적 FSC': ['Korean FSC', '韓國FSC', '韩国FSC'], '국적 LCC': ['Korean LCC', '韓國LCC', '韩国LCC'],
    '외항 FSC': ['Foreign FSC', '外國FSC', '外国FSC'], '외항 LCC': ['Foreign LCC', '外國LCC', '外国LCC']
  };
  var LI = { en: 0, 'zh-TW': 1, 'zh-CN': 2 };
  function numTo(ko, L) {
    var r = ko.match(/^([+\-−]?)([\d,]+(?:\.\d+)?)\s*(만|억)$/);
    if (r) {
      if (/^zh/.test(L)) return r[1] + r[2] + (r[3] === '만' ? (L === 'zh-TW' ? '萬' : '万') : (L === 'zh-TW' ? '億' : '亿'));
      if (L !== 'en') return null;
      var v = parseFloat(r[2].replace(/,/g, '')) * (r[3] === '만' ? 1e4 : 1e8);
      var f = function (x, u) { return (x >= 100 ? String(Math.round(x)) : x >= 10 ? x.toFixed(1).replace(/\.0$/, '') : x.toFixed(2).replace(/\.?0+$/, '')) + u; };
      return r[1] + (v >= 1e9 ? f(v / 1e9, 'B') : v >= 1e6 ? f(v / 1e6, 'M') : v >= 1e3 ? f(v / 1e3, 'K') : String(v));
    }
    r = ko.match(/^(\d{4})년$/);
    if (r) return L === 'en' ? r[1] : /^zh/.test(L) ? r[1] + '年' : null;
    r = ko.match(/^([\d,]+)\s*명$/);
    if (r) return L === 'en' ? r[1] : /^zh/.test(L) ? r[1] + '人' : null;
    return null;
  }
  var TRC = {}, trPend = {}, trFly = {}, trT = null, trBusy = 0;
  function trLoad() { TRC = {}; try { TRC = JSON.parse(localStorage.getItem('mdTr2|' + lang) || '{}') || {}; } catch (e) {} }
  function trSave() { try { localStorage.setItem('mdTr2|' + lang, JSON.stringify(TRC)); } catch (e) {} }
  function svgTo(ko, L) {
    var t = monTo(ko, L); if (t != null) return t;
    t = numTo(ko, L); if (t != null) return t;
    var d = SVG_DICT[ko]; if (d && LI[L] != null) return d[LI[L]];
    var r = ko.match(/^추정\s+(.+)$/);
    if (r) { var est = L === 'en' ? 'Est. ' : L === 'zh-TW' ? '預估 ' : '预估 '; var rest = /[가-힣]/.test(r[1]) ? svgTo(r[1], L) : r[1]; return rest == null ? null : est + rest; }
    r = ko.match(/^(.*[가-힣].*?)\s+([+\-−]?[\d,]+(?:\.\d+)?\s*(?:만|억|명)?%?p?)$/);  // 「아시아 1,637만」「일본 +17%」
    if (r) { var h = svgTo(r[1], L); if (h == null) return null; var n = numTo(r[2].replace(/\s+/g, ''), L); return h + ' ' + (n != null ? n : r[2]); }
    if (TRC[ko] != null) return TRC[ko];
    if (!trFly[ko]) trPend[ko] = 1;
    if (!trT) trT = setTimeout(trFetch, 120);
    return null;
  }
  function trFetch() {
    trT = null;
    var L = lang, keys = Object.keys(trPend).filter(function (k) { return TRC[k] == null && !trFly[k]; });
    trPend = {};
    if (!keys.length || L === 'ko') return;
    var chunks = [], cur = [], len = 0;
    keys.forEach(function (k) {
      var n = encodeURIComponent(k + '\n').length;
      if (cur.length && len + n > 1500) { chunks.push(cur); cur = []; len = 0; }
      cur.push(k); len += n;
    });
    if (cur.length) chunks.push(cur);
    chunks.forEach(function (ks) { trAsk(ks, L); });
  }
  function trAsk(ks, L) {
    trBusy++;
    ks.forEach(function (k) { trFly[k] = 1; });
    fetch('https://translate.googleapis.com/translate_a/single?client=gtx&sl=ko&tl=' + L + '&dt=t&q=' + encodeURIComponent(ks.join('\n')))
      .then(function (r) { return r.json(); })
      .then(function (j) {
        if (L !== lang) return;
        var out = (j && j[0] || []).map(function (x) { return x[0] || ''; }).join('').split('\n');
        if (out.length !== ks.length) {  // 줄이 합쳐지거나 나뉘어 오면 반씩 나눠 다시 묻는다
          if (ks.length > 1) { var h = Math.ceil(ks.length / 2); trAsk(ks.slice(0, h), L); trAsk(ks.slice(h), L); }
          return;
        }
        ks.forEach(function (k, i) {
          var t = out[i].replace(/\s+/g, ' ').trim();
          if (!t || /[가-힣]/.test(t)) return;
          if (L === 'en') {  // 짧은 이름은 소문자로 온다(japan, Hong kong) → 짧은 글자는 낱말마다 첫 글자를 대문자로
            var ws = t.split(' ');
            t = ws.length <= 5 ? ws.map(function (w, i) { return i && /^(of|the|and|or|in|on|to|for|at|by|vs\.?)$/i.test(w) ? w.toLowerCase() : w.charAt(0).toUpperCase() + w.slice(1); }).join(' ')
              : t.charAt(0).toUpperCase() + t.slice(1);
          }
          TRC[k] = t;
        });
        trSave(); locSvg();
      })
      .catch(function () {})
      .then(function () { trBusy--; ks.forEach(function (k) { delete trFly[k]; }); });
  }
  if (lang !== 'ko') trLoad();
  function locSvg() {
    if (lang === 'ko') return;
    /* data-md-tr: Google이 틀리게 옮기는 짧은 HTML 글자(예: 공항 단추 「청주」→ rice wine)도 같은 방법으로 */
    var els = document.querySelectorAll('svg text, svg tspan, [data-md-tr]');
    for (var i = 0; i < els.length; i++) {
      var e = els[i];
      if (e.childElementCount) continue;
      var cur = (e.textContent || '').trim(), ko = e.getAttribute('data-md-ko');
      if (ko != null && cur !== e.getAttribute('data-md-t')) { ko = null; e.removeAttribute('data-md-ko'); e.removeAttribute('data-md-t'); }
      if (ko == null) { if (!/[가-힣]/.test(cur)) continue; ko = cur; }
      var want = svgTo(ko, lang);
      if (want == null) continue;
      e.setAttribute('data-md-ko', ko); e.setAttribute('data-md-t', want); e.setAttribute('translate', 'no');
      if (cur !== want) e.textContent = want;
    }
  }
  var locT = null;
  function locSoon() { if (lang === 'ko' || locT) return; locT = setTimeout(function () { locT = null; locSvg(); }, 60); }
  if (lang !== 'ko' && window.MutationObserver) {
    new MutationObserver(function (ms) {
      for (var i = 0; i < ms.length; i++) {
        var n = ms[i].target;
        if (n && n.nodeType === 3) n = n.parentNode;
        if (n && n.closest && n.closest('[data-md-tr]')) { locSoon(); return; }
        if (n && (n.ownerSVGElement || n.nodeName === 'svg' || (n.parentNode && n.parentNode.ownerSVGElement) || (ms[i].addedNodes.length && n.querySelector && n.querySelector('svg')))) { locSoon(); return; }
      }
    }).observe(document.documentElement, { childList: true, subtree: true, characterData: true });
    document.addEventListener('DOMContentLoaded', locSvg);
    window.addEventListener('load', locSvg);
  }
  /* ---- 그래프 글자도 글자 크기 알약을 따라 (2026-12-31 EJ: "그래프 안 글자·숫자도 알약 누르면 조금씩 커지게") ----
     창 폭에 맞춰 다시 그리는 그래프(viewBox = 화면 폭)는 html zoom만으로 이미 커진다.
     viewBox 폭이 고정된 그래프(항공사별·유류할증료·아웃바운드·방한 외국인 등)는 SVG가 칸 폭에 맞춰 줄어들어 글자가 그대로라서,
     그런 SVG만 골라 글자 크기에 알약 배율(보통 = 1)을 곱한다. 단, 글자마다 이웃 글자와 새로 겹치지 않을 만큼만 키운다
     (촘촘한 그래프 — 유류할증료 비교의 구간 이름 등 — 는 덜 커지거나 그대로). 원래 크기는 data-md-fs0, 곱한 값은 data-md-fsf */
  function fsMul() { var f = FS.filter(function (x) { return x.k === fsKey; })[0] || FS[1]; return f.z; }
  function svgFs() {
    var k = fsMul(), zoom = parseFloat(document.documentElement.style.zoom) || 1;
    var svgs = document.querySelectorAll('svg');
    for (var i = 0; i < svgs.length; i++) {
      var sv = svgs[i];
      if (sv.ownerSVGElement || sv.closest('.mdnav')) continue;
      var vb = sv.viewBox && sv.viewBox.baseVal, r = sv.getBoundingClientRect();
      if (!vb || !vb.width || !r.width) continue;
      var fixed = Math.abs(r.width / vb.width / zoom - 1) > 0.05;
      var mul = fixed ? k : 1;
      if (String(mul) === sv.getAttribute('data-md-fsk') && !sv.querySelector('text:not([data-md-fsf]):not([data-md-own="1"])')) continue;
      sv.setAttribute('data-md-fsk', String(mul));
      var ts = sv.querySelectorAll('text'), bx = [];
      for (var j = 0; j < ts.length; j++) {
        var t = ts[j], fa = parseFloat(t.getAttribute('data-md-fsf')) || 1, bb = null;
        /* 보드가 직접 크기를 넣은 글자(인라인 font-size, 예: 항공사별 축 글자)는 보드가 알약을 따른다 → 건드리지 않음 */
        if (t.getAttribute('data-md-own') == null) t.setAttribute('data-md-own', t.style.fontSize && !t.hasAttribute('data-md-fsf') ? '1' : '0');
        if (t.getAttribute('data-md-own') === '1') { bx.push(null); continue; }
        if (t.getAttribute('data-md-fs0') == null) {
          var f0 = parseFloat(getComputedStyle(t).fontSize);
          if (!f0) { bx.push(null); continue; }
          t.setAttribute('data-md-fs0', String(f0));
        }
        if (mul !== 1) { try { bb = t.getBBox(); } catch (e) {} }
        bx.push(bb && bb.width ? { x: bb.x + bb.width / 2, y: bb.y + bb.height / 2, w: bb.width / fa / 2, h: bb.height / fa / 2 } : null);
      }
      var fs = [];
      for (j = 0; j < ts.length; j++) {
        var f = mul, A = bx[j];
        if (f > 1 && A) {
          for (var q = 0; q < ts.length; q++) {
            var B = bx[q];
            if (q === j || !B) continue;
            var dx = Math.abs(A.x - B.x), dy = Math.abs(A.y - B.y), sw = A.w + B.w, sh = A.h + B.h;
            if (dx < sw && dy < sh) continue; /* 원래부터 겹친 글자는 따지지 않음 */
            var ok = Math.max(dx / sw, dy / sh) * 0.97;
            if (ok < f) f = ok;
          }
          f = Math.max(1, Math.floor(f * 20) / 20);
        } else if (f > 1) f = 1;
        fs[j] = f;
      }
      /* 같은 줄(가로축 이름 등 — 세로 위치·원래 크기가 같은 글자)은 가장 작은 배율로 맞춰 크기가 들쭉날쭉하지 않게 */
      var row = {};
      for (j = 0; j < ts.length; j++) if (bx[j]) { var rk = Math.round(bx[j].y) + '|' + ts[j].getAttribute('data-md-fs0'); row[rk] = Math.min(row[rk] || 9, fs[j]); }
      for (j = 0; j < ts.length; j++) {
        f = bx[j] ? row[Math.round(bx[j].y) + '|' + ts[j].getAttribute('data-md-fs0')] : fs[j];
        var t2 = ts[j], base = parseFloat(t2.getAttribute('data-md-fs0')), was = t2.getAttribute('data-md-fsf');
        if (t2.getAttribute('data-md-own') === '1') continue;
        t2.setAttribute('data-md-fsf', String(f));
        if (f === 1) { if (was && was !== '1') t2.style.fontSize = ''; }
        else if (base) t2.style.fontSize = (Math.round(base * f * 100) / 100) + 'px';
        var sp = t2.querySelectorAll('tspan[font-size], tspan[style*="font-size"]');
        for (var u = 0; u < sp.length; u++) {
          var s0 = sp[u].getAttribute('data-md-fs0');
          if (s0 == null) { s0 = String(parseFloat(getComputedStyle(sp[u]).fontSize) || ''); sp[u].setAttribute('data-md-fs0', s0); }
          if (parseFloat(s0)) sp[u].style.fontSize = f === 1 ? '' : (Math.round(parseFloat(s0) * f * 100) / 100) + 'px';
        }
      }
    }
  }
  var fsT = null;
  function svgFsSoon() { if (fsT) return; fsT = setTimeout(function () { fsT = null; svgFs(); }, 80); }
  if (window.MutationObserver) {
    new MutationObserver(function (ms) {
      for (var i = 0; i < ms.length; i++) {
        var n = ms[i].target;
        if (n && (n.nodeName === 'svg' || n.ownerSVGElement || (ms[i].addedNodes.length && n.querySelector && n.querySelector('svg')))) { svgFsSoon(); return; }
      }
    }).observe(document.documentElement, { childList: true, subtree: true });
  }
  /* 숨은 탭의 그래프는 폭이 0이라 못 잼 → 누를 때·주소 바뀔 때·창 크기 바뀔 때 다시 */
  document.addEventListener('click', function () { setTimeout(svgFs, 120); }, true);
  window.addEventListener('hashchange', svgFsSoon);
  window.addEventListener('resize', svgFsSoon);
  window.addEventListener('load', svgFs);
  if (lang === 'ko') { if (/(^|;\s*)googtrans=/.test(document.cookie)) setGt(''); }
  else { setGt('/ko/' + lang); loadGt(); zhFont(lang); }

  var css =
    /* 2027-01-01 EJ: 평평한 남색 → 「새해 밤 불꽃과 서울」(시안 ③) — 청록 밤하늘 + 별 무늬(.mdnav-pat) + 오른쪽 위 그림(.mdnav-art: 불꽃·남산타워 스카이라인·2027) */
    '.mdnav{all:initial;display:block;position:relative;overflow:hidden;background:#0F3B40;background:linear-gradient(100deg,#0A2B30 0%,#0F3B40 55%,#15504F 100%);border-bottom:1px solid rgba(0,0,0,.25);' +
    'font-family:"IBM Plex Sans KR",-apple-system,BlinkMacSystemFont,"Segoe UI","Apple SD Gothic Neo","Malgun Gothic",sans-serif;}' +
    '.mdnav .mdnav-in{position:relative;max-width:1400px;margin:0 auto;padding:9px 24px;display:flex;flex-wrap:wrap;align-items:center;gap:7px 14px;box-sizing:border-box}' +
    '.mdnav .mdnav-pat{position:absolute;inset:0;pointer-events:none;z-index:0}.mdnav .mdnav-pat svg,.mdnav .mdnav-art svg{display:block;width:100%;height:100%}' +
    /* 그림은 메뉴 단추가 없는 오른쪽 위에만. 왼쪽·아래는 흐리게 사라짐. 창이 좁으면 옅게, 휴대폰 폭에서는 숨김(색·별만) */
    '.mdnav .mdnav-art{position:absolute;right:16px;top:0;width:400px;height:62px;pointer-events:none;z-index:0;' +
    '-webkit-mask-image:linear-gradient(to right,transparent,#000 22%),linear-gradient(to bottom,#000 62%,transparent);-webkit-mask-composite:source-in;' +
    'mask-image:linear-gradient(to right,transparent,#000 22%),linear-gradient(to bottom,#000 62%,transparent);mask-composite:intersect}' +
    '.mdnav .mdnav-art.off{display:none}@media (max-width:720px){.mdnav .mdnav-art{display:none}}' +
    '.mdnav .mdnav-lw,.mdnav .mdnav-brand,.mdnav .mdnav-lang,.mdnav .mdnav-fs{position:relative;z-index:1}' +
    /* 2026-12-31 EJ: 언어·글자 크기 알약이 보드 단추 줄을 좁게 만든다 → 첫 줄은 보드 단추만, 둘째 줄에 MARKET DATA(왼쪽)·알약(오른쪽). 줄바꿈은 .mdnav-br */
    '.mdnav .mdnav-br{flex-basis:100%;height:0}' +
    '.mdnav .mdnav-brand{flex:none;font-size:11px;font-weight:600;letter-spacing:.14em;text-transform:uppercase;color:rgba(255,255,255,.75);white-space:nowrap}' +
    '.mdnav .mdnav-list{display:flex;gap:6px;min-width:0;flex:0 1 auto;overflow-x:auto;-webkit-overflow-scrolling:touch;scrollbar-width:none;margin:0;padding:0}' +
    '.mdnav .mdnav-list::-webkit-scrollbar{display:none}' +
    /* 좁은 창에서 메뉴 좌우 이동(2026-12-11 EJ: "구석 메뉴를 누를 수가 없어"): 넘치는 쪽에 ‹ › 단추, 마우스 끌기·휠로도 옆으로 움직인다 */
    '.mdnav .mdnav-lw{position:relative;display:flex;min-width:0;flex:1 1 0}' +
    '.mdnav .mdnav-lw .mdnav-list{flex:1 1 auto}' +
    '.mdnav .mdnav-list.drag{cursor:grabbing}.mdnav .mdnav-list.drag a.mdnav-b{cursor:grabbing}' +
    '.mdnav .mdnav-arr{all:unset;box-sizing:border-box;position:absolute;top:0;bottom:0;width:38px;display:flex;align-items:center;cursor:pointer;z-index:1;color:#fff;font-family:inherit;font-size:20px;font-weight:700;line-height:1}' +
    '.mdnav .mdnav-arr[hidden]{display:none}' +
    '.mdnav .mdnav-arr span{display:inline-flex;align-items:center;justify-content:center;width:26px;height:26px;border-radius:999px;background:#15494C;border:1px solid rgba(255,255,255,.35)}' +
    '.mdnav .mdnav-arr:hover span{background:#1D5A5C}' +
    '.mdnav .mdnav-arr:focus-visible span{outline:2px solid #6FAEE8;outline-offset:1px}' +
    '.mdnav .mdnav-arr.l{left:0;justify-content:flex-start;background:linear-gradient(to right,#0E3A3D 60%,rgba(14,58,61,0))}' +
    '.mdnav .mdnav-arr.r{right:0;justify-content:flex-end;background:linear-gradient(to left,#15504F 60%,rgba(21,80,79,0))}' +
    '@media (prefers-color-scheme:dark){:root:not([data-theme="light"]) .mdnav .mdnav-arr.l{background:linear-gradient(to right,#07211F 60%,rgba(7,33,31,0))}:root:not([data-theme="light"]) .mdnav .mdnav-arr.r{background:linear-gradient(to left,#0C3434 60%,rgba(12,52,52,0))}}' +
    ':root[data-theme="dark"] .mdnav .mdnav-arr.l{background:linear-gradient(to right,#07211F 60%,rgba(7,33,31,0))}:root[data-theme="dark"] .mdnav .mdnav-arr.r{background:linear-gradient(to left,#0C3434 60%,rgba(12,52,52,0))}' +
    '.mdnav a.mdnav-b{all:unset;box-sizing:border-box;flex:none;cursor:pointer;display:inline-block;padding:6px 13px;border-radius:999px;' +
    'font-size:13.5px;line-height:1.4;font-weight:500;color:#DCE6F0;border:1px solid rgba(255,255,255,.3);background:rgba(4,26,28,.4);-webkit-backdrop-filter:blur(3px);backdrop-filter:blur(3px);white-space:nowrap;font-family:inherit}' +
    '.mdnav a.mdnav-b:hover{background:rgba(255,255,255,.16);color:#fff}' +
    '.mdnav a.mdnav-b:focus-visible{outline:2px solid #6FAEE8;outline-offset:2px}' +
    '.mdnav a.mdnav-b[aria-current="page"]{background:#fff;color:#0E3A3D;border-color:#fff;font-weight:700}' +
    '@media (prefers-color-scheme:dark){:root:not([data-theme="light"]) .mdnav{background:linear-gradient(100deg,#061B1E 0%,#09292C 55%,#0C3434 100%);border-bottom-color:#173236}}' +
    ':root[data-theme="dark"] .mdnav{background:linear-gradient(100deg,#061B1E 0%,#09292C 55%,#0C3434 100%);border-bottom-color:#173236}' +
    '.mdnav .mdnav-lang{flex:none;margin-left:auto;display:inline-flex;gap:3px;padding:3px;border:1px solid rgba(255,255,255,.3);background:rgba(4,26,28,.4);-webkit-backdrop-filter:blur(3px);backdrop-filter:blur(3px);border-radius:999px}' +
    '.mdnav .mdnav-lang button{all:unset;box-sizing:border-box;cursor:pointer;min-width:30px;height:26px;padding:0 7px;border-radius:999px;display:inline-flex;align-items:center;justify-content:center;color:#DCE6F0;font-family:inherit;font-size:12.5px;font-weight:700;line-height:1}' +
    '.mdnav .mdnav-lang button:hover{background:rgba(255,255,255,.16);color:#fff}' +
    '.mdnav .mdnav-lang button:focus-visible{outline:2px solid #6FAEE8;outline-offset:1px}' +
    '.mdnav .mdnav-lang button[aria-pressed="true"]{background:#fff;color:#0E3A3D}' +
    '.mdnav .mdnav-lang + .mdnav-fs{margin-left:0}' +
    /* Google 번역의 위쪽 띠·말풍선·마우스 강조를 숨긴다 */
    'iframe.skiptranslate,.goog-te-banner-frame,#goog-gt-tt,.goog-te-balloon-frame,.VIpgJd-ZVi9od-ORHb-OEVmcd,.VIpgJd-ZVi9od-aZ2wEe-wOHMyf{display:none!important;visibility:hidden!important}' +
    'body{top:0!important}' +
    'html.md-zh-tw body *:not(svg):not(svg *){font-family:"Noto Sans TC","IBM Plex Sans KR","Microsoft JhengHei","PingFang TC",sans-serif!important}' +
    'html.md-zh-cn body *:not(svg):not(svg *){font-family:"Noto Sans SC","IBM Plex Sans KR","Microsoft YaHei","PingFang SC",sans-serif!important}' +
    '.goog-text-highlight,.VIpgJd-yAWNEb-VIpgJd-fmcmS-sn54Q{background:none!important;box-shadow:none!important}' +
    '.mdnav .mdnav-fs{flex:none;margin-left:auto;display:inline-flex;gap:3px;padding:3px;border:1px solid rgba(255,255,255,.3);background:rgba(4,26,28,.4);-webkit-backdrop-filter:blur(3px);backdrop-filter:blur(3px);border-radius:999px}' +
    '.mdnav .mdnav-fs button{all:unset;box-sizing:border-box;cursor:pointer;width:28px;height:26px;border-radius:999px;display:inline-flex;align-items:center;justify-content:center;color:#DCE6F0;font-family:inherit;font-weight:700;line-height:1}' +
    '.mdnav .mdnav-fs button:hover{background:rgba(255,255,255,.16);color:#fff}' +
    '.mdnav .mdnav-fs button:focus-visible{outline:2px solid #6FAEE8;outline-offset:1px}' +
    '.mdnav .mdnav-fs button[aria-pressed="true"]{background:#fff;color:#0E3A3D}' +
    /* 휴대폰 폭: 보드 단추는 첫 줄 전체, 언어·글자 크기는 둘째 줄 오른쪽 */
    '@media (max-width:640px){.mdnav .mdnav-in{padding:8px 16px;gap:7px 8px}.mdnav .mdnav-brand{display:none}.mdnav .mdnav-fs button{width:26px}.mdnav .mdnav-lang button{min-width:26px;padding:0 5px}}' +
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

  /* 상단 띠 그림(2027-01-01 EJ 시안 ③ 「새해 밤 불꽃과 서울」): 별 무늬는 띠 전체, 불꽃·스카이라인은 오른쪽 위 */
  function nyRays(n, r1, r2, rot) {
    var o = '';
    for (var i = 0; i < n; i++) { var a = i / n * Math.PI * 2 + (rot || 0); o += '<line x1="' + (Math.cos(a) * r1).toFixed(1) + '" y1="' + (Math.sin(a) * r1).toFixed(1) + '" x2="' + (Math.cos(a) * r2).toFixed(1) + '" y2="' + (Math.sin(a) * r2).toFixed(1) + '"/>'; }
    return o;
  }
  var NY_STARS = [[27,43,1.1,.55],[146,11,.8,.4],[93,62,1,.35],[201,29,.7,.5],[60,20,.9,.3],[177,71,1.2,.4],[228,52,.8,.45]];
  var NY_PAT = '<div class="mdnav-pat" aria-hidden="true"><svg><defs><pattern id="mdnav-stars" width="240" height="120" patternUnits="userSpaceOnUse"><g fill="#fff">' +
    NY_STARS.map(function (t) { return '<circle cx="' + t[0] + '" cy="' + t[1] + '" r="' + t[2] + '" opacity="' + t[3] + '"/>'; }).join('') +
    '</g></pattern></defs><rect width="100%" height="100%" fill="url(#mdnav-stars)"/></svg></div>';
  var NY_ART = '<div class="mdnav-art" aria-hidden="true"><svg viewBox="0 0 400 62"><g stroke-linecap="round">' +
    '<g transform="translate(150 24)" stroke="#F2C86B" stroke-width="1.5" opacity=".95">' + nyRays(14, 6, 19) + '</g><circle cx="150" cy="24" r="1.8" fill="#F2C86B"/>' +
    '<g transform="translate(236 14)" stroke="#fff" stroke-width="1.1" opacity=".8">' + nyRays(12, 4, 12, .25) + '</g>' +
    '<g transform="translate(300 28)" stroke="#F4A58A" stroke-width="1.3" opacity=".85">' + nyRays(16, 5, 16) + '</g>' +
    '<g stroke="#F2C86B" stroke-width="1" opacity=".5" stroke-dasharray="1.5 3"><line x1="150" y1="60" x2="150" y2="46"/><line x1="300" y1="60" x2="300" y2="48"/></g></g>' +
    '<path d="M60 62V56h10v-5h9v9h6v-12h10v12h7v-8h6v8h9v-15h8v15h5v-6h9v6q22-14 44-13q8 0 14 3v-2h1.5v-6h-2l3-4v-11h1.6v11l3 4h-2v6h1.5v2q18-4 36 7h6v-10h9v10h7v-7h10v7h6v-14h9v14h7v-5h9v5h10v-9h8v9h10V62Z" fill="#062326"/>' +
    '<circle cx="213" cy="23" r="1.6" fill="#F2C86B"/>' +
    '<text x="380" y="14" text-anchor="end" font-family="Georgia,\'Times New Roman\',serif" font-size="12.5" letter-spacing="3.5" fill="#F2C86B" opacity=".9">2027</text></svg></div>';

  var bar = document.createElement('div');
  bar.className = 'mdnav';
  bar.style.zoom = String(Math.round(NAV_BASE / (BASE[cur] || 1) * 1000) / 1000);
  bar.setAttribute('role', 'navigation');
  bar.setAttribute('aria-label', '시장 데이터 대시보드 이동');
  var html = NY_PAT + '<div class="mdnav-in">' + NY_ART + '<div class="mdnav-lw">' +
    '<button type="button" class="mdnav-arr l notranslate" translate="no" aria-label="메뉴 왼쪽으로" title="메뉴 왼쪽으로" hidden><span>‹</span></button>' +
    '<div class="mdnav-list">';
  BOARDS.forEach(function (b) {
    html += '<a class="mdnav-b" href="' + base + b.p + '"' + (b.p === cur ? ' aria-current="page"' : '') + '>' + b.t + '</a>';
  });
  html += '</div><button type="button" class="mdnav-arr r notranslate" translate="no" aria-label="메뉴 오른쪽으로" title="메뉴 오른쪽으로" hidden><span>›</span></button></div><div class="mdnav-br"></div><span class="mdnav-brand">Market Data</span>';
  html += '<div class="mdnav-lang notranslate" translate="no" role="group" aria-label="언어 Language">';
  LANGS.forEach(function (l) {
    html += '<button type="button" data-lang="' + l.k + '" aria-pressed="' + (l.k === lang) + '" title="' + l.n + '" aria-label="' + l.n + '" lang="' + l.k + '">' + l.t + '</button>';
  });
  html += '</div><div class="mdnav-fs notranslate" translate="no" role="group" aria-label="글자 크기">';
  FS.forEach(function (f, i) {
    html += '<button type="button" data-fs="' + f.k + '" aria-pressed="' + (f.k === fsKey) + '" title="글자 ' + f.n + '" aria-label="글자 ' + f.n + '" style="font-size:' + [11, 13, 15, 17, 20][i] + 'px">가</button>';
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
  /* 상단 그림 자리 잡기: 첫 줄 메뉴 단추 오른쪽이 비어 있으면 오른쪽 위, 단추가 길어(영어 등) 차 있으면 둘째 줄 MARKET DATA와 언어 알약 사이,
     거기도 좁으면 숨김(색·별만). 번역으로 단추 글자가 바뀌면 다시 잰다 */
  (function () {
    var art = bar.querySelector('.mdnav-art'), inn = bar.querySelector('.mdnav-in'), lw = bar.querySelector('.mdnav-lw'),
      ls = bar.querySelector('.mdnav-list'), brand = bar.querySelector('.mdnav-brand'), lg = bar.querySelector('.mdnav-lang');
    if (!art) return;
    var AW = 400, AH = 62, VIS = 110;  // 그림 폭·높이, 왼쪽이 흐려져 실제로 보이기 시작하는 자리
    function place() {
      var W = inn.clientWidth, bs = ls.querySelectorAll('a.mdnav-b'), last = bs[bs.length - 1];
      var btnR = ls.scrollWidth > ls.clientWidth + 1 ? lw.offsetLeft + lw.offsetWidth : lw.offsetLeft + last.offsetLeft + last.offsetWidth;
      art.classList.remove('off');
      if (btnR + 12 <= W - 16 - AW + VIS) { art.style.right = '16px'; art.style.top = '0px'; return; }
      var left = brand.offsetWidth ? brand.offsetLeft + brand.offsetWidth : 0;
      if (lg.offsetLeft - left - 16 >= AW - VIS + 40) { art.style.right = (W - lg.offsetLeft + 8) + 'px'; art.style.top = (inn.offsetHeight - AH + 6) + 'px'; return; }
      art.classList.add('off');
    }
    place();
    window.addEventListener('resize', place);
    window.addEventListener('load', place);
    if (window.ResizeObserver) { var ro = new ResizeObserver(place); ls.querySelectorAll('a.mdnav-b').forEach(function (a) { ro.observe(a); }); ro.observe(lg); }
  })();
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
