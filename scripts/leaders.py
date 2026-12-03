"""주간 테마 · 주도주 추적 (테스트 화면 /test/ 전용 섹션 'leaders')

테마 목록은 store/lead_themes.json (사용자가 고른 한 주의 이슈 테마).
테마·종목마다 아래를 계산해 '주도 테마가 살아있는지'를 한눈에 본다.
  - 상승 내용: why(직접 한 줄) + 종목 이름이 제목에 들어간 최근 뉴스
  - 정배열 유지: 5>20>60>120일선, 며칠째 유지 중인지
  - 거래대금 유지: 오늘 / 5일 평균 / 20일 평균, 5일÷20일 배수, 시장 전체 대비 비중
  - 수급: 외국인·기관 5일·20일 순매수(억원)
  - 내러티브: 최근 7일 vs 그 전 7일 뉴스 건수
  - 실적 추정: 유료 컨센서스는 쓰지 않음 → eps(직접 표시)만

가격·거래량은 야후(.KS/.KQ = KRX 15:30 종가). 네이버 종가는 NXT 체결가가 섞여 쓰지 않는다.
거래대금은 종가×거래량(추정치). 외인·기관 금액은 네이버 일별 순매수 수량×그날 KRX 종가(추정치).
"""
from __future__ import annotations

import html
import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
import requests

from collect import UA, log, now_kst

ROOT = Path(__file__).resolve().parent.parent
STORE = ROOT / "store" / "lead_themes.json"
EOK = 1e8
# 실적 방향을 뉴스 제목으로 가늠 (유료 컨센서스 대신). 숫자(목표가·추정치)는 옮기지 않고 제목만 링크.
EPS_UP = re.compile(r"(목표가|목표주가|실적|이익|추정치|전망치)[^…]{0,8}(상향|↑)|흑자\s?전환|최대\s?실적|어닝\s?서프|호실적|사상\s?최대")
EPS_DN = re.compile(r"(목표가|목표주가|실적|이익|추정치|전망치)[^…]{0,8}(하향|↓)|적자\s?전환|어닝\s?쇼크|실적\s?부진|적자\s?확대")


def _num(s) -> float | None:
    try:
        return float(str(s).replace(",", "").replace("+", "").strip())
    except Exception:
        return None


def resolve(name: str) -> dict | None:
    """'로보티즈' 또는 '로보티즈(108490)' → {code, name, market}."""
    m = re.match(r"^(.*?)\s*\((\d{6})\)\s*$", name)
    q = m.group(2) if m else name
    try:
        j = requests.get("https://ac.stock.naver.com/ac", params={"q": q, "target": "stock"},
                         headers=UA, timeout=10).json()
    except Exception as e:
        log("종목 찾기 실패", name, e)
        return None
    items = [x for x in j.get("items", []) if x.get("nationCode") == "KOR" and x.get("typeCode") in ("KOSPI", "KOSDAQ")]
    if not items:
        return None
    norm = lambda s: re.sub(r"\s", "", s).upper()
    hit = next((x for x in items if x["code"] == q or norm(x["name"]) == norm(q)), items[0])
    return {"code": hit["code"], "name": hit["name"], "market": hit["typeCode"]}


def _trend(code: str) -> list[dict]:
    try:
        return requests.get(f"https://m.stock.naver.com/api/stock/{code}/trend", params={"pageSize": 30},
                            headers=UA, timeout=10).json() or []
    except Exception as e:
        log("수급 실패", code, e)
        return []


