"""파생 수급 (테스트 화면 /test/ 전용 섹션 'deriv')

KRX 정보데이터시스템(로그인 세션, 기존 수급 섹션과 같은 계정)에서
  - 코스피200 선물 투자자별 순매수 (일별, 억원)      MDCSTAT13102
  - 코스피 프로그램 매매 차익·비차익 순매수 (일별, 억원) MDCSTAT02601 (하루씩 조회)
  - 코스피200 선물 베이시스 (최근월물, 일별)          MDCSTAT13401
  - 투자자별 선물 '추정 평단' (직전 동시만기 다음 날부터 일별 순매수 계약 × 최근월물 종가로 평균단가 누적)
  - 옵션 맥스페인 (최근월물 행사가별 미결제약정 → 옵션 매수자 손실이 가장 큰 지수) + 지난 만기 검증
  - 투자자별 콜·풋 순매수 (억원)
을 받고, 다음 옵션 만기일(매월 둘째 목요일, 3·6·9·12월은 동시만기)을 계산한다.
당일 데이터는 장 마감 후 확정 전이면 0으로 오므로 전부 0인 날은 뺀다.
"""
from __future__ import annotations

import os
from datetime import date, timedelta

from collect import log, now_kst

URL = "https://data.krx.co.kr/comm/bldAttendant/getJsonData.cmd"
HDR = {"Referer": "https://data.krx.co.kr/contents/MDC/MDI/mdiLoader/index.cmd", "User-Agent": "Mozilla/5.0"}
EOK = 1e8
N = 20  # 화면에 보여줄 거래일 수


def _num(s) -> float | None:
    s = str(s).replace(",", "").strip()
    try:
        return float(s)
    except ValueError:
        return None


def _session():
    from pykrx.website.comm.auth import build_krx_session
    kid, kpw = os.getenv("KRX_ID"), os.getenv("KRX_PW")
    if not (kid and kpw):
        raise RuntimeError("KRX_ID/KRX_PW 미설정")
    return build_krx_session(kid, kpw)


def _post(s, bld: str, **p) -> list[dict]:
    r = s.post(URL, data={"bld": f"dbms/MDC/STAT/standard/{bld}", **p}, headers=HDR, timeout=20)
    r.raise_for_status()
    return r.json().get("output", [])


def _futures_flow(s, d0: str, d1: str) -> list[dict]:
    rows = _post(s, "MDCSTAT13102", strtDd=d0, endDd=d1, prodId="KR___FUK2I", isuCd="KR___FUK2I",
                 inqTpCd="2", prtType="AMT", prtCheck="SUN", aggBasTpCd="", isuOpt="ALL", money="1", share="1")
    out = []
    for x in rows:
        v = {k: _num(x.get(c)) for k, c in (("외국인", "A12"), ("개인", "A09"), ("기관", "A07"), ("기타법인", "A08"))}
        if not any(v.values()):
            continue  # 아직 확정 안 된 날
        out.append({"date": x["TRD_DD"].replace("/", "-"), **{k: round(val / EOK) for k, val in v.items()}})
    return sorted(out, key=lambda r: r["date"])


def _program(s, day: str) -> dict | None:
    rows = _post(s, "MDCSTAT02601", strtDd=day, endDd=day, mktId="STK", money="1", share="1")
    v = {x["ITM_TP_NM"]: _num(x.get("NETBID_TRDVAL")) for x in rows}
    if not any(v.get(k) for k in ("차익", "비차익")):
        return None
    return {"차익": round(v.get("차익", 0) / EOK), "비차익": round(v.get("비차익", 0) / EOK), "전체": round(v.get("전체", 0) / EOK)}


def _basis(s, d0: str, d1: str) -> dict[str, dict]:
    """날짜별 최근월물(가장 가까운 만기 중 거래된 것) 베이시스."""
    best: dict[str, tuple] = {}
    for x in _post(s, "MDCSTAT13401", strtDd=d0, endDd=d1, prodId="KRDRVFUK2I"):
        fut, spot = _num(x.get("TDD_CLSPRC")), _num(x.get("SPOT_PRC"))
        if not fut or not spot:
            continue
        ym = x["ISU_NM"].split()[-1]
        d = x["TRD_DD"].replace("/", "-")
        if d not in best or ym < best[d][0]:
            best[d] = (ym, {"name": x["ISU_NM"], "fut": fut, "spot": spot,
                            "basis": _num(x.get("MKT_BASIS")), "theory": _num(x.get("THRY_BASIS"))})
    return {d: v for d, (_, v) in best.items()}


