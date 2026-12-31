"""경제지표: 한국 수출입·무역수지 + 소비자심리지수(CCSI) → data/econ-indicators.json

과거 값(기준) — 한국은행 경제통계시스템(ECOS) Open API
  - 3.2.1. 수출입 총괄 (901Y118, 관세청 통관 기준 확정치) — T002 수출금액, T004 수입금액 (월, 천 달러)
  - 6.2.1. 소비자동향조사 (511Y002) — FME 소비자심리지수 / 99988 전체 (월)
최신 달(보도자료 배포 즉시, 2026-12-09 EJ) — ECOS에 아직 없는 달만
  - 수출입: 산업통상부 보도자료 「YYYY년 M월 수출입 동향」(매월 1일) 본문 【총괄】 문장 → 잠정치(`trade.prelim`)
  - CCSI: 한국은행 보도자료 「YYYY년 M월 소비자동향조사 결과」(매월 하순) 본문 요약 문장 → `ccsi.press`
  ECOS에 그 달이 올라오면 ECOS 값으로 바꾸고 잠정 표시를 지운다(`confirmed`로 보고).

  python scripts/ecos_econ.py --check                # ECOS 새 달·확정 반영·보도자료 새 달 중 하나라도 있으면 exit 0, 없으면 1, 오류 2
  python scripts/ecos_econ.py --check-press          # 보도자료만 확인(사전 점검용). 기다리는 보도자료가 없으면 네트워크 없이 바로 1
  python scripts/ecos_econ.py --update               # ECOS 최근 36개월 재수집 + 보도자료 → 병합·검증·저장
  python scripts/ecos_econ.py --verify-month 2026-10 # 기존 달을 ECOS에서 다시 받아 대조 (차이 0이어야 정상, 잠정 달은 건너뜀)
  python scripts/ecos_econ.py --backfill             # START(시계열별)보다 늦게 시작하면 앞쪽 달만 받아 붙인다
  python scripts/ecos_econ.py --rebuild              # START부터 ECOS 전체를 다시 받아 새로 만든다(보도자료 값은 --update로 다시 붙음)

- 인증키: 환경변수 ECOS_KEY 또는 프로젝트 폴더(site 밖) `.env`의 `ECOS_KEY=...` 한 줄.
  없으면 ECOS 공개 키 `sample`(한 번에 10건)로 10건씩 나눠 받는다. 키는 저장소에 올리지 않는다.
- 무역수지 = 수출 − 수입 (페이지에서 계산, JSON에는 수출·수입만).
- ECOS 겹치는 달의 값이 바뀌면(관세청 확정·수정) 새 값으로 쓰고 `revised`로 보고한다.
- 보도자료 검사: 수출 − 수입 = 무역수지(±0.15억 달러), 보도자료의 전년 동월 증감률 = 저장된 전년 값으로 계산한 증감률(±1.0%p),
  CCSI 전월 대비 = 저장된 전월 값과의 차(±0.15p). 어긋나면 쓰지 않는다.
- stdout 마지막 줄은 JSON 요약.
"""
import datetime as dt
import html as htmlmod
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
PROJ = os.path.dirname(SITE)
OUT = os.path.join(SITE, "data", "econ-indicators.json")
KST = dt.timezone(dt.timedelta(hours=9))
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
API = "https://ecos.bok.or.kr/api/StatisticSearch/{key}/json/kr/{s}/{e}/{stat}/M/{a}/{b}/{item}"
# 시작 달(2026-12-31 EJ: "수출입을 2000년부터, 소비자심리지수는 2008년 7월부터"). ECOS 901Y118은 2000-01부터,
# 511Y002 CCSI는 지수가 처음 만들어진 2008-07부터 있다. 앞으로 더 넓히려면 여기를 고치고 --backfill.
START = {"exp": "2000-01", "imp": "2000-01", "ccsi": "2008-07"}
SERIES = {
    # 이름: (통계표, 항목 경로)
    "exp": ("901Y118", "T002"),
    "imp": ("901Y118", "T004"),
    "ccsi": ("511Y002", "FME/99988"),
}
MOTIR = "https://www.motir.go.kr"
MOTIR_LIST = MOTIR + "/kor/article/ATCL3f49a5a8c?pageIndex=1&searchCondition=1&searchKeyword=" + urllib.parse.quote("수출입 동향")
BOK = "https://www.bok.or.kr"
BOK_LIST = (BOK + "/portal/singl/newsData/listCont.do?pageIndex=1&targetDepth=3&menuNo=201263&syncMenuChekKey=1"
            "&searchCnd=2&searchKwd=" + urllib.parse.quote("소비자동향조사") + "&depth2=200038&depth3=201263&sort=1&pageUnit=10")
