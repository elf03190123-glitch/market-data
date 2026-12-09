"""한국관광공사 「전체국가통계」 xlsx(입국 시트, 국적별 방한 입국자) → data/korea-inbound.json

사용:
  python kto_inbound.py --check                  # RAW 폴더에 새 달 xlsx가 있으면 exit 0 / 없으면 1(데이터랩에 새 달이 게시됐으면 needs_xlsx) / 2 오류
  python kto_inbound.py --update [--xlsx F]      # RAW 폴더의 가장 최근 xlsx(또는 F)로 JSON 갱신

원자료 xlsx는 데이터랩 로그인 후에만 받을 수 있어 스크립트가 내려받지 않는다. EJ가 받아
RAW 폴더(projects/market-data/data/kto-inbound/)에 kto-inbound-YYYYMM.xlsx 이름으로 둔다.
  python kto_inbound.py --verify-month YYYY-MM [--xlsx F]   # 그 달 값을 xlsx와 대조 (차이 0이면 exit 0)
  공통 옵션: --raw-dir DIR  받은 xlsx 보관 폴더 (기본: 저장소 밖 ../../data/kto-inbound)

검증(하나라도 틀리면 쓰지 않음):
  - 전체 = 외래객 + 교포, 외래객 = 5개 지역 + 무국적, 아시아 = 국가 합 + 중동, 각 지역 = 소속 국가 합 (매월, 5명 넘게 다르면 실패)
  - 완결 연도 월 합 = 연간 값 (2015~)
  - 기존 JSON과 겹치는 달 값이 바뀌면 revised로 보고(관광공사 수정치, 공식 통계 수정은 정상)
  - 전체 입국자 월 5천~400만, 출력에 메일 주소 형식 문자열 0건
stdout 마지막 줄은 항상 JSON 요약 한 줄. 표준 라이브러리만 쓴다.
"""
import datetime
import json
import os
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:  # noqa: BLE001
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.dirname(HERE)
JSON_PATH = os.path.join(SITE, "data", "korea-inbound.json")
DEFAULT_RAW = os.path.normpath(os.path.join(SITE, "..", "data", "kto-inbound"))
BASE = "https://datalab.visitkorea.or.kr"
SOURCE_URL = BASE + "/datalab/portal/ts/getEntcnyFrgnCust2Form.do"
MONTH_FROM = "2015-01"
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
      "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
REGIONS = {"ASIA": "아시아", "Middle East Asia": "중동", "Americas": "미주",
           "Europe": "구주", "Oceania": "대양주", "AFRICA": "아프리카"}
TOP = ["아시아", "미주", "구주", "대양주", "아프리카"]  # 중동은 원자료에서 아시아 안의 하위 지역