MULT = 250_000  # 코스피200 선물 1포인트 = 25만원
INV = ("외국인", "개인", "기관")


def _futures_qty(s, d0: str, d1: str) -> dict[str, dict]:
    """날짜별 투자자 순매수 계약 수."""
    rows = _post(s, "MDCSTAT13102", strtDd=d0, endDd=d1, prodId="KR___FUK2I", isuCd="KR___FUK2I",
                 inqTpCd="2", prtType="QTY", prtCheck="SUN", aggBasTpCd="", isuOpt="ALL", money="1", share="1")
    out = {}
    for x in rows:
        v = {k: _num(x.get(c)) or 0 for k, c in (("외국인", "A12"), ("개인", "A09"), ("기관", "A07"))}
        if any(v.values()):
            out[x["TRD_DD"].replace("/", "-")] = v
    return out


def _last_quad(today: date) -> date:
    """오늘 이전(오늘 제외) 가장 최근 동시만기(3·6·9·12월 둘째 목요일)."""
    y, m = today.year, today.month
    while True:
        if m in (3, 6, 9, 12):
            e = _second_thu(y, m)
            if e < today:
                return e
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)


def _avg_cost(days: list[str], qty: dict, px: dict) -> dict:
    """투자자별 포지션(계약)·평균단가를 날마다 누적. 같은 방향이면 가중평균, 반대 방향이면 줄이고(평단 유지),
    방향이 뒤집히면 남는 부분을 그날 가격으로 새로 잡는다. 가격은 최근월물 종가(추정)."""
    st = {k: [0.0, None] for k in INV}
    series = []
    for d in days:
        p = px[d]["fut"]
        for k in INV:
            q = qty[d][k]
            P, A = st[k]
            if not q:
                continue
            if P == 0 or (P > 0) == (q > 0):
                A = p if A is None or P == 0 else (A * abs(P) + p * abs(q)) / (abs(P) + abs(q))
                P += q
            elif abs(q) <= abs(P):
                P += q
                if P == 0:
                    A = None
            else:
                P, A = P + q, p
            st[k] = [P, A]
        series.append({"date": d, "fut": p, **{k: (round(st[k][1], 2) if st[k][1] else None) for k in INV}})
    now = {}
    last = px[days[-1]]["fut"]
    for k in INV:
        P, A = st[k]
        now[k] = {"pos": int(P), "avg": round(A, 2) if A else None,
                  "pnl": round(P * (last - A) * MULT / EOK) if A else None,  # 억원
                  "gap": round((last / A - 1) * 100, 2) if A else None}
    return {"series": series, "now": now, "price": last}


def _chain(s, day: str) -> tuple[float | None, dict[str, dict]]:
    """그날 코스피200 옵션(정규 월물, 주간 세션) 행사가별 미결제약정. → (코스피200, {월물: {strike: [콜OI, 풋OI]}})"""
    rows = _post(s, "MDCSTAT12501", trdDd=day, prodId="KRDRVOPK2I", mktTpCd="T", rghtTpCd="T")
    spot, ch = None, {}
    for x in rows:
        nm = x.get("ISU_NM", "")
        if "(주간)" not in nm:
            continue
        parts = nm.replace("(주간)", "").split()
        if len(parts) < 4 or parts[1] not in ("C", "P"):
            continue
        ym, k, oi = parts[2], _num(parts[3]), _num(x.get("ACC_OPNINT_QTY")) or 0
        spot = spot or _num(x.get("SPOT_PRC"))
        if k is None:
            continue
        ch.setdefault(ym, {}).setdefault(k, [0, 0])[0 if parts[1] == "C" else 1] += oi
    return spot, ch


def max_pain(strikes: dict) -> float | None:
    """만기 지수가 S일 때 옵션 매수자가 받을 돈의 합이 가장 작은 S (행사가 중에서)."""
    ks = sorted(k for k, (c, p) in strikes.items() if c or p)
    if not ks:
        return None
    pay = lambda S: sum(c * max(S - k, 0) + p * max(k - S, 0) for k, (c, p) in strikes.items())
    return min(ks, key=pay)


def _prev_day(s, d: date, tries: int = 6) -> tuple[date, float | None, dict] | None:
    """d 이전 거래일(데이터가 있는 날)의 옵션 체인."""
    for i in range(1, tries + 1):
        dd = d - timedelta(days=i)
        if dd.weekday() >= 5:
            continue
        spot, ch = _chain(s, dd.strftime("%Y%m%d"))
        if ch:
            return dd, spot, ch
    return None


