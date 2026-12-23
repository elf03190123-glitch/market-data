"""주요 품목별 수출·수입 → data/trade-items.json

원자료 — 산업통상부 보도자료 「YYYY년 M월 수출입 동향」(매월 1일) 첨부 PDF (잠정치)
  - 수출: 부록 「② 20대(2025년까지 15대) 품목별 수출 추이」 표 — 품목마다 13개월(연간 보도자료는 그해 1~12월), 백만 달러
          + 「④ 5대 유망 소비재 수출 추이」 표(15대 시절 농수산식품·화장품처럼 ②에 없던 품목을 채울 때만)
  - 수입: 부록 「① 주요 에너지자원 수입 추이」 표 — 원유·석유제품·가스·석탄, 전년 동월·전월·당월, 백만 달러
  보도자료에는 에너지 외 품목별 수입 월 실적 표가 없다(11.1~25일 부분 실적만) → 수입은 에너지 4종뿐.

  python scripts/motir_items.py --check              # 다음 달 보도자료가 나왔으면 exit 0, 없으면 1, 오류 2
                                                     #   (지난달 값이 이미 있으면 네트워크 없이 바로 1)
  python scripts/motir_items.py --update             # 다음 달 보도자료(들)를 읽어 병합·검증·저장
  python scripts/motir_items.py --verify-month 2026-10  # 마지막 보도자료를 다시 읽어 그 달 값을 저장값과 대조(차이 0이어야 정상)
  python scripts/motir_items.py --rebuild [--months 24] # 최근 보도자료부터 N개월 전 것까지 다시 읽어 새로 만든다

- 병합: 같은 달은 나중 보도자료 값으로 쓴다(산업부 정정 — `revised`로 보고).
  겹치는 달(3달 이상)의 절반 넘게 3% 넘게 다르면 품목 정의가 바뀐 것으로 보고 그 품목의 예전 값은 버린다(`breaks`로 보고).
- 검사: 13개월 표는 표 안 전년 동월 값으로 계산한 증감률 = 표의 증감률(±0.15%p),
  에너지 표는 4종 합 = 합계(±3), 전년 동월비 = 표 값으로 계산(±0.15%p). 어긋나면 쓰지 않는다.
- JSON 값은 손으로 고치지 않는다. stdout 마지막 줄은 JSON 요약.
"""
import datetime as dt
import html as htmlmod
import io
import json
import os
import re
import sys
import tempfile
import urllib.parse
import urllib.request

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:  # noqa: BLE001
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.dirname(HERE)
OUT = os.path.join(SITE, "data", "trade-items.json")
KST = dt.timezone(dt.timedelta(hours=9))
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
MOTIR = "https://www.motir.go.kr"
LIST = MOTIR + "/kor/article/ATCL3f49a5a8c?pageIndex={p}&searchCondition=1&searchKeyword=" + urllib.parse.quote("수출입 동향")
TITLE_RE = re.compile(r"(\d{4})년\s*(?:연간\s*및\s*|상반기\s*및\s*)?(\d{1,2})월(?:\s*및\s*(?:연간|상반기))?\s*수출입\s*동향")
ALIAS = {"철강제품": "철강", "가스": "가스", "LNG": "가스"}
ENERGY = ["원유", "석유제품", "가스", "석탄"]
INT = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d)?|\d{1,3}")  # 「4,314.7」처럼 소수가 붙어 나온 금액(2025-04 원자료)도 받는다
BREAK_TOL = 0.03


# ---------------- 공통 ----------------
def now_kst():
    return dt.datetime.now(KST)


def ym_add(ym, n):
    y, m = map(int, ym.split("-"))
    t = y * 12 + (m - 1) + n
    return f"{t // 12:04d}-{t % 12 + 1:02d}"


def months(a, b):
    out = []
    while a <= b:
        out.append(a)
        a = ym_add(a, 1)
    return out