def _news(code: str, name: str) -> list[dict]:
    """종목 뉴스 중 제목에 종목명이 들어간 것만 (시장 전체 기사 제외)."""
    try:
        groups = requests.get(f"https://m.stock.naver.com/api/news/stock/{code}", params={"pageSize": 40},
                              headers=UA, timeout=10).json() or []
    except Exception as e:
        log("뉴스 실패", code, e)
        return []
    key = re.sub(r"\s", "", name).upper()
    out = []
    for g in groups:
        for it in g.get("items", [])[:1]:   # 묶음의 대표 기사 하나
            t = html.unescape(it.get("titleFull") or it.get("title") or "")
            if key not in re.sub(r"\s", "", t).upper():
                continue
            dt = it.get("datetime", "")
            out.append({"d": f"{dt[:4]}-{dt[4:6]}-{dt[6:8]} {dt[8:10]}:{dt[10:12]}", "t": t,
                        "o": it.get("officeName", ""), "u": it.get("mobileNewsUrl", "")})
    return out


def _prices(syms: list[str]) -> dict[str, pd.DataFrame]:
    import yfinance as yf
    d = yf.download(syms, period="1y", auto_adjust=False, progress=False, group_by="ticker", threads=True)
    out = {}
    for s in syms:
        try:
            df = (d[s] if len(syms) > 1 else d)[["Close", "Volume"]].dropna()
            df = df[df["Volume"] > 0]
            if len(df) >= 20:
                out[s] = df
        except Exception:
            pass
    return out


def _market_tv() -> float | None:
    """오늘 코스피+코스닥 거래대금(억원)."""
    tot = 0.0
    for idx in ("KOSPI", "KOSDAQ"):
        try:
            j = requests.get(f"https://m.stock.naver.com/api/index/{idx}/integration", headers=UA, timeout=10).json()
            v = next(x["value"] for x in j["totalInfos"] if x["code"] == "accumulatedTradingValue")
            tot += _num(v.replace("백만", "")) * 1e6 / EOK
        except Exception as e:
            log("시장 거래대금 실패", idx, e)
            return None
    return tot


def _r(a, b):
    return round((a / b - 1) * 100, 2) if a and b else None


def _stock(info: dict, df: pd.DataFrame, trend: list[dict], news: list[dict], today: datetime) -> dict:
    c, v = df["Close"], df["Volume"]
    tv = c * v / EOK
    ma = {n: c.rolling(n).mean() for n in (5, 20, 60, 120)}
    aligned = (ma[5] > ma[20]) & (ma[20] > ma[60]) & (ma[60] > ma[120])
    streak = 0
    for x in reversed(aligned.tolist()):
        if not x:
            break
        streak += 1
    last = c.iloc[-1]
    # 외인·기관: 날짜별 수량 × 그날 KRX 종가
    px = {d.strftime("%Y%m%d"): float(p) for d, p in c.items()}
    fl = []
    for t in trend:
        p = px.get(t.get("bizdate"))
        fq, oq = _num(t.get("foreignerPureBuyQuant")), _num(t.get("organPureBuyQuant"))
        if p and fq is not None and oq is not None:
            fl.append((t["bizdate"], fq * p / EOK, oq * p / EOK))
    fl.sort()
    f5 = sum(x[1] for x in fl[-5:]); i5 = sum(x[2] for x in fl[-5:])
    f20 = sum(x[1] for x in fl[-20:]); i20 = sum(x[2] for x in fl[-20:])
    d7 = (today - timedelta(days=7)).strftime("%Y-%m-%d"); d14 = (today - timedelta(days=14)).strftime("%Y-%m-%d")
    n7 = sum(1 for n in news if n["d"] >= d7)
    n14 = sum(1 for n in news if d14 <= n["d"] < d7)
    return {
        "code": info["code"], "name": info["name"], "market": info["market"],
        "close": round(float(last)), "r1d": _r(last, c.iloc[-2]), "r5d": _r(last, c.iloc[-6]) if len(c) > 5 else None,
        "r20d": _r(last, c.iloc[-21]) if len(c) > 20 else None,
        "tv": round(float(tv.iloc[-1]), 1), "tv5": round(float(tv.iloc[-5:].mean()), 1), "tv20": round(float(tv.iloc[-20:].mean()), 1),
        "aligned": bool(aligned.iloc[-1]) if len(c) >= 120 else None, "streak": streak,
        "above20": bool(last > ma[20].iloc[-1]),
        "f5": round(f5, 1), "i5": round(i5, 1), "f20": round(f20, 1), "i20": round(i20, 1),
        "flow_days": len(fl),
        "n7": n7, "n14": n14, "news": news[:15],
        "spark": [round(float(x)) for x in c.iloc[-60:]],
        "_tv": tv.iloc[-20:], "_c": c.iloc[-61:],
    }


