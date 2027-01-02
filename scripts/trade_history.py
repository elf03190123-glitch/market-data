"""1948–2000년 한국 수출입(경제지표 보드 04 탭) → data/trade-history.json

자료
- 월별 1969-01~2000-12, 연간 1956~2000: 한국무역협회 K-stat 「수출입 총괄」(관세청 통관 기준, 천 달러)
  https://stat.kita.net/stat/kts/sum/SumImpExpTotalList.screen — 화면이 부르는 조회(SumImpExpTotalListWorker.screen)를 그대로 쓴다.
  K-stat 월별은 1969년 1월부터(그 전 해는 0으로 나옴), 연간은 1956년부터 있다.
- 연간 1948~1955: 한국은행 ECOS 「9.1.3.4/9.1.3.5 국제 주요국 수출·수입(통관기준)」(902Y012·902Y013, 한국, IMF 통계, 백만 달러)

검사(하나라도 어긋나면 쓰지 않음)
- K-stat 2000-01~2001-12 월별 = 지금 보드의 ECOS 「수출입 총괄」(data/econ-indicators.json) 값과 천 달러까지 같음
- 1969~2000 해마다 월별 합계와 K-stat 연간 값 차이 5천 달러 이하(반올림), 달 빠짐·0 없음, 무역수지 = 수출 − 수입
- 1956년 IMF 값과 K-stat 연간 값 차이 1.5백만 달러 이하

옛 통계라 바뀌지 않으므로 자동화 없이 한 번 만든다. 다시 만들 때: python -I scripts/trade_history.py
"""
import http.cookiejar
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "trade-history.json"
ECON = ROOT / "data" / "econ-indicators.json"
KITA_PAGE = "https://stat.kita.net/stat/kts/sum/SumImpExpTotalList.screen"
KITA_API = "https://stat.kita.net/stat/kts/sum/SumImpExpTotalListWorker.screen"
ECOS = "https://ecos.bok.or.kr/api/StatisticSearch/sample/json/kr/1/10/{stat}/A/{a}/{b}/KR"
M_START, END = 1969, 2000
IMF_FROM, KITA_ANNUAL_FROM = 1948, 1956


def kita_session():
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    op.addheaders = [("User-Agent", "Mozilla/5.0"), ("Referer", KITA_PAGE)]
    page = op.open(KITA_PAGE, timeout=30).read().decode("utf-8", "replace")
    # 화면 숨은 칸(최근 자료 달 s_yy·s_mm·s_yymm)을 그대로 보내야 연간 목록이 온다
    op.hidden = {k: (re.search(r'name="%s"[^>]*value="([^"]*)"' % k, page) or re.search(r'value="([^"]*)"[^>]*name="%s"' % k, page)).group(1)
                 for k in ("s_yy", "s_mm", "s_yymm")}
    return op


def kita(op, period, year=""):
    d = {"event_udap": "Search", "searchType": "SHEET", "pageNum": "1", "viewType": "SHEET", "chartType": "bar",
         "p_field": "금액", "p_measure": "1000", "s_cond_period_gb": period, "s_year": year, "s_month": "12",
         "s_trade_gb": "s_suji", "s_measure": "1000", "s_monthsum_gb": "1" if period == "MONTH" else "",
         "s_sort": "THIS_EXP_AMT", "s_sort_val": "DESC", "listCount": "1000", "pie_legend": "Imp", **op.hidden}
    r = op.open(KITA_API, urllib.parse.urlencode(d).encode(), timeout=30).read().decode("utf-8", "replace")
    # 열: 순번, 연도(또는 월), 수출, 수출 증감률, 수입, 수입 증감률, 무역수지
    return [re.findall(r"CDATA\[([^\]]*)\]", tr) for tr in re.findall(r"<TR>(.*?)</TR>", r, re.S)]


def ecos_imf(stat):
    d = json.loads(urllib.request.urlopen(ECOS.format(stat=stat, a=IMF_FROM, b=KITA_ANNUAL_FROM), timeout=30).read())
    return {int(r["TIME"]): float(r["DATA_VALUE"]) for r in d["StatisticSearch"]["row"]}