def get_bytes(url, timeout=90):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    return urllib.request.urlopen(req, timeout=timeout).read()


def get(url, timeout=40):
    raw = get_bytes(url, timeout)
    for enc in ("utf-8", "cp949"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


def strip_tags(s):
    return re.sub(r"\s+", " ", htmlmod.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


# ---------------- 보도자료 목록·PDF ----------------
def release_list(oldest=None, max_pages=12):
    """{YYYY-MM: (view URL, 제목)} — 정보통신(ICT) 수출입 동향은 뺀다. oldest보다 오래된 달이 나오면 멈춘다."""
    out = {}
    for p in range(1, max_pages + 1):
        h = get(LIST.format(p=p))
        seen = 0
        for m in re.finditer(r'<a[^>]+href="([^"]*/view[^"]*)"[^>]*>(.*?)</a>', h, re.S):
            title = strip_tags(m.group(2))
            if "정보통신" in title or "ICT" in title:
                continue
            t = TITLE_RE.fullmatch(title)
            if not t:
                continue
            ym = f"{t.group(1)}-{int(t.group(2)):02d}"
            seen += 1
            out.setdefault(ym, (urllib.parse.urljoin(MOTIR, htmlmod.unescape(m.group(1))), title))
        if oldest is None or not seen or min(out) <= oldest:
            break
    return out


def release_text(url):
    """보도자료 view → (첨부 PDF 전체 글자, 등록일, PDF URL).
    환경변수 MOTIR_CACHE(폴더)가 있으면 읽은 글자를 거기 두고 다시 쓴다(시험용, 저장소 밖 폴더만)."""
    cache = os.environ.get("MOTIR_CACHE")
    if cache:
        import hashlib
        cp = os.path.join(cache, hashlib.sha1(url.encode()).hexdigest() + ".json")
        if os.path.exists(cp):
            return tuple(json.load(open(cp, encoding="utf-8")))
        r = _release_text(url)
        os.makedirs(cache, exist_ok=True)
        json.dump(list(r), open(cp, "w", encoding="utf-8"), ensure_ascii=False)
        return r
    return _release_text(url)


def _release_text(url):
    h = get(url)
    links = re.findall(r'<a[^>]+href="(/attach/down/[^"]+)"[^>]*>(.*?)</a>', h, re.S)
    pdfs = [l for l, tx in links if ".pdf" in tx.lower()]
    if not pdfs:
        raise RuntimeError(f"첨부 PDF 없음: {url}")
    import pypdf
    purl = MOTIR + htmlmod.unescape(pdfs[0])
    rd = pypdf.PdfReader(io.BytesIO(get_bytes(purl)))
    text = "\n".join((pg.extract_text() or "") for pg in rd.pages)
    d = re.search(r"등록일\s*(\d{4}-\d{2}-\d{2})", strip_tags(h))
    return text, (d.group(1) if d else None), purl


# ---------------- 표 읽기 ----------------
def _section(text, start_re, end_re):
    m = re.search(start_re, text)
    if not m:
        return None
    rest = text[m.end():]
    e = re.search(end_re, rest)
    return rest[: e.start()] if e else rest


def _clean_lines(sec):
    keep, header = [], None
    for ln in sec.splitlines():
        s = ln.strip()
        if not s or s.startswith("=====") or re.fullmatch(r"-\s*\d+\s*-", s) or s.startswith("(백만"):
            continue
        if s.startswith("품목명"):
            header = header or s
            continue
        keep.append(s)
    return header, keep


def _pct(tok):
    out = []
    for neg, v in re.findall(r"\(\s*(△|-)?\s*([\d.]+)\s*\)", tok):
        out.append(-float(v) if neg else float(v))
    return out


def parse_export_table(sec, ym, label):
    """품목별 수출 추이 표 → {품목: {YYYY-MM: 백만 달러}}, 검사 문제 목록"""
    header, lines = _clean_lines(sec)
    if not header:
        raise RuntimeError(f"{ym} {label}: 머리줄(품목명 …)을 찾지 못함")
    mons = [int(x) for x in re.findall(r"(\d{1,2})월", header)]
    if not mons or mons[-1] != int(ym[5:]):
        raise RuntimeError(f"{ym} {label}: 머리줄 달이 보도자료 달과 다름: {header}")
    cols = [ym_add(ym, -(len(mons) - 1 - i)) for i in range(len(mons))]
    for i, mm in enumerate(mons):
        if int(cols[i][5:]) != mm:
            raise RuntimeError(f"{ym} {label}: 머리줄 달 순서가 이어지지 않음: {header}")
    annual = "연간" in header
    need = 1 + len(mons) + (1 if annual else 0)
    toks = " ".join(lines).replace(")(", ") (").split()
    rows, probs, name, i = {}, [], [], 0
    while i < len(toks):
        t = toks[i]
        if INT.fullmatch(t) and name:
            vals = []
            while i < len(toks) and INT.fullmatch(toks[i]):
                vals.append(round(float(toks[i].replace(",", ""))))
                i += 1
            pcts = []
            while i < len(toks) and toks[i].startswith("("):
                pcts += _pct(toks[i])
                i += 1
            nm = ALIAS.get("".join(name), "".join(name))
            name = []
            if len(vals) != need:
                probs.append(f"{ym} {label} {nm}: 숫자 {len(vals)}개(기대 {need}개)")
                continue
            series = dict(zip(cols, vals[1:1 + len(mons)]))
            rows[nm] = series
            # 표 안 전년 동월 값이 있으면 증감률 대조
            if len(pcts) == need:
                py = ym_add(ym, -12)
                if py in series and series[py] > 0:
                    calc = (series[ym] / series[py] - 1) * 100
                    # 표 금액은 백만 달러 반올림 값 → 반올림 오차만큼 허용(작은 품목일수록 큼)
                    tol = 0.1 + 50 * (series[ym] / series[py]) * (1 / series[py] + 1 / max(series[ym], 1))
                    if abs(calc - pcts[len(mons)]) > tol:
                        probs.append(f"{ym} {label} {nm}: 표 증감률 {pcts[len(mons)]:+.1f}% / 표 값으로 계산 {calc:+.1f}%")
            continue
        if re.fullmatch(r"[가-힣A-Za-z]+", t):
            name.append(t)
        elif re.fullmatch(r"[\d.]+", t):  # 비중(%) 줄
            name = []
        i += 1
    return rows, probs


def parse_energy(text, ym):
    """주요 에너지자원 수입 추이 → {품목: {YYYY-MM: 백만 달러}}, 문제 목록"""
    sec = _section(text, r"주요\s*에너지자원\s*수입\s*추이", r"②")
    if sec is None:
        raise RuntimeError(f"{ym}: 「주요 에너지자원 수입 추이」 표를 찾지 못함")
    hm = re.search(r"구분([^\n]*)", sec)
    mm = re.findall(r"(\d{2})\.(\d{1,2})", hm.group(1) if hm else "")
    if len(mm) != 3:
        raise RuntimeError(f"{ym}: 에너지 표 머리줄 달 3개를 읽지 못함: {hm.group(0) if hm else sec[:120]}")
    cols = [f"20{y}-{int(m):02d}" for y, m in mm]
    if cols != [ym_add(ym, -12), ym_add(ym, -1), ym]:
        raise RuntimeError(f"{ym}: 에너지 표 달이 예상과 다름: {cols}")
    rows, probs = {}, []
    for ln in sec.splitlines():
        m = re.match(r"\s*(원\s*유|석유제품|가\s*스|석\s*탄|합\s*계)\s+(.*)$", ln)
        if not m:
            continue
        nm = re.sub(r"\s+", "", m.group(1))
        toks = m.group(2).split()
        vals = [round(float(x.replace(",", ""))) for x in toks[:5] if INT.fullmatch(x)]
        if len(vals) != 5:
            probs.append(f"{ym} 에너지 {nm}: 숫자 5개를 읽지 못함: {ln.strip()}")
            continue
        rows[nm] = dict(zip(cols, vals[2:]))
        pct = toks[5:6]
        if pct:
            g = float(pct[0].replace("△", "-"))
            calc = (vals[4] / vals[2] - 1) * 100 if vals[2] else 0
            if abs(calc - g) > 0.15:
                probs.append(f"{ym} 에너지 {nm}: 표 전년 동월비 {g:+.1f}% / 계산 {calc:+.1f}%")
    for k in ENERGY:
        if k not in rows:
            probs.append(f"{ym} 에너지 표에 {k} 없음")
    if "합계" in rows and all(k in rows for k in ENERGY):
        for c in cols:
            s = sum(rows[k][c] for k in ENERGY)
            if abs(s - rows["합계"][c]) > 3:
                probs.append(f"{ym} 에너지 {c}: 4종 합 {s:,} ≠ 합계 {rows['합계'][c]:,}")
    rows.pop("합계", None)
    return rows, probs


def parse_release(text, ym):
    """→ {"exp": {품목: {달: 값}}, "exp_main": [② 표 품목 순서], "imp": {...}}, 문제 목록"""
    probs = []
    sec2 = _section(text, r"②\s*\d+\s*대\s*품목별\s*수출\s*추이", r"③")
    if sec2 is None:
        raise RuntimeError(f"{ym}: 「② N대 품목별 수출 추이」 표를 찾지 못함")
    main, p = parse_export_table(sec2, ym, "품목별 수출")
    probs += p
    if len(main) < 10:
        raise RuntimeError(f"{ym}: 품목별 수출 표에서 품목 {len(main)}개만 읽음")
    exp = dict(main)
    sec4 = _section(text, r"④\s*\d+\s*대\s*유망\s*소비재\s*수출\s*추이", r"다\.\s*주요|\n\s*다\.")
    if sec4:
        extra, p = parse_export_table(sec4, ym, "유망 소비재")
        probs += p
        for k, v in extra.items():
            exp.setdefault(k, v)
    imp, p = parse_energy(text, ym)
    probs += p
    return {"exp": exp, "exp_main": list(main), "imp": imp}, probs


# ---------------- 병합 ----------------
def merge(store, rel, ym, rep):
    """store = {"exp": {품목: {달: 값}}, "imp": {...}} 에 보도자료 하나를 더한다(나중 보도자료 우선)."""
    for kind in ("exp", "imp"):
        for nm, ser in rel[kind].items():
            old = store[kind].setdefault(nm, {})
            ov = [m for m in ser if m in old]
            off = [m for m in ov if old[m] and abs(ser[m] - old[m]) / old[m] > BREAK_TOL]
            # 정정은 최근 몇 달만 바뀐다. 겹치는 달의 절반 넘게(3달 이상) 3% 넘게 다르면 품목 정의가 바뀐 것으로 본다
            if len(ov) >= 3 and len(off) * 2 > len(ov):
                m0 = off[0]
                rep["breaks"].append(f"{kind} {nm}: {ym} 보도자료 {m0} {ser[m0]:,} / 이전 {old[m0]:,} "
                                     f"(겹치는 {len(ov)}달 중 {len(off)}달 차이) → 예전 값 버림")
                old.clear()
            for m, v in ser.items():
                if m in old and old[m] != v:
                    rep["revised"].append(f"{kind} {nm} {m}: {old[m]:,} → {v:,}")
                old[m] = v


def load():
    if not os.path.exists(OUT):
        return None
    return json.load(open(OUT, encoding="utf-8"))


def unflat(doc):
    d = doc["data"]
    st = {"exp": {}, "imp": {}}
    for kind in ("exp", "imp"):
        for nm, arr in d[kind].items():
            st[kind][nm] = {m: v for m, v in zip(d["months"], arr) if v is not None}
    return st


def sanity(st, as_of):
    bad = []
    for kind in ("exp", "imp"):
        for nm, ser in st[kind].items():
            for m, v in ser.items():
                if not (0 <= v <= 200000):
                    bad.append(f"{kind} {nm} {m}: 값 범위 밖 {v}")
    for nm in ENERGY:
        if as_of not in st["imp"].get(nm, {}):
            bad.append(f"imp {nm}: 마지막 달 {as_of} 값 없음")
    return bad


def write(st, exp_order, releases, as_of, prev=None):
    allm = sorted({m for k in ("exp", "imp") for s in st[k].values() for m in s})
    ms = months(allm[0], allm[-1])
    # 보여 줄 수출 품목 = 최근 보도자료 ② 표 품목 + 이미 저장돼 있던 품목(④ 표의 다른 소비재는 ②에 들었던 적이 없으면 뺀다)
    keep = set(exp_order) | set(prev or [])
    st["exp"] = {n: v for n, v in st["exp"].items() if n in keep}
    exp_order = [n for n in exp_order if n in st["exp"]] + sorted(n for n in st["exp"] if n not in exp_order)
    imp_order = [n for n in ENERGY if n in st["imp"]]
    data = {
        "unit": "백만 달러",
        "months": ms,
        "exp_order": exp_order,
        "exp_main": [n for n in releases[as_of]["exp_main"] if n in st["exp"]],
        "imp_order": imp_order,
        "exp": {n: [st["exp"][n].get(m) for m in ms] for n in exp_order},
        "imp": {n: [st["imp"][n].get(m) for m in ms] for n in imp_order},
        "releases": {k: {kk: vv for kk, vv in v.items() if kk != "exp_main"} for k, v in sorted(releases.items())},
    }
    doc = {
        "meta": {
            "id": "trade-items",
            "title": "주요 품목별 수출·수입",
            "source": "산업통상부 보도자료 「수출입 동향」(매월 1일) 부록 — 20대 품목별 수출 추이, 주요 에너지자원 수입 추이",
            "source_url": MOTIR + "/kor/article/ATCL3f49a5a8c",
            "basis": "통관 기준 잠정치(연간 통계 확정 때까지 정정될 수 있음), 백만 달러. 같은 달은 가장 최근 보도자료 값",
            "as_of": as_of,
            "updated_at": now_kst().strftime("%Y-%m-%dT%H:%M:%S+09:00"),
            "schema_version": 1,
        },
        "data": data,
    }
    s = json.dumps(doc, ensure_ascii=False, separators=(",", ":"))
    if re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", s):
        raise RuntimeError("메일 주소 형식 문자열이 들어 있어 쓰지 않음")
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(OUT), suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(s)
    os.replace(tmp, OUT)
    return doc


def out(obj, code):
    print(json.dumps(obj, ensure_ascii=False))
    sys.exit(code)


def fetch_release(ym, url, title):
    text, released, purl = release_text(url)
    rel, probs = parse_release(text, ym)
    info = {"title": title, "src": url, "released": released, "exp_main": rel["exp_main"]}
    return rel, probs, info


def main():
    a = sys.argv[1:]
    tm = now_kst().strftime("%Y-%m")
    try:
        doc = load()
        if "--check" in a:
            if doc is None:
                out({"status": "new", "reason": "no data file"}, 0)
            as_of = doc["meta"]["as_of"]
            if as_of >= ym_add(tm, -1):
                out({"status": "up-to-date", "as_of": as_of, "network": False}, 1)
            nxt = ym_add(as_of, 1)
            lst = release_list()
            if nxt in lst:
                out({"status": "new", "month": nxt, "title": lst[nxt][1]}, 0)
            out({"status": "up-to-date", "as_of": as_of, "waiting": nxt}, 1)

        if "--rebuild" in a:
            n = int(a[a.index("--months") + 1]) if "--months" in a else 24
            lst = release_list(oldest=ym_add(ym_add(tm, -1), -n))
            latest = max(lst)
            pick = sorted(m for m in lst if m >= ym_add(latest, -n))
            st, rels = {"exp": {}, "imp": {}}, {}
            rep = {"breaks": [], "revised": [], "problems": [], "releases": pick}
            for m in pick:
                rel, probs, info = fetch_release(m, *lst[m])
                rep["problems"] += probs
                merge(st, rel, m, rep)
                rels[m] = info
            if rep["problems"]:
                out({"status": "error", "error": "검사 실패", **rep}, 2)
            bad = sanity(st, latest)
            if bad:
                out({"status": "error", "error": "검사 실패", "problems": bad}, 2)
            d = write(st, rels[latest]["exp_main"], rels, latest)
            rep["revised"] = len(rep["revised"])
            out({"status": "rebuilt", "as_of": latest, "months": [d["data"]["months"][0], d["data"]["months"][-1]],
                 "exp_items": len(d["data"]["exp_order"]), **rep}, 0)

        if "--update" in a:
            if doc is None:
                raise RuntimeError("데이터 파일이 없음 — 먼저 --rebuild")
            as_of = doc["meta"]["as_of"]
            lst = release_list(oldest=ym_add(as_of, 1))
            new = sorted(m for m in lst if m > as_of)
            if not new:
                out({"status": "up-to-date", "as_of": as_of}, 0)
            st = unflat(doc)
            rels = {k: dict(v) for k, v in doc["data"]["releases"].items()}
            rels[as_of]["exp_main"] = doc["data"]["exp_main"]
            rep = {"breaks": [], "revised": [], "problems": [], "added": new}
            for m in new:
                if m != ym_add(max(rels), 1):
                    rep["problems"].append(f"보도자료 달이 이어지지 않음: 저장 {max(rels)} 다음에 {m}")
                    break
                rel, probs, info = fetch_release(m, *lst[m])
                rep["problems"] += probs
                merge(st, rel, m, rep)
                rels[m] = info
            if rep["problems"]:
                out({"status": "error", "error": "검사 실패", **rep}, 2)
            latest = max(rels)
            bad = sanity(st, latest)
            if bad:
                out({"status": "error", "error": "검사 실패", "problems": bad}, 2)
            write(st, rels[latest]["exp_main"], rels, latest, prev=doc["data"]["exp_order"])
            out({"status": "updated", "as_of": latest, **rep}, 0)

        if "--verify-month" in a:
            if doc is None:
                raise RuntimeError("데이터 파일이 없음")
            vm = a[a.index("--verify-month") + 1]
            as_of = doc["meta"]["as_of"]
            r = doc["data"]["releases"][as_of]
            rel, probs, info = fetch_release(as_of, r["src"], r["title"])
            st = unflat(doc)
            diffs, n = [], 0
            for kind in ("exp", "imp"):
                for nm, ser in rel[kind].items():
                    if vm in ser and nm in st[kind]:
                        n += 1
                        if st[kind][nm].get(vm) != ser[vm]:
                            diffs.append(f"{kind} {nm} {vm}: 저장 {st[kind][nm].get(vm)} / 보도자료 {ser[vm]}")
            if not n:
                out({"status": "error", "error": f"{as_of} 보도자료에 {vm} 값이 없음"}, 2)
            out({"status": "ok" if not diffs else "diff", "month": vm, "compared": n, "diffs": diffs, "problems": probs},
                0 if not diffs and not probs else 1)
    except Exception as e:  # noqa: BLE001
        out({"status": "error", "error": f"{type(e).__name__}: {e}"}, 2)
    print(__doc__)
    sys.exit(2)


if __name__ == "__main__":
    main()