def _eps_sig(manual, news: list[dict]) -> dict:
    """직접 표시(eps: up/down/flat)가 있으면 그것, 없으면 최근 30일 뉴스 제목의 상향·하향 건수."""
    d30 = (now_kst() - timedelta(days=30)).strftime("%Y-%m-%d")
    news = [n for n in news if n["d"] >= d30]
    up = [n for n in news if EPS_UP.search(n["t"])]
    dn = [n for n in news if EPS_DN.search(n["t"])]
    if manual in ("up", "down", "flat"):
        return {"ok": {"up": True, "down": False}.get(manual), "v": manual, "src": "직접", "up": len(up), "dn": len(dn)}
    ok = True if len(up) > len(dn) else False if len(dn) > len(up) else None
    return {"ok": ok, "v": f"{len(up)}/{len(dn)}", "src": "뉴스", "up": len(up), "dn": len(dn),
            "items": [dict(n, k="up") for n in up[:3]] + [dict(n, k="dn") for n in dn[:3]]}


def _theme(t: dict, rows: list[dict], mkt_tv: float | None) -> dict:
    ok = [r for r in rows if r]
    if not ok:
        return {"name": t["name"], "why": t.get("why") or "", "eps": t.get("eps"), "stocks": [], "missing": t["stocks"]}
    avg = lambda k: round(sum(r[k] for r in ok if r[k] is not None) / max(1, sum(1 for r in ok if r[k] is not None)), 2)
    tv_series = pd.concat([r["_tv"] for r in ok], axis=1).fillna(0).sum(axis=1)
    # 테마 지수: 동일가중, 60일 전 = 100
    cs = pd.concat([r["_c"] / r["_c"].iloc[0] for r in ok if len(r["_c"]) > 1], axis=1).ffill()
    idx = (cs.mean(axis=1) * 100).round(1).tolist()
    tv, tv5, tv20 = sum(r["tv"] for r in ok), sum(r["tv5"] for r in ok), sum(r["tv20"] for r in ok)
    al = [r for r in ok if r["aligned"] is not None]
    n7, n14 = sum(r["n7"] for r in ok), sum(r["n14"] for r in ok)
    news, seen = [], set()
    for n in sorted((n for r in ok for n in r["news"]), key=lambda x: x["d"], reverse=True):
        k = re.sub(r"\W", "", n["t"])[:30]
        if k not in seen:
            seen.add(k); news.append(n)
    f5, i5 = round(sum(r["f5"] for r in ok), 1), round(sum(r["i5"] for r in ok), 1)
    sig = {
        "align": {"ok": bool(al) and sum(r["aligned"] for r in al) * 2 >= len(al), "v": f"{sum(r['aligned'] for r in al)}/{len(al)}"},
        "tv": {"ok": tv20 > 0 and tv5 / tv20 >= 1.0, "v": round(tv5 / tv20, 2) if tv20 else None},
        "flow": {"ok": f5 + i5 > 0, "v": round(f5 + i5, 1)},
        "news": {"ok": n7 >= max(1, n14), "v": f"{n7}/{n14}"},
        "eps": _eps_sig(t.get("eps"), news),
    }
    for r in ok:
        r.pop("_tv", None); r.pop("_c", None); r["news"] = r["news"][:3]
    ok.sort(key=lambda r: -r["tv"])
    return {
        "name": t["name"], "why": t.get("why") or "", "eps": t.get("eps"),
        "r1d": avg("r1d"), "r5d": avg("r5d"), "r20d": avg("r20d"),
        "up": sum(1 for r in ok if (r["r1d"] or 0) > 0), "n": len(ok),
        "tv": round(tv, 1), "tv5": round(tv5, 1), "tv20": round(tv20, 1),
        "share": round(tv / mkt_tv * 100, 2) if mkt_tv else None,
        "tv_hist": [round(float(x), 1) for x in tv_series.tolist()],
        "idx": idx, "f5": f5, "i5": i5,
        "f20": round(sum(r["f20"] for r in ok), 1), "i20": round(sum(r["i20"] for r in ok), 1),
        "sig": sig, "score": sum(1 for s in sig.values() if s["ok"]),
        "news": [n for n in news if n["d"] >= (now_kst() - timedelta(days=14)).strftime("%Y-%m-%d")][:5], "stocks": ok,
        "missing": [s for s, r in zip(t["stocks"], rows) if not r],
    }