def arg(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv and sys.argv.index(name) + 1 < len(sys.argv) else default


def done(out, code):
    print(json.dumps(out, ensure_ascii=False))
    sys.exit(code)


# ---------------- 새 달 확인 · 원자료 찾기 ----------------
# 「전체국가통계」 xlsx는 데이터랩 로그인 후에만 받을 수 있다 → 자동으로 받지 않는다(EJ가 받아 RAW 폴더에 둠).
# 새 달이 게시됐는지는 데이터랩 「방한 외래관광객」 화면이 쓰는 공개 조회(로그인 없음, 성별 합계)로 확인한다.
FORM_URL = BASE + "/datalab/portal/ts/getEntcnyFrgnCust2Form.do"
GRID_URL = BASE + "/visualize/getGridData.do"


def portal_total(ym):
    """데이터랩에 그 달 전체 입국자가 게시돼 있으면 합계(남+여+승무원), 없으면 None."""
    import http.cookiejar
    import urllib.parse
    jar = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    op.addheaders = [("User-Agent", "Mozilla/5.0")]
    op.open(FORM_URL, timeout=60).read()
    y, m = ym[:4], ym[5:]
    body = urllib.parse.urlencode({"BASE_YM1": y + m, "BASE_YM2": y + m, "srchBgngYear": y, "srchEndYear": y,
                                   "srchBgngMm": m, "srchEndMm": m, "srchAreaDate": "1",
                                   "qid": "TS_01_16_005_New", "adminYn": ""}).encode()
    req = urllib.request.Request(GRID_URL, data=body, headers={"Referer": FORM_URL, "X-Requested-With": "XMLHttpRequest",
                                                              "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8"})
    data = json.loads(op.open(req, timeout=60).read().decode("utf-8") or "{}")
    rows = [r for r in data.get("list", []) if r.get("CTNN_NM") == "대륙전체" and r.get("BASE_DATE") == y + m
            and r.get("SEX_CD") in ("남성", "여성", "승무원")]
    tot = sum(r.get("QTY") or 0 for r in rows)
    return int(tot) if rows and tot > 0 else None


def newest_xlsx(raw_dir):
    """RAW 폴더의 kto-inbound-YYYYMM.xlsx 중 가장 최근 달 → (YYYY-MM, 경로) 또는 (None, None)."""
    best = (None, None)
    if os.path.isdir(raw_dir):
        for fn in os.listdir(raw_dir):
            m = re.fullmatch(r"kto-inbound-(\d{4})(\d{2})\.xlsx", fn)
            if m and (best[0] is None or f"{m[1]}-{m[2]}" > best[0]):
                best = (f"{m[1]}-{m[2]}", os.path.join(raw_dir, fn))
    return best


# ---------------- xlsx 읽기 ----------------
def read_sheets(path):
    z = zipfile.ZipFile(path)
    ss = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", NS):
            ss.append("".join(t.text or "" for t in si.iter("{%s}t" % NS["m"])))
    wb = ET.fromstring(z.read("xl/workbook.xml"))
    rels = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
    out = {}
    for s in wb.find("m:sheets", NS):
        t = rels[s.get("{%s}id" % NS["r"])].lstrip("/")
        t = t if t.startswith("xl/") else "xl/" + t
        rows = []
        for row in ET.fromstring(z.read(t)).iter("{%s}row" % NS["m"]):
            r = {}
            for c in row.findall("m:c", NS):
                ci = 0
                for ch in re.match(r"[A-Z]+", c.get("r")).group():
                    ci = ci * 26 + ord(ch) - 64
                v = c.find("m:v", NS)
                typ = c.get("t")
                if typ == "s" and v is not None:
                    val = ss[int(v.text)]
                elif typ == "inlineStr":
                    val = "".join(x.text or "" for x in c.iter("{%s}t" % NS["m"]))
                elif v is not None and v.text is not None:
                    try:
                        fv = float(v.text)
                        val = int(fv) if fv.is_integer() else fv
                    except (ValueError, TypeError):
                        val = v.text
                else:
                    val = None
                r[ci - 1] = val
            rows.append([r.get(i) for i in range(max(r) + 1)] if r else [])
        out[s.get("name")] = rows
    return out


def num(v):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    return int(round(v))


def parse(path):
    """→ {months, years, rows:[{k 구분, r 지역, n 국가, e 영문, m[], y[]}], warns}"""
    sheets = read_sheets(path)
    name = next((k for k in sheets if "입" in k), None)
    if not name:
        raise RuntimeError(f"입국 시트가 없음: {list(sheets)}")
    rows = sheets[name]
    head = next((r for r in rows[:8] if any(re.fullmatch(r"\d{4}\.\d{1,2}월", str(x or "")) for x in r)), None)
    if not head:
        raise RuntimeError("머리글 행(YYYY.M월)을 찾지 못함 — 원자료 양식 변경?")
    hi = rows.index(head)
    months, years = {}, {}
    for i, h in enumerate(head):
        h = str(h or "")
        m = re.fullmatch(r"(\d{4})\.(\d{1,2})월", h)
        y = re.fullmatch(r"(\d{4})년", h)
        if m:
            months[f"{m[1]}-{int(m[2]):02d}"] = i
        elif y:
            years[y[1]] = i
    total = next((r for r in rows if r and r[0] == "G.TOTAL"), None)
    if not total:
        raise RuntimeError("G.TOTAL 행이 없음")
    cell = lambda r, i: num(r[i]) if i < len(r) else None  # noqa: E731
    data_months = [m for m in sorted(months) if cell(total, months[m]) is not None]
    out_months = [m for m in data_months if m >= MONTH_FROM]
    full_years = [y for y in sorted(years) if f"{y}-12" in data_months or int(y) < 1998]

    recs, region = [], None
    for r in rows[hi + 1:]:
        if not r or not any(x not in (None, "") for x in r[:2]):
            continue
        en, ko = (r + [None, None])[:2]
        if en == "G.TOTAL":
            kind, ko_name, reg = "합계", "전체", ""
        elif en == "Foreign Visitors":
            kind, ko_name, reg = "합계", "외래객(교포 제외)", ""
        elif en == "Overseas Korean":
            kind, ko_name, reg = "합계", "교포", ""
        elif en in REGIONS:
            region = REGIONS[en]
            kind, ko_name, reg = "지역", region, region
        elif en == "Stateless":
            kind, ko_name, reg, region = "국가", "무국적", "기타", None
        elif en is None and ko:
            kind, ko_name, reg = "소계", str(ko).strip(), region
        elif str(en).startswith("(") or str(ko or "").startswith("("):
            kind, ko_name, reg = "세부", str(ko).strip().strip("()"), region
        elif region and ko:
            kind, ko_name, reg = "국가", str(ko).strip(), region
        else:
            continue
        if en == "others":
            continue
        recs.append({"k": kind, "r": reg, "n": ko_name, "e": re.sub(r"\s+", " ", str(en or "")).strip(),
                     "m": [cell(r, months[m]) for m in out_months],
                     "y": [cell(r, years[y]) for y in full_years]})
    for rec in recs:
        if rec["k"] == "세부":
            rec["n"] = {"중국1": "중국(한국계 제외)", "러시아연방": "러시아(한국계 제외)"}.get(rec["n"], rec["n"])
    names = [r["n"] for r in recs]
    dup = {k for k in names if names.count(k) > 1}
    if dup:
        raise RuntimeError(f"국가 이름 중복: {dup}")
    recs = [r for r in recs if r["k"] != "국가" or any((v or 0) > 0 for v in r["m"])]  # 2015년 이후 값이 없는 옛 국가 제외

    by = {r["n"]: r for r in recs}
    errs, warns = [], []

    def chk(label, a, b):
        if a != b:
            (warns if abs(a - b) <= 5 else errs).append(f"{label}: {a} ≠ {b}")
    for j, m in enumerate(out_months):
        g = lambda k: by[k]["m"][j] or 0  # noqa: E731
        cs = lambda reg: sum(r["m"][j] or 0 for r in recs if r["k"] == "국가" and r["r"] == reg)  # noqa: E731
        chk(f"{m} 전체=외래객+교포", g("전체"), g("외래객(교포 제외)") + g("교포"))
        chk(f"{m} 외래객=5개 지역+무국적", g("외래객(교포 제외)"), sum(g(v) for v in TOP) + g("무국적"))
        chk(f"{m} 아시아=국가합+중동", g("아시아"), cs("아시아") + g("중동"))
        for reg in ["중동", "미주", "구주", "대양주", "아프리카"]:
            chk(f"{m} {reg}=국가합", g(reg), cs(reg))
        if not 5_000 <= g("전체") <= 4_000_000:
            errs.append(f"{m} 전체 {g('전체')} 범위 밖")
    for yi, y in enumerate(full_years):
        if int(y) < 2015:
            continue
        idx = [out_months.index(f"{y}-{k:02d}") for k in range(1, 13)]
        for rec in recs:
            if rec["y"][yi] is not None:
                chk(f"{rec['n']} {y} 연간=월합", rec["y"][yi], sum(rec["m"][i] or 0 for i in idx))
    if errs:
        raise RuntimeError(f"검증 실패 {len(errs)}건: " + "; ".join(errs[:12]))
    return {"months": out_months, "years": full_years, "rows": recs, "warns": warns}


def ym_add(m, k):
    y, mo = int(m[:4]), int(m[5:]) + k
    while mo > 12:
        y, mo = y + 1, mo - 12
    while mo < 1:
        y, mo = y - 1, mo + 12
    return f"{y:04d}-{mo:02d}"


def load():
    try:
        with open(JSON_PATH, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return None


def compare(old, new):
    """겹치는 달·행의 값 차이 → [(국가, 달, 옛 값, 새 값)]"""
    if not old:
        return []
    od = old["data"]
    oi = {m: i for i, m in enumerate(od["months"])}
    orow = {r["n"]: r for r in od["rows"]}
    out = []
    for r in new["rows"]:
        o = orow.get(r["n"])
        if not o:
            continue
        for j, m in enumerate(new["months"]):
            i = oi.get(m)
            if i is not None and o["m"][i] != r["m"][j]:
                out.append((r["n"], m, o["m"][i], r["m"][j]))
    return out


def write(p, post, xlsx_name):
    now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9)))
    doc = {"meta": {"id": "korea-inbound", "title": "방한 외래객(국적별 입국자)",
                    "source": "한국관광공사 「전체국가통계」(입국) — 법무부 출입국 자료 기준 한국관광통계",
                    "source_url": (post or {}).get("view_url") or SOURCE_URL,
                    "basis": "국적별 입국자 수(관광·업무 등 목적 구분 없음), 전체 = 외래객 + 교포",
                    "as_of": p["months"][-1], "updated_at": now.strftime("%Y-%m-%d"),
                    "source_file": xlsx_name, "schema_version": 1},
           "data": {"months": p["months"], "years": p["years"], "rows": p["rows"]}}
    text = json.dumps(doc, ensure_ascii=False, separators=(",", ":"))
    if EMAIL_RE.search(text):
        raise RuntimeError("출력에 메일 주소 형식 문자열이 있음")
    tmp = JSON_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    os.replace(tmp, JSON_PATH)
    return len(text.encode())


