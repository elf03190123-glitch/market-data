"""국제선 유류할증료 (한국 출발) → data/fuel-surcharge.json

원자료는 주간 브리프 저장소(elf03190123-glitch/weekly-travel-brief)의 data/brief-data.json
`fuelTab`(대한항공·아시아나)·`fuelTabTrn`(트리니티항공)이다. 그 저장소에서 유류할증료 자료가
반영되면(fuel-inbox → fuel.yml) 이 스크립트가 같은 값을 Pages용 JSON으로 옮긴다.
값을 새로 찾거나 고치지 않는다 — 브리프 탭이 기준이다.

  python scripts/fuel_sync.py --check            # 브리프 값이 Pages와 다르면 exit 0, 같으면 1, 오류 2
  python scripts/fuel_sync.py --update           # 다르면 data/fuel-surcharge.json 갱신
  python scripts/fuel_sync.py --update --src F   # 원격 대신 로컬 brief-data.json 사용

연도: 브리프 탭(fuelTab)은 한 해만 담고, 다음 해 공지는 fuelTabNext(·fuelTabTrnNext)에 따로 쌓인다
(2026-12-16, 2027년 1월분부터). 이 JSON은 `data.years["YYYY"]`로 해마다 따로 쌓고, 원자료에 있는
연도만 바꿔 쓴다(다른 해는 그대로 둔다). 화면은 연도 탭으로 고른다.
stdout 마지막 줄은 JSON 요약.
"""
import datetime as dt
import json
import os
import re
import sys
import tempfile
import urllib.request

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:  # noqa: BLE001
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.dirname(HERE)
OUT = os.path.join(SITE, "data", "fuel-surcharge.json")
REPO = "elf03190123-glitch/weekly-travel-brief"
RAW_URL = f"https://raw.githubusercontent.com/{REPO}/main/data/brief-data.json"
SRC_PAGE = f"https://github.com/{REPO}/tree/main/fuel-sources"
KST = dt.timezone(dt.timedelta(hours=9))
# 메일 주소 형식 문자열은 어떤 것도 결과물에 넣지 않는다(공개 저장소)
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
# 회사 브랜드 표기도 넣지 않는다(EJ 2026-12-06). 원자료 문구에 있으면 지운다
BRAND_RE = re.compile(r"\s*AVIAREPS(\s+Korea)?\s*", re.I)


def unbrand(t):
    return BRAND_RE.sub(" ", t or "").strip()


# 고객사·계정 기준 표현은 넣지 않는다(EJ 2026-12-06). 구간은 거리·도시·국가로만 설명한다
CLIENT_RE = re.compile(r"고객사|계정")

# 구간별 대표 국가 표시용 (도시 이름의 괄호 앞부분 기준). 새 도시가 나오면 여기에 더한다
CITY_COUNTRY = {}
for _country, _cities in {
    "중국": "선양 칭다오 다롄 연길 옌지 상하이 베이징 톈진 창사 난징 항저우 광저우 시안 선전 샤먼 지난 다싱 린이 원저우 우한 장자제 윈청 하이라얼 후허하오터 싼야 하이커우 난닝",
    "홍콩": "홍콩", "마카오": "마카오",
    "일본": "후쿠오카 나고야 도쿄 오사카 삿포로 오키나와 사가 오이타 구마모토 가고시마 고베 아사히카와",
    "대만": "타이베이 가오슝", "몽골": "울란바토르",
    "필리핀": "마닐라 세부 칼리보 클락", "베트남": "하노이 다낭 호찌민 호치민 나트랑 푸꾸옥",
    "태국": "방콕 치앙마이 푸껫 푸켓", "싱가포르": "싱가포르", "미얀마": "양곤",
    "말레이시아": "쿠알라룸푸르 코타키나발루", "캄보디아": "프놈펜", "라오스": "비엔티안",
    "괌": "괌", "인도": "델리", "네팔": "카트만두", "키르기스스탄": "비슈케크",
    "인도네시아": "자카르타 덴파사르 발리", "러시아": "모스크바", "아랍에미리트": "두바이",
    "튀르키예": "이스탄불", "호주": "브리즈번 시드니", "뉴질랜드": "오클랜드",
    "미국": "호놀룰루 로스앤젤레스 라스베가스 샌프란시스코 시애틀 뉴욕 댈러스 보스턴 시카고 애틀랜타 워싱턴",
    "캐나다": "밴쿠버 토론토", "영국": "런던", "네덜란드": "암스테르담", "프랑스": "파리",
    "독일": "프랑크푸르트", "이탈리아": "밀라노 로마", "오스트리아": "비엔나", "스페인": "마드리드 바르셀로나",
    "헝가리": "부다페스트", "체코": "프라하", "스위스": "취리히", "포르투갈": "리스본", "크로아티아": "자그레브",
    "브라질": "상파울루",
}.items():
    for _c in _cities.split():
        CITY_COUNTRY[_c] = _country