def collect_leaders(ctx: dict | None = None) -> dict:
    cfg = json.loads(STORE.read_text(encoding="utf-8"))
    names = sorted({s for w in cfg["weeks"] for t in w["themes"] for s in t["stocks"]})
    with ThreadPoolExecutor(8) as ex:
        info = dict(zip(names, ex.map(resolve, names)))
    codes = {i["code"]: i for i in info.values() if i}
    ysym = {c: c + (".KS" if i["market"] == "KOSPI" else ".KQ") for c, i in codes.items()}
    px = _prices(list(ysym.values()))
    with ThreadPoolExecutor(8) as ex:
        trends = dict(zip(codes, ex.map(_trend, codes)))
        news = dict(zip(codes, ex.map(lambda c: _news(c, codes[c]["name"]), codes)))
    today = now_kst().replace(tzinfo=None)
    mkt_tv = _market_tv()
    rows = {}
    for c, i in codes.items():
        df = px.get(ysym[c])
        rows[c] = _stock(i, df, trends[c], news[c], today) if df is not None else None
    weeks = []
    for w in cfg["weeks"]:
        th = []
        for t in w["themes"]:
            rs = []
            for s in t["stocks"]:
                i = info.get(s)
                r = rows.get(i["code"]) if i else None
                rs.append(dict(r) if r else None)
            th.append(_theme(t, rs, mkt_tv))
        weeks.append({"week": w["week"], "label": w.get("label") or w["week"], "themes": th})
    asof = max((df.index[-1] for df in px.values()), default=None)
    miss = [s for s, i in info.items() if not i or ysym.get(i["code"]) not in px]
    log(f"주간 테마: {sum(len(w['themes']) for w in weeks)}개 테마, 종목 {len(codes)}개" + (f", 못 찾음 {miss}" if miss else ""))
    radar = None
    try:
        tcodes = {}
        for w in cfg["weeks"]:
            for t in w["themes"]:
                tcodes.setdefault(t["name"], [info[x]["code"] for x in t["stocks"] if info.get(x)])
        radar = _radar(cfg, tcodes, {c: i["market"] for c, i in codes.items()})
    except Exception as e:
        import traceback; traceback.print_exc()
        log("주도 레이더 실패", e)
    return {"updated": now_kst().strftime("%Y-%m-%d %H:%M"), "asof": asof.strftime("%Y-%m-%d") if asof is not None else None,
            "mkt_tv": round(mkt_tv) if mkt_tv else None, "weeks": weeks, "radar": radar}