BOK_VIEW = BOK + "/portal/bbs/B0000501/view.do?nttId={id}&menuNo=201263"
CCSI_FROM_DAY = 18  # 이 날 이후에만 그달 CCSI 보도자료를 기다린다(보통 22~28일 공표)


# ---------------- 공통 ----------------
def now_kst():
    return dt.datetime.now(KST)


def this_month():
    return now_kst().strftime("%Y-%m")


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


def get(url, timeout=40):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    raw = urllib.request.urlopen(req, timeout=timeout).read()
    for enc in ("utf-8", "cp949"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


def text_of(h):
    h = re.sub(r"<script.*?</script>|<style.*?</style>", " ", h, flags=re.S)
    t = htmlmod.unescape(re.sub(r"<[^>]+>", " ", h))
    t = re.sub(r"\s+", " ", t)
    # 보도자료 본문은 숫자 사이에 공백이 끼어 나온다("42 .4%", "1,216.4 억") → 붙인다
    t = re.sub(r"(?<=\d)\s+(?=[.,]\d)|(?<=\d[.,])\s+(?=\d)", "", t)
    return t


# ---------------- ECOS ----------------
def ecos_key():
    k = os.environ.get("ECOS_KEY", "").strip()
    if k:
        return k
    p = os.path.join(PROJ, ".env")
    if os.path.exists(p):
        for line in open(p, encoding="utf-8"):
            if line.strip().startswith("ECOS_KEY="):
                return line.split("=", 1)[1].strip()
    return "sample"


def fetch(name, a, b):
    """ECOS a~b(YYYY-MM, 포함) → {YYYY-MM: float}"""
    stat, item = SERIES[name]
    key = ecos_key()
    step = 10 if key == "sample" else 1000
    out, s = {}, 1
    while True:
        url = API.format(key=urllib.parse.quote(key), s=s, e=s + step - 1, stat=stat,
                         a=a.replace("-", ""), b=b.replace("-", ""), item=item)
        j = json.loads(get(url))
        if "StatisticSearch" not in j:
            r = j.get("RESULT", {})
            if r.get("CODE") == "INFO-200":  # 해당 데이터 없음
                break
            raise RuntimeError(f"ECOS {stat} {item}: {r.get('CODE')} {r.get('MESSAGE')}")
        body = j["StatisticSearch"]
        for row in body.get("row", []):
            t = row["TIME"]
            if row.get("DATA_VALUE") not in (None, ""):
                out[f"{t[:4]}-{t[4:6]}"] = float(row["DATA_VALUE"])
        s += step
        if s > int(body.get("list_total_count", 0)):
            break
    return out


# ---------------- 보도자료 ----------------
def num(s):
    return float(s.replace(",", ""))


def press_trade_list():
    """산업통상부 보도자료 검색 「수출입 동향」 → [(YYYY-MM, view URL, 제목)] (ICT 등 다른 수출입 동향은 뺀다)"""
    h = get(MOTIR_LIST)
    out = []
    for m in re.finditer(r'<a[^>]+href="([^"]*/view[^"]*)"[^>]*>(.*?)</a>', h, re.S):
        title = re.sub(r"\s+", " ", htmlmod.unescape(re.sub(r"<[^>]+>", " ", m.group(2)))).strip()
        t = re.fullmatch(r"(\d{4})년\s*(?:(?:연간|상반기)\s*및\s*)?(\d{1,2})월(?:\s*및\s*\S+)?\s*수출입\s*동향", title)
        if t:
            out.append((f"{t.group(1)}-{int(t.group(2)):02d}", urllib.parse.urljoin(MOTIR, htmlmod.unescape(m.group(1))), title))
    return out


# 1월 1일의 「YYYY년 연간 및 12월 수출입 동향」은 「12월 수출은 전년 대비 …, 무역수지는 +122억 달러 흑자」 꼴(2026-12-23 확인)
TRADE_RE = re.compile(r"(\d{1,2})\s*월\s*수출은\s*전년\s*(?:동월\s*)?대비\s*([\d.]+)\s*%\s*(증가|감소)한\s*([\d,.]+)\s*억\s*달러\s*,?\s*"
                      r"수입은\s*([\d.]+)\s*%\s*(증가|감소)한\s*([\d,.]+)\s*억\s*달러\s*,?\s*무역수지는\s*[+＋]?\s*([\d,.]+)\s*억\s*달러\s*(흑자|적자)")


def press_trade(ym, url, title):
    """보도자료 본문 【총괄】 → {exp, imp, bal(억 달러), exp_g, imp_g(%), released, src, title}"""
    h = get(url)
    t = text_of(h)
    m = TRADE_RE.search(t)
    if not m:  # 본문이 비어 있고 첨부파일만 있는 달(2026-06·07 등) → 첨부 PDF 앞쪽에서 읽는다
        pdfs = [l for l, tx in re.findall(r'<a[^>]+href="(/attach/down/[^"]+)"[^>]*>(.*?)</a>', h, re.S) if ".pdf" in tx.lower()]
        if pdfs:
            import io
            import pypdf
            req = urllib.request.Request(MOTIR + htmlmod.unescape(pdfs[0]), headers={"User-Agent": UA})
            rd = pypdf.PdfReader(io.BytesIO(urllib.request.urlopen(req, timeout=90).read()))
            m = TRADE_RE.search(text_of(" ".join((pg.extract_text() or "") for pg in rd.pages[:6])))  # 연간 보도자료는 12월 【총괄】이 4쪽
    if not m:
        raise RuntimeError(f"수출입 동향 보도자료 【총괄】 문장을 읽지 못함: {url}")
    if int(m.group(1)) != int(ym[5:]):
        raise RuntimeError(f"보도자료 달 불일치: 제목 {ym} / 본문 {m.group(1)}월")
    sgn = lambda w: 1 if w in ("증가", "흑자") else -1  # noqa: E731
    d = re.search(r"등록일\s*(\d{4}-\d{2}-\d{2})", text_of(h))
    return {"exp": num(m.group(4)), "imp": num(m.group(7)), "bal": num(m.group(8)) * sgn(m.group(9)),
            "exp_g": num(m.group(2)) * sgn(m.group(3)), "imp_g": num(m.group(5)) * sgn(m.group(6)),
            "released": d.group(1) if d else now_kst().strftime("%Y-%m-%d"), "src": url, "title": title}


def press_ccsi_list():
    """한국은행 보도자료 검색 「소비자동향조사」 → [(YYYY-MM, view URL, 제목, 등록일)]"""
    h = get(BOK_LIST)
    out = []
    for m in re.finditer(r'<a[^>]+href="[^"]*nttId=(\d+)[^"]*"[^>]*>(.*?)</a>', h, re.S):
        title = re.sub(r"\s+", " ", htmlmod.unescape(re.sub(r"<[^>]+>|<!--.*?-->", " ", m.group(2)))).strip()
        t = re.search(r"(\d{4})년\s*(\d{1,2})월\s*소비자동향조사\s*결과", title)
        if t:
            out.append((f"{t.group(1)}-{int(t.group(2)):02d}", BOK_VIEW.format(id=m.group(1)), t.group(0)))
    return out


def press_ccsi(ym, url, title):
    t = text_of(get(url))
    m = re.search(r"소비자심리지수\s*\(?CCSI\)?\s*는\s*(\d{1,2})\s*월\s*중\s*([\d.]+)\s*로\s*전월\s*(?:대비\s*([\d.]+)\s*p\s*(상승|하락)|과\s*(?:동일|같))", t)
    if not m:
        raise RuntimeError(f"소비자동향조사 보도자료 요약 문장을 읽지 못함: {url}")
    if int(m.group(1)) != int(ym[5:]):
        raise RuntimeError(f"보도자료 달 불일치: 제목 {ym} / 본문 {m.group(1)}월")
    ch = 0.0 if m.group(3) is None else num(m.group(3)) * (1 if m.group(4) == "상승" else -1)
    d = re.search(r"등록일\s*(\d{4})\.(\d{2})\.(\d{2})", t)
    return {"v": num(m.group(2)), "change": ch, "released": "-".join(d.groups()) if d else now_kst().strftime("%Y-%m-%d"),
            "src": url, "title": title}


def pending(cur):
    """지금 기다리는 보도자료: (수출입, CCSI)"""
    tm = this_month()
    lt, lc = max(cur["exp"]), max(cur["ccsi"])
    return lt < ym_add(tm, -1), lc < tm and now_kst().day >= CCSI_FROM_DAY


def press_new(cur, force=False):
    """저장된 마지막 달 다음 달의 보도자료가 나왔으면 읽어 온다 → {"trade": (ym, dict) | None, "ccsi": ...}"""
    pt, pc = pending(cur)
    out = {"trade": None, "ccsi": None}
    if pt or force:
        nxt = ym_add(max(cur["exp"]), 1)
        hit = [x for x in press_trade_list() if x[0] == nxt]
        if hit:
            out["trade"] = (nxt, press_trade(*hit[0]))
    if pc or force:
        nxt = ym_add(max(cur["ccsi"]), 1)
        hit = [x for x in press_ccsi_list() if x[0] == nxt]
        if hit:
            out["ccsi"] = (nxt, press_ccsi(*hit[0]))
    return out


def check_press(cur, got):
    """보도자료 값과 저장된 값이 맞물리는지 확인 → 문제 목록"""
    bad = []
    if got["trade"]:
        ym, p = got["trade"]
        if abs(p["exp"] - p["imp"] - p["bal"]) > 0.15:
            bad.append(f"수출입 {ym}: 수출−수입 {p['exp'] - p['imp']:.1f} ≠ 무역수지 {p['bal']}")
        py = f"{int(ym[:4]) - 1}{ym[4:]}"
        for k, g in (("exp", "exp_g"), ("imp", "imp_g")):
            if py in cur[k]:
                calc = (p[k] * 1e5 / cur[k][py] - 1) * 100
                if abs(calc - p[g]) > 1.0:
                    bad.append(f"{k} {ym}: 보도자료 증감률 {p[g]:+.1f}% / 저장된 {py} 기준 {calc:+.1f}%")
    if got["ccsi"]:
        ym, p = got["ccsi"]
        pm = ym_add(ym, -1)
        if pm in cur["ccsi"] and abs(p["v"] - cur["ccsi"][pm] - p["change"]) > 0.15:
            bad.append(f"ccsi {ym}: 보도자료 전월 대비 {p['change']:+.1f} / 저장된 {pm} {cur['ccsi'][pm]} 기준 {p['v'] - cur['ccsi'][pm]:+.1f}")
    return bad


# ---------------- JSON ----------------
def load():
    if not os.path.exists(OUT):
        return None
    with open(OUT, encoding="utf-8") as f:
        return json.load(f)


def flat(doc):
    """JSON → {exp, imp, ccsi: {YYYY-MM: v}, prelim: {ym: info}, press: {ym: info}}"""
    D = doc["data"]
    t, c = D["trade"], D["ccsi"]
    return {
        "exp": dict(zip(t["months"], t["exp"])),
        "imp": dict(zip(t["months"], t["imp"])),
        "ccsi": dict(zip(c["months"], c["v"])),
        "prelim": dict(t.get("prelim", {})),
        "press": dict(c.get("press", {})),
    }


def sanity(cur):
    bad = []
    for n in ("exp", "imp"):
        s = cur[n]
        ms = sorted(s)
        if ms != months(ms[0], ms[-1]):
            bad.append(f"{n} 빠진 달 있음")
        for i, m in enumerate(ms):
            v = s[m]
            if not (1e7 <= v <= 4e8):  # 천 달러: 100억~4,000억 달러
                bad.append(f"{n} {m} 값 {v} 범위 밖")
            if i and abs(v / s[ms[i - 1]] - 1) > 0.6:
                bad.append(f"{n} {ms[i - 1]}→{m} 변동 {abs(v / s[ms[i - 1]] - 1) * 100:.0f}%")
    if sorted(cur["exp"]) != sorted(cur["imp"]):
        bad.append("수출·수입 달이 서로 다름")
    s = cur["ccsi"]
    ms = sorted(s)
    if ms != months(ms[0], ms[-1]):
        bad.append("ccsi 빠진 달 있음")
    for i, m in enumerate(ms):
        if not (30 <= s[m] <= 170):
            bad.append(f"ccsi {m} 값 {s[m]} 범위 밖")
        if i and abs(s[m] - s[ms[i - 1]]) > 25:
            bad.append(f"ccsi {ms[i - 1]}→{m} 변동 {s[m] - s[ms[i - 1]]:+.1f}")
    for m in cur.get("prelim", {}):
        if m not in cur["exp"]:
            bad.append(f"잠정 표시 {m}에 값 없음")
    return bad


def write(doc, cur):
    tm = sorted(cur["exp"])
    cm = sorted(cur["ccsi"])
    if doc is None:
        doc = {"meta": {}, "data": {}}
    doc["meta"] = {
        "id": "econ-indicators",
        "title": "경제지표 (수출입·무역수지, 소비자심리지수)",
        "source": "과거: 한국은행 경제통계시스템(ECOS) — 관세청 수출입 총괄(901Y118), 한국은행 소비자동향조사(511Y002) / "
                  "최신 달: 산업통상부 「수출입 동향」, 한국은행 「소비자동향조사 결과」 보도자료",
        "source_url": "https://ecos.bok.or.kr/",
        "basis": "수출입: 통관 기준 월별 금액(천 달러), 무역수지 = 수출 − 수입, 보도자료로 넣은 달은 잠정치(prelim) / 소비자심리지수: 월별, 장기평균 = 100",
        "as_of": max(tm[-1], cm[-1]),
        "as_of_trade": tm[-1],
        "as_of_ccsi": cm[-1],
        "updated_at": now_kst().strftime("%Y-%m-%d"),
        "schema_version": 2,
    }
    doc["data"] = {
        "trade": {"unit": "천 달러", "months": tm, "exp": [int(round(cur["exp"][m])) for m in tm],
                  "imp": [int(round(cur["imp"][m])) for m in tm], "prelim": {m: cur["prelim"][m] for m in sorted(cur["prelim"])}},
        "ccsi": {"months": cm, "v": [cur["ccsi"][m] for m in cm], "press": {m: cur["press"][m] for m in sorted(cur["press"])}},
    }
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(OUT), suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
        f.write("\n")
    os.replace(tmp, OUT)


def out(obj, code):
    print(json.dumps(obj, ensure_ascii=False))
    sys.exit(code)


def main():
    a = sys.argv[1:]
    try:
        now = this_month()
        if "--rebuild" in a:
            cur = {n: fetch(n, START[n], now) for n in SERIES}
            cur.update(prelim={}, press={})
            bad = sanity(cur)
            if bad:
                out({"mode": "rebuild", "error": "검증 실패", "problems": bad[:20]}, 2)
            write(load(), cur)
            out({"mode": "rebuild", "trade": [min(cur["exp"]), max(cur["exp"])], "ccsi": [min(cur["ccsi"]), max(cur["ccsi"])]}, 0)
        doc = load()
        if doc is None:
            raise RuntimeError("data/econ-indicators.json 없음 — 먼저 --rebuild")
        cur = flat(doc)
        lt, lc = max(cur["exp"]), max(cur["ccsi"])
        if "--backfill" in a:
            # START보다 늦게 시작하는 시계열만 앞쪽 달을 받아 붙인다. 이미 있는 달·잠정·보도자료 값은 그대로 둔다
            added = {}
            for n in SERIES:
                first = min(cur[n])
                if START[n] < first:
                    got = {m: v for m, v in fetch(n, START[n], ym_add(first, -1)).items() if m < first}
                    if months(START[n], ym_add(first, -1)) != sorted(got):
                        raise RuntimeError(f"{n} 앞쪽 달이 다 오지 않음: {len(got)}개")
                    cur[n].update(got)
                    added[n] = [min(got), max(got), len(got)]
            if not added:
                out({"mode": "backfill", "added": {}}, 1)
            bad = sanity(cur)
            if bad:
                out({"mode": "backfill", "error": "검증 실패", "problems": bad[:20]}, 2)
            write(doc, cur)
            out({"mode": "backfill", "added": added}, 0)
        if "--verify-month" in a:
            ym = a[a.index("--verify-month") + 1]
            diff = []
            for n in SERIES:
                if n != "ccsi" and ym in cur["prelim"]:
                    continue
                got = fetch(n, ym, ym).get(ym)
                if cur[n].get(ym) != got:
                    diff.append(f"{n} {ym}: 저장 {cur[n].get(ym)} / 원자료 {got}")
            out({"mode": "verify", "month": ym, "diff": diff}, 0 if not diff else 1)
        if "--check-press" in a:
            pt, pc = pending(cur)
            if not (pt or pc):
                out({"mode": "check-press", "as_of_trade": lt, "as_of_ccsi": lc, "waiting": []}, 1)
            got = press_new(cur)
            bad = check_press(cur, got)
            if bad:  # 검증 실패면 사전 점검을 통과시키지 않는다(월간 자동화 --check가 오류로 보고)
                out({"mode": "check-press", "error": "보도자료 값 검증 실패", "problems": bad}, 2)
            new = [f"{k} {v[0]}" for k, v in got.items() if v]
            out({"mode": "check-press", "as_of_trade": lt, "as_of_ccsi": lc,
                 "waiting": [k for k, w in (("trade", pt), ("ccsi", pc)) if w], "new": new}, 0 if new else 1)
        if "--check" in a:
            base_t = min([lt] + list(cur["prelim"]))  # 잠정 달이 있으면 그 달부터 ECOS 확정을 기다린다
            st = base_t if cur["prelim"] else ym_add(lt, 1)
            nt = fetch("exp", st, now) if st <= now else {}
            nt = {m: v for m, v in nt.items() if m > lt or m in cur["prelim"]}
            nc = fetch("ccsi", ym_add(lc, 1), now) if lc < now else {}
            got = press_new(cur)
            press = [f"{k} {v[0]}" for k, v in got.items() if v]
            info = {"mode": "check", "as_of_trade": lt, "as_of_ccsi": lc, "prelim": sorted(cur["prelim"]),
                    "ecos_trade": sorted(nt), "ecos_ccsi": sorted(nc), "press": press}
            out(info, 0 if (nt or nc or press) else 1)
        if "--update" in a:
            frm = ym_add(min([lt, lc] + list(cur["prelim"])), -36)
            got = {n: fetch(n, frm, now) for n in SERIES}
            if not got["exp"] or not got["ccsi"]:
                raise RuntimeError("ECOS 조회 결과가 비었습니다")
            revised, added, confirmed, mism = [], [], [], []
            merged = {n: dict(cur[n]) for n in SERIES}
            merged["prelim"], merged["press"] = dict(cur["prelim"]), dict(cur["press"])
            both = set(got["exp"]) & set(got["imp"])  # 수출·수입은 둘 다 있는 달만
            for n in SERIES:
                for m, v in sorted(got[n].items()):
                    if n != "ccsi" and m not in both:
                        continue
                    old = cur[n].get(m)
                    if n != "ccsi" and m in cur["prelim"]:
                        confirmed.append(f"{n} {m}: 잠정 {old / 1e5:.1f} → 확정 {v / 1e5:.1f}억 달러")
                    elif n == "ccsi" and m in cur["press"]:
                        if old != v:
                            mism.append(f"ccsi {m}: 보도자료 {old} / ECOS {v}")
                        confirmed.append(f"ccsi {m}: ECOS 반영 {v}")
                    elif old is None:
                        added.append(f"{n} {m}")
                    elif old != v:
                        revised.append(f"{n} {m}: {old} → {v}")
                    merged[n][m] = v
            for m in list(merged["prelim"]):
                if m in both:
                    del merged["prelim"][m]
            for m in list(merged["press"]):
                if m in got["ccsi"]:
                    del merged["press"][m]
            # 보도자료: ECOS 다음 달이 나왔으면 잠정으로 붙인다
            pr = press_new(merged, force=True)
            bad = check_press(merged, pr)
            if bad:
                out({"mode": "update", "error": "보도자료 값 검증 실패", "problems": bad}, 2)
            if pr["trade"]:
                ym, p = pr["trade"]
                merged["exp"][ym], merged["imp"][ym] = p["exp"] * 1e5, p["imp"] * 1e5
                merged["prelim"][ym] = {"src": p["src"], "released": p["released"], "title": p["title"], "by": "산업통상부"}
                added.append(f"trade {ym} (보도자료 잠정: 수출 {p['exp']} · 수입 {p['imp']} · 수지 {p['bal']:+}억 달러)")
            if pr["ccsi"]:
                ym, p = pr["ccsi"]
                merged["ccsi"][ym] = p["v"]
                merged["press"][ym] = {"src": p["src"], "released": p["released"], "title": p["title"], "by": "한국은행"}
                added.append(f"ccsi {ym} (보도자료: {p['v']}, 전월 대비 {p['change']:+})")
            bad = sanity(merged)
            if bad:
                out({"mode": "update", "error": "검증 실패", "problems": bad[:20]}, 2)
            if not (added or revised or confirmed):
                out({"mode": "update", "as_of_trade": lt, "as_of_ccsi": lc, "added": 0}, 0)
            write(doc, merged)
            out({"mode": "update", "as_of_trade": max(merged["exp"]), "as_of_ccsi": max(merged["ccsi"]),
                 "added": added, "confirmed": confirmed, "revised": revised, "press_ecos_mismatch": mism,
                 "prelim": sorted(merged["prelim"])}, 0)
        print(__doc__)
        sys.exit(2)
    except SystemExit:
        raise
    except Exception as e:  # noqa: BLE001
        out({"error": f"{type(e).__name__}: {e}"}, 2)


if __name__ == "__main__":
    main()
