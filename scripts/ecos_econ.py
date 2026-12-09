"""경제지표: 한국 수출입·무역수지 + 소비자심리지수(CCSI) → data/econ-indicators.json

원자료: 한국은행 경제통계시스템(ECOS) Open API
  - 3.2.1. 수출입 총괄 (901Y118, 관세청 통관 기준) — T002 수출금액, T004 수입금액 (월, 천 달러)
  - 6.2.1. 소비자동향조사 (511Y002) — FME 소비자심리지수 / 99988 전체 (월)

  python scripts/ecos_econ.py --check                # 둘 중 하나라도 새 달이 있으면 exit 0, 없으면 1, 오류 2
  python scripts/ecos_econ.py --update               # 최근 36개월을 다시 받아 새 달을 더하고 저장
  python scripts/ecos_econ.py --verify-month 2026-10 # 기존 달을 다시 받아 대조 (차이 0이어야 정상)
  python scripts/ecos_econ.py --rebuild              # START부터 전체를 다시 받아 새로 만든다(처음 한 번)

- 인증키: 환경변수 ECOS_KEY 또는 프로젝트 폴더(site 밖) `.env`의 `ECOS_KEY=...` 한 줄.
  없으면 ECOS 공개 키 `sample`(한 번에 10건)로 10건씩 나눠 받는다. 키는 저장소에 올리지 않는다.
- 무역수지 = 수출 − 수입 (페이지에서 계산, JSON에는 수출·수입만).
- 겹치는 달의 값이 바뀌면(관세청 확정·수정) 새 값으로 쓰고 `revised`로 보고한다.
- stdout 마지막 줄은 JSON 요약.
"""
import datetime as dt
import json
import os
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
API = "https://ecos.bok.or.kr/api/StatisticSearch/{key}/json/kr/{s}/{e}/{stat}/M/{a}/{b}/{item}"
START = "2010-01"
SERIES = {
    # 이름: (통계표, 항목 경로)
    "exp": ("901Y118", "T002"),
    "imp": ("901Y118", "T004"),
    "ccsi": ("511Y002", "FME/99988"),
}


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


def fetch(name, a, b):
    """a~b(YYYY-MM, 포함) → {YYYY-MM: float}"""
    stat, item = SERIES[name]
    key = ecos_key()
    step = 10 if key == "sample" else 1000
    out, s = {}, 1
    while True:
        url = API.format(key=urllib.parse.quote(key), s=s, e=s + step - 1, stat=stat,
                         a=a.replace("-", ""), b=b.replace("-", ""), item=item)
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 market-data"})
        j = json.loads(urllib.request.urlopen(req, timeout=40).read().decode("utf-8"))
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
        total = int(body.get("list_total_count", 0))
        s += step
        if s > total:
            break
    return out


def load():
    if not os.path.exists(OUT):
        return None
    with open(OUT, encoding="utf-8") as f:
        return json.load(f)


def flat(doc):
    """JSON → {name: {YYYY-MM: v}}"""
    D = doc["data"]
    t, c = D["trade"], D["ccsi"]
    return {
        "exp": dict(zip(t["months"], t["exp"])),
        "imp": dict(zip(t["months"], t["imp"])),
        "ccsi": dict(zip(c["months"], c["v"])),
    }


def last_month(series):
    return max(series) if series else None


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
    return bad


def write(doc, cur):
    tm = sorted(cur["exp"])
    cm = sorted(cur["ccsi"])
    if doc is None:
        doc = {"meta": {}, "data": {}}
    doc["meta"] = {
        "id": "econ-indicators",
        "title": "경제지표 (수출입·무역수지, 소비자심리지수)",
        "source": "한국은행 경제통계시스템(ECOS) — 관세청 수출입 총괄(901Y118), 한국은행 소비자동향조사(511Y002)",
        "source_url": "https://ecos.bok.or.kr/",
        "basis": "수출입: 통관 기준 월별 금액(천 달러), 무역수지 = 수출 − 수입 / 소비자심리지수: 월별, 장기평균 = 100",
        "as_of": max(tm[-1], cm[-1]),
        "as_of_trade": tm[-1],
        "as_of_ccsi": cm[-1],
        "updated_at": dt.datetime.now(KST).strftime("%Y-%m-%d"),
        "schema_version": 1,
    }
    doc["data"] = {
        "trade": {"unit": "천 달러", "months": tm, "exp": [int(cur["exp"][m]) for m in tm], "imp": [int(cur["imp"][m]) for m in tm]},
        "ccsi": {"months": cm, "v": [cur["ccsi"][m] for m in cm]},
    }
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(OUT), suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
        f.write("\n")
    os.replace(tmp, OUT)