# ──────────────────────────────────────────────────────────────────────
# 주도 레이더: 업종(밸류체인 12개, 국내 종목)과 주간 테마를 같은 기준으로 매주 점수화
# 기준은 2021~2026 과거 검증(docs/주도업종_과거검증.py, docs/주도업종_검증_WICS전체.py) 결과:
#   신호 5개(상대강도 지속·정배열 확산·밴드 확장+상단 타기·신고가 근처·거래대금 증가) 중 4개 이상 + 상대강도 필수
#   + 직전 1년 시장 대비 +30% 미만이면 '중기 진입 후보', 이상이면 '과열 주의'
# ──────────────────────────────────────────────────────────────────────
STAGES = ["중기 진입 후보", "과열 주의", "확인 중", "둔화", "관망"]


def _radar(cfg: dict, theme_codes: dict[str, list[str]], codes_mkt: dict[str, str]) -> dict:
    import numpy as np
    import yfinance as yf
    from scan import kr_listing
    vc = json.loads((ROOT / "scripts" / "valuechain.json").read_text(encoding="utf-8"))
    baskets, kinds = {}, {}
    for s in vc["sectors"]:
        cs = []
        for st in s["stages"]:
            cs += [x["ticker"] for x in st["stocks"] if x.get("country") == "KR" and x["ticker"] not in cs]
        baskets[s["name"]] = cs; kinds[s["name"]] = "업종"
    for n, cs in theme_codes.items():
        k = n if n not in baskets else f"{n}(주간)"     # 같은 이름의 업종과 구분
        baskets[k] = cs; kinds[k] = "테마"
    need = {c for v in baskets.values() for c in v}
    lst = kr_listing()
    mk = {**{c: v["market"] for c, v in lst.items()}, **codes_mkt}
    names = {c: v["name"] for c, v in lst.items()}
    ys = {c: c + (".KS" if mk[c] == "KOSPI" else ".KQ") for c in need if c in mk}
    tick = sorted(set(ys.values())) + ["^KS11"]
    d = yf.download(tick, period="3y", auto_adjust=True, progress=False, group_by="ticker", threads=True)
    C, V = {}, {}
    for t in tick:
        try:
            df = d[t][["Close", "Volume"]].dropna()
            if t != "^KS11":
                df = df[df["Volume"] > 0]
            if len(df) > 150:
                C[t], V[t] = df["Close"], df["Volume"]
        except Exception:
            pass
    C, V = pd.DataFrame(C), pd.DataFrame(V)
    kospi = C.pop("^KS11").ffill(); V = V.drop(columns=["^KS11"], errors="ignore")
    ma = {n: C.rolling(n, min_periods=n).mean() for n in (5, 20, 60, 120)}
    align = (ma[5] > ma[20]) & (ma[20] > ma[60]) & (ma[60] > ma[120])
    sd = C.rolling(20, min_periods=20).std()
    up, lo = ma[20] + 2 * sd, ma[20] - 2 * sd
    pb = (C - lo) / (up - lo); bw = (up - lo) / ma[20]
    walk = (pb >= 0.8).astype(float).rolling(10).sum() >= 5
    expand = (bw > bw.shift(10)) & (bw > bw.rolling(120, min_periods=60).median() * 1.2)
    walkexp = walk & expand & align
    nh = C >= C.rolling(252, min_periods=120).max() * 0.97
    tv = C * V
    tvr = tv.rolling(20).mean() / tv.rolling(120, min_periods=60).mean()
    valid = ma[120].notna()
    ret = C.pct_change().clip(-0.3, 0.3)
    W = C.resample("W-FRI").last().index
    W = [w for w in W if w <= C.index[-1]][-64:-1] + [C.index[-1]]    # 지난 금요일들 + 오늘
    at = lambda df, w: df.loc[:w].iloc[-1]
    rows, rel = [], {}
    for b, cs in baskets.items():
        tk = [ys[c] for c in cs if c in ys and ys[c] in C]
        mn = 3 if kinds[b] == "업종" else 2
        if len(tk) < mn:
            continue
        idx = (1 + ret[tk].where(valid[tk]).mean(axis=1).fillna(0)).cumprod()
        rel[b] = idx / kospi.reindex(idx.index).ffill()
        for w in W:
            v = at(valid[tk], w)
            if v.sum() < mn:
                continue
            f = lambda m: float(at(m[tk], w)[v].mean())
            r = rel[b].loc[:w]
            rows.append({"b": b, "w": w, "n": int(v.sum()), "align": f(align), "walkexp": f(walkexp), "nh": f(nh),
                         "tvr": float(at(tvr[tk], w)[v].median()),
                         "rs63": float(r.iloc[-1] / r.iloc[-64] - 1) if len(r) > 64 else np.nan,
                         "p52": float(r.iloc[-1] / r.iloc[-253] - 1) if len(r) > 253 else np.nan})
    X = pd.DataFrame(rows).sort_values(["b", "w"])
    X["rank"] = X.groupby("w")["rs63"].rank(pct=True)
    X["rs_top"] = (X["rank"] >= 2 / 3) & (X["rs63"] > 0)
    X["rs_persist"] = X.groupby("b")["rs_top"].transform(lambda s: s.astype(float).rolling(6, min_periods=6).sum() >= 4)
    X["rs_recent"] = X.groupby("b")["rs_top"].transform(lambda s: s.astype(float).rolling(8, min_periods=1).sum() > 0)
    X["s_align"] = X["align"] >= 0.5; X["s_walk"] = X["walkexp"] >= 0.3; X["s_nh"] = X["nh"] >= 0.3; X["s_tv"] = X["tvr"] >= 1.3
    X["score"] = X[["rs_persist", "s_align", "s_walk", "s_nh", "s_tv"]].sum(axis=1)

    def stage(x):
        if x.rs_persist and x.score >= 4:
            return 1 if (x.p52 == x.p52 and x.p52 >= 0.3) else 0
        if x.rs_persist or x.score >= 3:
            return 2
        if x.rs_recent and (x.rs63 < 0 or x["align"] < 0.3):
            return 3
        return 4
    X["stage"] = X.apply(stage, axis=1)
    out = []
    for b, g in X.groupby("b"):
        g = g.tail(13)
        x = g.iloc[-1]
        same = 0
        for s in reversed(g["stage"].tolist()):
            if s != x.stage:
                break
            same += 1
        tk = [(c, ys[c]) for c in baskets[b] if c in ys and ys[c] in C]
        r3 = [(c, float(C[t].iloc[-1] / C[t].iloc[-64] - 1)) for c, t in tk if C[t].notna().iloc[-64:].all()]
        top = sorted(r3, key=lambda z: -z[1])[:3]
        out.append({"name": b, "kind": kinds[b], "n": int(x.n), "stage": int(x.stage), "weeks": same,
                    "hist": [int(s) for s in g["stage"]],
                    "sig": {"rs": bool(x.rs_persist), "align": bool(x.s_align), "walk": bool(x.s_walk), "nh": bool(x.s_nh), "tv": bool(x.s_tv)},
                    "score": int(x.score), "rs63": round(x.rs63 * 100, 1) if x.rs63 == x.rs63 else None,
                    "p52": round(x.p52 * 100, 1) if x.p52 == x.p52 else None,
                    "align": round(x["align"] * 100), "walk": round(x.walkexp * 100), "nhp": round(x.nh * 100), "tvr": round(x.tvr, 2),
                    "spark": [round(float(v) * 100, 2) for v in rel[b].iloc[-126:].tolist()],
                    "top": [{"name": names.get(c) or c, "r3m": round(v * 100, 1)} for c, v in top]})
    out.sort(key=lambda z: (z["stage"], -z["score"], -(z["rs63"] or -999)))
    log(f"주도 레이더: {len(out)}개 (" + ", ".join(f"{STAGES[k]} {sum(1 for z in out if z['stage'] == k)}" for k in range(5)) + ")")
    return {"stages": STAGES, "items": out, "weeks": [w.strftime("%m/%d") for w in W[-13:]]}