def city_base(c):
    return re.split(r"[(（]", c, maxsplit=1)[0].strip()


# 대표 도시는 주요 노선 도시를 먼저 고른다(같은 순위면 데이터 순서). 출발지 표기(…발)가 붙은 변형은 뒤로
MAJOR = ("도쿄 오사카 후쿠오카 상하이 베이징 홍콩 타이베이 방콕 마닐라 세부 하노이 다낭 싱가포르 쿠알라룸푸르 "
         "호찌민 호치민 발리 덴파사르 자카르타 괌 호놀룰루 두바이 이스탄불 로스앤젤레스 런던 파리 뉴욕 시드니 "
         "샌프란시스코 프랑크푸르트 로마 바르셀로나 시카고 토론토 상파울루 칭다오 광저우 푸켓 푸껫").split()


def _rank(c):
    b = city_base(c)
    return (1 if "발)" in c else 0, MAJOR.index(b) if b in MAJOR else len(MAJOR))


def describe(cities, unmapped):
    """대표 도시 1곳(주요 도시 순 첫 번째, EJ 2026-12-06)과 국가 목록(주요 도시 순)."""
    real = sorted([c for c in cities if not c.startswith("(")], key=_rank)
    countries, reps, seen = [], [], set()
    for c in real:
        k = CITY_COUNTRY.get(city_base(c))
        if k is None:
            unmapped.append(c)
        elif k not in countries:
            countries.append(k)
    for c in real:
        k = CITY_COUNTRY.get(city_base(c), c)
        if k not in seen and len(reps) < 1:
            reps.append(c)
            seen.add(k)
    for c in real:
        if len(reps) >= 1:
            break
        if c not in reps:
            reps.append(c)
    return reps, countries


def band_label(kind, band):
    if kind == "ke":
        return band[:-1] + "마일 이상" if band.endswith("~") else band + "마일"
    t = band.replace(" 미만", "마일 미만").replace(" 이상", "마일 이상")
    return t if "마일" in t else t + "마일"


def out(obj, code):
    print(json.dumps(obj, ensure_ascii=False))
    sys.exit(code)


def load_source(src):
    if src:
        with open(src, encoding="utf-8") as f:
            return json.load(f)
    req = urllib.request.Request(RAW_URL, headers={"User-Agent": "market-data-fuel-sync", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))


def month_key(year, label):
    m = re.fullmatch(r"\s*(\d{1,2})월\s*", label or "")
    if not m:
        raise ValueError(f"월 표기를 읽지 못함: {label!r}")
    return f"{int(year):04d}-{int(m.group(1)):02d}"


def check_vals(vals, n, where):
    if not isinstance(vals, list) or len(vals) != n:
        raise ValueError(f"{where}: 값 개수 {len(vals) if isinstance(vals, list) else '?'} ≠ 월 수 {n}")
    for v in vals:
        if v is not None and (not isinstance(v, (int, float)) or v < 0 or v > 3_000_000):
            raise ValueError(f"{where}: 범위 밖 값 {v!r}")
    return [None if v is None else int(round(v)) for v in vals]


def last_month(months, rows):
    idx = -1
    for r in rows:
        for i, v in enumerate(r["vals"]):
            if v is not None:
                idx = max(idx, i)
    return months[idx] if idx >= 0 else None


def carrier(tab, kind):
    year = str(tab["year"])
    months = [month_key(year, m["m"]) for m in tab["months"]]
    n = len(months)
    if n != 12:
        raise ValueError(f"{kind}: 월 수 {n} (12여야 함)")
    zones, unmapped = [], []
    for z in tab["zones"]:
        cities = z.get("cities", [])
        reps, countries = describe(cities, unmapped)
        zones.append({
            "key": z.get("k") or z["band"], "band": z["band"], "label": band_label(kind, z["band"]),
            "cities": cities, "reps": reps, "countries": countries,
            "vals": check_vals(z["vals"], n, f"{kind}.zones.{z['band']}"),
        })
    res = {
        "name": {"ke": "대한항공", "trn": "트리니티항공"}[kind],
        "source_name": unbrand(tab.get("srcName", "")),
        "source_note": " · ".join(unbrand(x) for x in tab.get("src", []) if x),
        "cycle": unbrand(tab.get("cycle", "")),
        "months": months,
        "roe": [m.get("roe") for m in tab["months"]],
        "level": [m.get("lvl") for m in tab["months"]],
        "zones": zones,
        "zone_note": unbrand(tab.get("zoneNote", "")),
        "as_of": last_month(months, zones),
        "unmapped_cities": sorted(set(unmapped)),
    }
    return year, res