def main():
    out = {"mode": None}
    try:
        cur = load()
        as_of = cur["meta"]["as_of"] if cur else None
        out["as_of"] = as_of
        raw = arg("--raw-dir", DEFAULT_RAW)
        if "--check" in sys.argv:
            # exit 0 = RAW 폴더에 더 새 xlsx가 있음(바로 갱신 가능). 데이터랩에 새 달이 게시됐는데 xlsx가 없으면
            # exit 1 + needs_xlsx(자동화가 EJ에게 알림). 데이터랩 조회가 실패해도 xlsx 판단은 그대로 한다.
            out["mode"] = "check"
            fm, fp = newest_xlsx(raw)
            out["xlsx_month"] = fm
            nxt = ym_add(as_of, 1) if as_of else None
            try:
                out["portal_next_total"] = portal_total(nxt) if nxt else None
            except Exception as e:  # noqa: BLE001
                out["portal_error"] = f"{type(e).__name__}: {e}"
            if fm and (as_of is None or fm > as_of):
                out["new"] = True
                done(out, 0)
            out["new"] = False
            if out.get("portal_next_total"):
                out["needs_xlsx"] = nxt
                out["message"] = f"데이터랩에 {nxt} 입국 통계가 게시됨 — 「전체국가통계」 xlsx(로그인 필요)를 받아 {raw}에 kto-inbound-{nxt.replace('-', '')}.xlsx로 넣어야 갱신됨"
            done(out, 1)
        if "--update" in sys.argv or "--verify-month" in sys.argv:
            out["mode"] = "update" if "--update" in sys.argv else "verify"
            post = None
            xlsx = arg("--xlsx")
            if not xlsx:
                fm, xlsx = newest_xlsx(raw)
                if not xlsx:
                    raise RuntimeError(f"{raw}에 kto-inbound-YYYYMM.xlsx가 없음")
                if out["mode"] == "update" and as_of and fm <= as_of:
                    out["status"] = "up-to-date"
                    done(out, 0)
            out["xlsx"] = os.path.basename(xlsx)
            p = parse(xlsx)
            out["xlsx_last"] = p["months"][-1]
            out["source_warnings"] = len(p["warns"])
            if out["mode"] == "verify":
                vm = arg("--verify-month")
                diffs = [d for d in compare(cur, p) if d[1] == vm]
                out["month"], out["diffs"] = vm, diffs[:30]
                done(out, 0 if not diffs else 1)
            if as_of and p["months"][-1] < as_of:
                raise RuntimeError(f"xlsx 기준월 {p['months'][-1]} 이 현재 {as_of} 보다 이전")
            t = next(r for r in p["rows"] if r["n"] == "전체")
            try:  # 데이터랩 공개 조회 합계와 xlsx 최신 달 합계가 같아야 한다
                pt = portal_total(p["months"][-1])
                out["portal_total"] = pt
                if pt is not None and pt != t["m"][-1]:
                    raise RuntimeError(f"xlsx {p['months'][-1]} 전체 {t['m'][-1]:,} ≠ 데이터랩 조회 {pt:,}")
            except RuntimeError:
                raise
            except Exception as e:  # noqa: BLE001
                out["portal_error"] = f"{type(e).__name__}: {e}"
            rev = compare(cur, p)
            out["revised"] = len(rev)
            out["revised_sample"] = [f"{n} {m}: {a}→{b}" for n, m, a, b in rev[:10]]
            out["added"] = [m for m in p["months"] if not as_of or m > as_of]
            out["bytes"] = write(p, post, os.path.basename(xlsx))
            out["status"] = "updated" if out["added"] or rev or not cur else "up-to-date"
            out["latest_total"] = t["m"][-1]
            done(out, 0)
        print(__doc__)
        done(out, 2)
    except SystemExit:
        raise
    except Exception as e:  # noqa: BLE001
        out["status"] = "error"
        out["error"] = f"{type(e).__name__}: {e}"
        done(out, 2)


if __name__ == "__main__":
    main()
