"""원/달러 환율 (하나은행 매매기준율, 최종 고시) → data/usd-krw.json

원자료: 하나은행 기업뱅킹 「기간별 환율 조회」(USD, 고시회차 최종). 영업일마다 한 값.
예전 claude.ai 아티팩트 「USD/KRW 연도별 환율」의 북마크 코드가 부르던 것과 같은 조회다.

  python scripts/fx_hana.py --check                # 마지막 날짜 뒤로 새 영업일이 있으면 exit 0, 없으면 1, 오류 2
  python scripts/fx_hana.py --update               # 새 영업일을 더해 저장(겹치는 날짜는 기존 값과 같아야 함)
  python scripts/fx_hana.py --verify-month 2026-10 # 기존 달을 다시 받아 대조 (차이 0이어야 정상)

- 오늘(KST) 값은 아직 최종 고시가 아닐 수 있어 넣지 않는다. 어제까지만 넣는다.
- 기존 값과 다르게 나온 날짜가 있으면 쓰지 않고 오류로 끝낸다(--accept-revisions 로만 덮어씀).
- stdout 마지막 줄은 JSON 요약.
"""
import datetime as dt
import http.cookiejar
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
OUT = os.path.join(SITE, "data", "usd-krw.json")
KST = dt.timezone(dt.timedelta(hours=9))
PAGE = "https://biz.kebhana.com/foex/rate/index.do?menuItemId=wcfxd740_101i"
API = "https://biz.kebhana.com/foex/rate/wcfxd740_301i_01.do"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
# 조회 결과 열: 일자 | 현찰 사실 때 | 현찰 파실 때 | 송금 보내실 때 | 송금 받으실 때 | 매매기준율 | 전일대비 | 미화환산율
COL_BASE = 5


def today_kst():
    return dt.datetime.now(KST).date()


def opener():
    cj = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    op.addheaders = [("User-Agent", UA), ("Referer", PAGE)]
    op.open(PAGE, timeout=40).read()  # 세션 쿠키
    return op


def fetch_range(op, start, end):
    """start~end(포함) 영업일 → {YYYY-MM-DD: 매매기준율}. 한 달씩 나눠 조회한다."""
    out = {}
    cur = dt.date(start.year, start.month, 1)
    while cur <= end:
        nxt = dt.date(cur.year + (cur.month == 12), cur.month % 12 + 1, 1)
        s, e = max(cur, start), min(nxt - dt.timedelta(days=1), end)
        body = urllib.parse.urlencode({"inqKindCd": "1", "curCd": "USD", "inqStrDt": s.strftime("%Y%m%d"),
                                       "inqEndDt": e.strftime("%Y%m%d"), "pbldDvCd": "0"}).encode()
        raw = op.open(urllib.request.Request(API, data=body), timeout=60).read()
        html = raw.decode("cp949", errors="replace")
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S):
            cells = [re.sub(r"<[^>]+>|\s+", " ", c).strip() for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)]
            if len(cells) > COL_BASE and re.fullmatch(r"\d{4}-\d{2}-\d{2}", cells[0]):
                d = dt.date.fromisoformat(cells[0])
                if s <= d <= e:
                    out[cells[0]] = float(cells[COL_BASE].replace(",", ""))
        cur = nxt
    return out


def load():
    with open(OUT, encoding="utf-8") as f:
        return json.load(f)


def flat(doc):
    return {f"{y}-{md}": v for y, rows in doc["data"]["years"].items() for md, v in rows}


def sanity(series):
    """값 범위와 하루 변동폭을 확인한다. 문제 목록을 돌려준다."""
    bad, prev = [], None
    for d in sorted(series):
        v = series[d]
        if not (500 <= v <= 3000):
            bad.append(f"{d} 값 {v} 범위 밖")
        if prev and abs(v / series[prev] - 1) > 0.05:
            bad.append(f"{prev}→{d} 하루 변동 {abs(v / series[prev] - 1) * 100:.1f}%")
        prev = d
    return bad


def write(doc, series):
    years = {}
    for d in sorted(series):
        years.setdefault(d[:4], []).append([d[5:], series[d]])
    last = max(series)
    doc["data"]["years"] = years
    doc["meta"]["as_of"] = last
    doc["meta"]["updated_at"] = dt.datetime.now(KST).strftime("%Y-%m-%d")
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(OUT), suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
        f.write("\n")
    os.replace(tmp, OUT)


def main():
    a = sys.argv[1:]
    try:
        doc = load()
        cur = flat(doc)
        last = dt.date.fromisoformat(max(cur))
        upto = today_kst() - dt.timedelta(days=1)
        if "--verify-month" in a:
            ym = a[a.index("--verify-month") + 1]
            y, m = map(int, ym.split("-"))
            s = dt.date(y, m, 1)
            e = min(dt.date(y + (m == 12), m % 12 + 1, 1) - dt.timedelta(days=1), last)
            got = fetch_range(opener(), s, e)
            mine = {d: v for d, v in cur.items() if s.isoformat() <= d <= e.isoformat()}
            diff = [f"{d}: 저장 {mine.get(d)} / 원자료 {got.get(d)}" for d in sorted(set(got) | set(mine)) if mine.get(d) != got.get(d)]
            print(json.dumps({"mode": "verify", "month": ym, "days": len(got), "diff": diff}, ensure_ascii=False))
            sys.exit(0 if not diff else 1)
        if "--check" in a:
            if upto <= last:
                print(json.dumps({"mode": "check", "as_of": last.isoformat(), "new": 0}, ensure_ascii=False))
                sys.exit(1)
            got = fetch_range(opener(), last + dt.timedelta(days=1), upto)
            print(json.dumps({"mode": "check", "as_of": last.isoformat(), "new": len(got),
                              "latest": max(got) if got else None}, ensure_ascii=False))
            sys.exit(0 if got else 1)
        if "--update" in a:
            # 마지막 날짜 앞 2주도 다시 받아 기존 값과 대조한다
            got = fetch_range(opener(), last - dt.timedelta(days=14), upto)
            if not got:
                raise RuntimeError("하나은행 조회 결과가 비었습니다")
            changed = [f"{d}: {cur[d]} → {v}" for d, v in sorted(got.items()) if d in cur and cur[d] != v]
            if changed and "--accept-revisions" not in a:
                print(json.dumps({"mode": "update", "error": "기존 값과 다른 날짜가 있어 쓰지 않음", "changed": changed}, ensure_ascii=False))
                sys.exit(2)
            new = sorted(d for d in got if d not in cur)
            merged = dict(cur)
            merged.update(got)
            bad = sanity(merged)
            if bad:
                print(json.dumps({"mode": "update", "error": "검증 실패", "problems": bad[:20]}, ensure_ascii=False))
                sys.exit(2)
            if not new and not changed:
                print(json.dumps({"mode": "update", "as_of": last.isoformat(), "added": 0}, ensure_ascii=False))
                sys.exit(0)
            write(doc, merged)
            print(json.dumps({"mode": "update", "as_of": max(merged), "added": len(new),
                              "range": [new[0], new[-1]] if new else None, "latest": merged[max(merged)],
                              "revised": changed}, ensure_ascii=False))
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