def build(brief):
    """[(year, entry), …] — 브리프 탭(fuelTab·fuelTabTrn)과, 있으면 다음 해 탭(fuelTabNext·fuelTabTrnNext).
    다음 해 탭(2026-12-16 EJ: 2027년 1월분을 같은 페이지 새 연도 탭으로)은 브리프 화면의 연도 전환 전까지 따로 쌓인다."""
    ke_tab = brief.get("fuelTab")
    if not ke_tab:
        raise ValueError("brief-data.json에 fuelTab이 없음")
    res = [build_year(ke_tab, brief.get("fuelTabTrn"))]
    if brief.get("fuelTabNext"):
        y, e, a = build_year(brief["fuelTabNext"], brief.get("fuelTabTrnNext"))
        if int(y) != int(res[0][0]) + 1:
            raise ValueError(f"fuelTabNext 연도 {y}가 fuelTab 다음 해가 아님")
        res.append((y, e, a))
    return res


def build_year(ke_tab, trn_tab):
    year, ke = carrier(ke_tab, "ke")
    entry = {"ke": ke}
    # 아시아나: 계정별 최신 한 달 값만 있다(월별 추이 없음). 2026-12-17 대한항공 통합 — 다음 해 탭에는 없다
    oz = ke_tab.get("oz") or {}
    if oz or ke_tab.get("accounts"):
        entry["oz"] = {
            "name": "아시아나항공",
            "month": month_key(year, oz["m"]) if oz.get("m") else None,
            "roe": oz.get("roe"),
            "places": [{"place": a["acc"], "value": None if a.get("oz") is None else int(a["oz"])}
                       for a in ke_tab.get("accounts", [])],
        }
    if trn_tab:
        y2, trn = carrier(trn_tab, "trn")
        if y2 != year:
            raise ValueError(f"대한항공({year})·트리니티({y2}) 탭 연도가 다름 — 연도 전환은 사람이 정한다")
        # 트리니티 달러 환산은 대한항공 탭과 같은 월별 ROE를 쓴다(원 탭 주석)
        trn["roe"] = list(ke["roe"])
        entry["trn"] = trn
    entry["source_updated"] = ke_tab.get("updated", "")
    as_of = max(x for x in [ke["as_of"], entry.get("trn", {}).get("as_of")] if x)
    return year, entry, as_of


def load_existing():
    if not os.path.exists(OUT):
        return None
    with open(OUT, encoding="utf-8") as f:
        return json.load(f)


def compose(existing, built):
    years = dict((existing or {}).get("data", {}).get("years", {}))
    for year, entry, _ in built:
        years[year] = entry
    as_of = max(max(x for x in [v["ke"]["as_of"], (v.get("trn") or {}).get("as_of")] if x)
                for v in years.values())
    meta = {
        "id": "fuel-surcharge",
        "title": "국제선 유류할증료 (한국 출발)",
        "source": "대한항공·아시아나항공·트리니티항공 한국 출발 국제선 유류할증료 공지 (주간 트래블 브리프 유류할증료 탭)",
        "source_url": SRC_PAGE,
        "basis": "한국 출발 편도, 발권일 기준, 원화(달러 환산은 IATA ROE)",
        "as_of": as_of,
        "updated_at": dt.datetime.now(KST).strftime("%Y-%m-%d"),
        "schema_version": 1,
    }
    return {"meta": meta, "data": {"years": dict(sorted(years.items()))}}


def main():
    args = sys.argv[1:]
    src = None
    if "--src" in args:
        src = args[args.index("--src") + 1]
    mode = "check" if "--check" in args else "update" if "--update" in args else None
    if not mode:
        print(__doc__)
        sys.exit(2)
    try:
        brief = load_source(src)
        built = build(brief)
        existing = load_existing()
        old_years = (existing or {}).get("data", {}).get("years", {})
        changed_years = [y for y, e, _ in built if old_years.get(y) != e]
        changed = bool(changed_years)
        info = {"mode": mode, "years": [y for y, _, _ in built], "changed_years": changed_years,
                "source_as_of": max(a for _, _, a in built),
                "pages_as_of": (existing or {}).get("meta", {}).get("as_of"), "changed": changed}
        if mode == "check":
            out(info, 0 if changed else 1)
        if not changed:
            out({**info, "written": False}, 0)
        doc = compose(existing, built)
        text = json.dumps(doc, ensure_ascii=False, separators=(",", ":"))
        if EMAIL_RE.search(text):
            raise ValueError("결과물에 메일 주소 형식 문자열이 있음 — 쓰지 않음")
        if re.search(r"AVIAREPS", text, re.I):
            raise ValueError("결과물에 회사 브랜드 표기가 있음 — 쓰지 않음")
        if CLIENT_RE.search(text):
            raise ValueError("결과물에 고객사·계정 표현이 있음 — 쓰지 않음")
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(OUT), suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        os.replace(tmp, OUT)
        out({**info, "written": True, "as_of": doc["meta"]["as_of"]}, 0)
    except Exception as e:  # noqa: BLE001
        out({"mode": mode, "error": f"{type(e).__name__}: {e}"}, 2)


if __name__ == "__main__":
    main()