def _expiry_spot(s, e: date) -> tuple[date, float | None]:
    """만기일(휴장이면 하루씩 앞당김) 코스피200 종가 = 최종결제가 기준."""
    for i in range(0, 4):
        dd = e - timedelta(days=i)
        if dd.weekday() >= 5:
            continue
        rows = _post(s, "MDCSTAT13401", strtDd=dd.strftime("%Y%m%d"), endDd=dd.strftime("%Y%m%d"), prodId="KRDRVFUK2I")
        sp = next((_num(x.get("SPOT_PRC")) for x in rows if _num(x.get("SPOT_PRC"))), None)
        if sp:
            return dd, sp
    return e, None


def collect_maxpain(s, today: date, last_day: str) -> dict:
    spot, ch = _chain(s, last_day.replace("-", ""))
    exp = next_expiry(today)
    ym = exp["date"][:7].replace("-", "")
    strikes = ch.get(ym) or {}
    mp = max_pain(strikes)
    rng = [k for k in sorted(strikes) if spot and abs(k / spot - 1) <= 0.12 and (strikes[k][0] or strikes[k][1])]
    out = {"asof": last_day, "month": ym, "expiry": exp["date"], "spot": spot, "max_pain": mp,
           "gap": round((spot / mp - 1) * 100, 2) if spot and mp else None,
           "oi": [{"k": k, "c": int(strikes[k][0]), "p": int(strikes[k][1])} for k in rng],
           "call_oi": int(sum(c for c, _ in strikes.values())), "put_oi": int(sum(p for _, p in strikes.values()))}
    # 지난 만기 검증: 만기 전날 미결제약정으로 구한 맥스페인 vs 만기일 코스피200 종가
    hist, y, m = [], today.year, today.month
    for _ in range(14):
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
        e = _second_thu(y, m)
        if e >= today:
            continue
        try:
            pd_ = _prev_day(s, e)
            if not pd_:
                continue
            d0, sp0, ch0 = pd_
            mp0 = max_pain(ch0.get(f"{y}{m:02d}") or {})
            ed_, fin = _expiry_spot(s, e)
            if mp0 and fin and sp0:
                hist.append({"month": f"{y}-{m:02d}", "expiry": ed_.isoformat(), "max_pain": mp0, "before": sp0, "final": fin,
                             "gap": round((fin / mp0 - 1) * 100, 2),
                             "toward": abs(fin - mp0) < abs(sp0 - mp0)})  # 전날보다 맥스페인 쪽으로 갔나
        except Exception as ex:
            log("맥스페인 검증 실패", y, m, ex)
        if len(hist) >= 12:
            break
    out["hist"] = hist
    if hist:
        g = [abs(h["gap"]) for h in hist]
        out["stat"] = {"n": len(hist), "in1": sum(x <= 1 for x in g), "in2": sum(x <= 2 for x in g),
                       "avg": round(sum(g) / len(g), 2), "toward": sum(h["toward"] for h in hist)}
    return out


def _option_flow(s, d0: str, d1: str) -> dict:
    """투자자별 콜·풋 순매수(억원), 일별."""
    out = {}
    for opt in ("C", "P"):
        for x in _post(s, "MDCSTAT13102", strtDd=d0, endDd=d1, prodId="KR___OPK2I", isuCd="KR___OPK2I", inqTpCd="2",
                       prtType="AMT", prtCheck="SUN", aggBasTpCd="", isuOpt=opt, money="1", share="1"):
            v = {k: _num(x.get(c)) or 0 for k, c in (("외국인", "A12"), ("개인", "A09"), ("기관", "A07"))}
            if any(v.values()):
                out.setdefault(x["TRD_DD"].replace("/", "-"), {})[opt] = {k: round(val / EOK, 1) for k, val in v.items()}
    return out


def _second_thu(y: int, m: int) -> date:
    d = date(y, m, 1)
    d += timedelta(days=(3 - d.weekday()) % 7)  # 첫 목요일
    return d + timedelta(days=7)


def next_expiry(today: date) -> dict:
    """다음 옵션 만기일(매월 둘째 목요일). 3·6·9·12월은 선물·옵션 동시만기. 휴장일 이동은 반영하지 않음."""
    y, m = today.year, today.month
    e = _second_thu(y, m)
    if e < today:
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
        e = _second_thu(y, m)
    quad = e.month in (3, 6, 9, 12)
    q = e
    while q.month not in (3, 6, 9, 12):
        q = _second_thu(q.year + (q.month == 12), q.month % 12 + 1)
    return {"date": e.isoformat(), "dday": (e - today).days, "quad": quad, "next_quad": q.isoformat(),
            "next_quad_dday": (q - today).days}