def this_month():
    return dt.datetime.now(KST).strftime("%Y-%m")


def main():
    a = sys.argv[1:]
    try:
        now = this_month()
        if "--rebuild" in a:
            cur = {n: fetch(n, START, now) for n in SERIES}
            bad = sanity(cur)
            if bad:
                print(json.dumps({"mode": "rebuild", "error": "검증 실패", "problems": bad[:20]}, ensure_ascii=False))
                sys.exit(2)
            write(load(), cur)
            print(json.dumps({"mode": "rebuild", "trade": [min(cur["exp"]), max(cur["exp"])],
                              "ccsi": [min(cur["ccsi"]), max(cur["ccsi"])]}, ensure_ascii=False))
            sys.exit(0)
        doc = load()
        if doc is None:
            raise RuntimeError("data/econ-indicators.json 없음 — 먼저 --rebuild")
        cur = flat(doc)
        lt, lc = last_month(cur["exp"]), last_month(cur["ccsi"])
        if "--verify-month" in a:
            ym = a[a.index("--verify-month") + 1]
            diff = []
            for n in SERIES:
                got = fetch(n, ym, ym).get(ym)
                if cur[n].get(ym) != got:
                    diff.append(f"{n} {ym}: 저장 {cur[n].get(ym)} / 원자료 {got}")
            print(json.dumps({"mode": "verify", "month": ym, "diff": diff}, ensure_ascii=False))
            sys.exit(0 if not diff else 1)
        if "--check" in a:
            nt = fetch("exp", ym_add(lt, 1), now) if lt < now else {}
            nc = fetch("ccsi", ym_add(lc, 1), now) if lc < now else {}
            new = sorted(nt) + sorted(nc)
            print(json.dumps({"mode": "check", "as_of_trade": lt, "as_of_ccsi": lc,
                              "new_trade": sorted(nt), "new_ccsi": sorted(nc)}, ensure_ascii=False))
            sys.exit(0 if new else 1)
        if "--update" in a:
            frm = ym_add(min(lt, lc), -36)
            got = {n: fetch(n, frm, now) for n in SERIES}
            if not got["exp"] or not got["ccsi"]:
                raise RuntimeError("ECOS 조회 결과가 비었습니다")
            revised, added = [], []
            merged = {n: dict(cur[n]) for n in SERIES}
            for n in SERIES:
                for m, v in sorted(got[n].items()):
                    if m in cur[n] and cur[n][m] != v:
                        revised.append(f"{n} {m}: {cur[n][m]} → {v}")
                    elif m not in cur[n]:
                        added.append(f"{n} {m}")
                    merged[n][m] = v
            # 수출·수입은 둘 다 있는 달만
            both = set(merged["exp"]) & set(merged["imp"])
            merged["exp"] = {m: v for m, v in merged["exp"].items() if m in both}
            merged["imp"] = {m: v for m, v in merged["imp"].items() if m in both}
            bad = sanity(merged)
            if bad:
                print(json.dumps({"mode": "update", "error": "검증 실패", "problems": bad[:20]}, ensure_ascii=False))
                sys.exit(2)
            if not added and not revised:
                print(json.dumps({"mode": "update", "as_of_trade": lt, "as_of_ccsi": lc, "added": 0}, ensure_ascii=False))
                sys.exit(0)
            write(doc, merged)
            print(json.dumps({"mode": "update", "as_of_trade": max(merged["exp"]), "as_of_ccsi": max(merged["ccsi"]),
                              "added": added, "revised": revised}, ensure_ascii=False))
            sys.exit(0)
        print(__doc__)
        sys.exit(2)
    except SystemExit:
        raise
    except Exception as e:  # noqa: BLE001
        print(json.dumps({"error": f"{type(e).__name__}: {e}"}, ensure_ascii=False))
        sys.exit(2)


if __name__ == "__main__":
    main()