def main():
    errs = []
    op = kita_session()
    ann = {}
    for r in kita(op, "YEAR"):
        ann[int(r[1])] = (int(r[2]), int(r[4]), int(r[6]))
    months, exp, imp = [], [], []
    overlap = {}
    for y in range(M_START, 2002):
        rows = {int(r[1]): (int(r[2]), int(r[4]), int(r[6])) for r in kita(op, "MONTH", str(y))}
        time.sleep(1.0)
        if sorted(rows) != list(range(1, 13)):
            errs.append(f"{y}: 달 빠짐 {sorted(rows)}")
            continue
        for m in range(1, 13):
            e, i, b = rows[m]
            if e <= 0 or i <= 0:
                errs.append(f"{y}-{m:02d}: 0 또는 빈 값")
            if e - i != b:
                errs.append(f"{y}-{m:02d}: 무역수지 ≠ 수출 − 수입")
            key = f"{y}-{m:02d}"
            if y <= END:
                months.append(key); exp.append(e); imp.append(i)
            if y >= 2000:
                overlap[key] = (e, i)
        se, si = sum(v[0] for v in rows.values()), sum(v[1] for v in rows.values())
        if y in ann and (abs(se - ann[y][0]) > 5 or abs(si - ann[y][1]) > 5):
            errs.append(f"{y}: 월 합계와 연간 값 차이 수출 {se - ann[y][0]} 수입 {si - ann[y][1]}")
    # 지금 보드(ECOS)와 겹치는 24개월
    T = json.loads(ECON.read_text(encoding="utf-8"))["data"]["trade"]
    em = {m: (e, i) for m, e, i in zip(T["months"], T["exp"], T["imp"])}
    for k, v in overlap.items():
        if em.get(k) != v:
            errs.append(f"{k}: K-stat {v} ≠ ECOS {em.get(k)}")
    ie, ii = ecos_imf("902Y012"), ecos_imf("902Y013")
    if abs(ie[KITA_ANNUAL_FROM] * 1000 - ann[KITA_ANNUAL_FROM][0]) > 1500 or abs(ii[KITA_ANNUAL_FROM] * 1000 - ann[KITA_ANNUAL_FROM][1]) > 1500:
        errs.append(f"1956: IMF {ie[1956]}/{ii[1956]} 백만 달러 vs K-stat {ann[1956][:2]} 천 달러")
    years = list(range(IMF_FROM, END + 1))
    miss = [y for y in years if (y < KITA_ANNUAL_FROM and (y not in ie or y not in ii)) or (y >= KITA_ANNUAL_FROM and y not in ann)]
    if miss:
        errs.append(f"연간 값 빠짐: {miss}")
    if errs:
        print("검사 실패 — 쓰지 않음:\n  " + "\n  ".join(errs[:30]))
        sys.exit(2)
    a_exp = [round(ie[y] * 1000) if y < KITA_ANNUAL_FROM else ann[y][0] for y in years]
    a_imp = [round(ii[y] * 1000) if y < KITA_ANNUAL_FROM else ann[y][1] for y in years]
    a_src = ["imf" if y < KITA_ANNUAL_FROM else "kita" for y in years]
    doc = {
        "meta": {
            "id": "trade-history", "title": "한국 수출입 1948–2000", "schema_version": 1,
            "updated_at": date.today().isoformat(),
            "basis": "관세청 통관 기준, 천 달러. 월별 1969-01~2000-12, 연간 1948~2000(1948~1955년은 IMF 통계, 백만 달러 단위를 천 달러로 옮김)",
            "sources": {
                "kita": {"name": "한국무역협회 K-stat 「수출입 총괄」", "url": KITA_PAGE},
                "imf": {"name": "한국은행 ECOS 「국제 주요국 수출·수입(통관기준)」(IMF)", "url": "https://ecos.bok.or.kr/"},
            },
            "checks": "K-stat 2000-01~2001-12 월별 = ECOS 수출입 총괄(천 달러까지 같음) · 월 합계 = 연간(±5천 달러) · 1956년 IMF = K-stat(±1.5백만 달러)",
        },
        "data": {
            "unit": "천 달러", "months": months, "exp": exp, "imp": imp,
            "annual": {"years": years, "exp": a_exp, "imp": a_imp, "src": a_src},
        },
    }
    OUT.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"썼음 {OUT.name}: 월별 {months[0]}~{months[-1]} {len(months)}개월, 연간 {years[0]}~{years[-1]}, ECOS 겹침 {len(overlap)}개월 일치")


if __name__ == "__main__":
    main()