def _streak(vals: list[float]) -> int:
    """마지막 날부터 같은 방향(+/-)이 며칠 이어졌는지. 순매수면 +, 순매도면 -."""
    n, sign = 0, 0
    for v in reversed(vals):
        sv = (v > 0) - (v < 0)
        if not sv or (sign and sv != sign):
            break
        sign, n = sv, n + 1
    return n * sign


def collect_deriv(ctx: dict | None = None) -> dict:
    s = _session()
    today = now_kst().date()
    d1 = today.strftime("%Y%m%d")
    d0 = (today - timedelta(days=45)).strftime("%Y%m%d")

    fut = _futures_flow(s, d0, d1)[-N:]
    if len(fut) < 5:
        raise RuntimeError(f"선물 투자자 데이터 부족({len(fut)})")
    days = [r["date"] for r in fut]

    prog = []
    for d in days:
        try:
            p = _program(s, d.replace("-", ""))
        except Exception as e:
            log("프로그램 매매 실패", d, e)
            p = None
        if p:
            prog.append({"date": d, **p})

    # 추정 평단: 직전 동시만기 다음 날부터 (그날부터 최근월물이 한 종목으로 이어짐)
    q0 = _last_quad(today) + timedelta(days=1)
    bs = _basis(s, min(q0.strftime("%Y%m%d"), days[0].replace("-", "")), days[-1].replace("-", ""))
    cost = None
    try:
        qty = _futures_qty(s, q0.strftime("%Y%m%d"), d1)
        cdays = sorted(d for d in qty if d in bs and d >= q0.isoformat())
        if len(cdays) >= 3:
            cost = {"start": cdays[0], "contract": bs[cdays[-1]]["name"], **_avg_cost(cdays, qty, bs)}
    except Exception as e:
        log("추정 평단 실패", e)
    basis = [{"date": d, **bs[d]} for d in days if d in bs]
    for r in fut:  # 차트 툴팁용 코스피200
        if r["date"] in bs:
            r["k200"] = bs[r["date"]]["spot"]

    fv = [r["외국인"] for r in fut]
    summary = {
        "for_today": fv[-1], "for_streak": _streak(fv),
        "for_5d": sum(fv[-5:]), "for_20d": sum(fv),
        "prog_today": prog[-1] if prog else None,
        "prog_bi_5d": sum(r["비차익"] for r in prog[-5:]) if prog else None,
        "basis_today": basis[-1] if basis else None,
    }
    exp = next_expiry(today)

    # 한 줄 판정 (참고용 문구)
    chips = []
    st = summary["for_streak"]
    if abs(st) >= 2:
        chips.append({"tone": "up" if st > 0 else "down", "text": f"외국인 선물 {abs(st)}일 연속 순{'매수' if st > 0 else '매도'}"})
    else:
        chips.append({"tone": "up" if fv[-1] > 0 else "down", "text": f"외국인 선물 순{'매수' if fv[-1] > 0 else '매도'} 전환"})
    if prog:
        bi = prog[-1]["비차익"]
        if abs(bi) >= 3000:
            chips.append({"tone": "up" if bi > 0 else "down", "text": f"비차익 대량 순{'매수' if bi > 0 else '매도'} — 대형주 {'지지' if bi > 0 else '압박'}"})
    b = summary["basis_today"]
    if b and b["basis"] is not None and b["basis"] < 0:
        chips.append({"tone": "down", "text": "백워데이션 — 차익 매도 주의"})
    if exp["dday"] <= 7:
        chips.append({"tone": "warn", "text": f"{'동시만기' if exp['quad'] else '옵션 만기'} D-{exp['dday']}" if exp["dday"] else "오늘 만기"})

    mp = None
    try:
        mp = collect_maxpain(s, today, days[-1])
        of = _option_flow(s, days[-5].replace("-", ""), d1)
        mp["flow5"] = {o: {k: round(sum(of[d].get(o, {}).get(k, 0) for d in of), 1) for k in INV} for o in ("C", "P")}
        mp["flow1"] = of.get(days[-1])
    except Exception as e:
        log("맥스페인 실패", e)

    log(f"파생 수급: {days[0]}~{days[-1]} {len(fut)}일, 프로그램 {len(prog)}일, 베이시스 {len(basis)}일")
    return {"updated": now_kst().strftime("%Y-%m-%d %H:%M"), "asof": days[-1],
            "fut": fut, "prog": prog, "basis": basis, "summary": summary, "expiry": exp, "chips": chips, "cost": cost, "maxpain": mp}
