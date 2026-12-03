"""주간 테마 (테스트 화면 /test/ 전용 섹션 'leaders')

매주 이슈가 된 테마를 store/lead_themes.json 에 적으면, 테마·종목별로
  - 그 주 등락(전주 금요일 종가 → 그 주 마지막 종가), 그 주 거래대금 합계, 최근일 거래대금·등락
  - 지난 주 테마는 그 뒤로 얼마나 더 갔는지(이후 등락)
  - 같은 이름의 테마가 몇 주 연속 나왔는지(2주 이상 = 주도업종 후보)
  - 종목 이름이 제목에 들어간 최근 뉴스(근거 확인용)
를 계산한다. 상승 이유(why)·일정(events)은 json 에 적힌 그대로 내보낸다.

가격·거래량은 야후(.KS/.KQ = KRX 15:30 종가). 네이버 종가는 NXT 체결가가 섞여 쓰지 않는다.
거래대금은 종가×거래량으로 계산한 추정치.
"""
from __future__ import annotations

import html
import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import requests

from collect import UA, log, now_kst

ROOT = Path(__file__).resolve().parent.parent
STORE = ROOT / "store" / "lead_themes.json"
EOK = 1e8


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


def _news(code: str, name: str) -> list[dict]:
    """종목 뉴스 중 제목에 종목명이 들어간 것만 (시장 전체 기사 제외)."""
    try:
        groups = requests.get(f"https://m.stock.naver.com/api/news/stock/{code}", params={"pageSize": 30},
                              headers=UA, timeout=10).json() or []
    except Exception as e:
        log("뉴스 실패", code, e)
        return []
    key = re.sub(r"\s", "", name).upper()
    out = []
    for g in groups:
        for it in g.get("items", [])[:1]:
            t = html.unescape(it.get("titleFull") or it.get("title") or "")
            if key not in re.sub(r"\s", "", t).upper():
                continue
            dt = it.get("datetime", "")
            out.append({"d": f"{dt[:4]}-{dt[4:6]}-{dt[6:8]}", "t": t, "o": it.get("officeName", ""), "u": it.get("mobileNewsUrl", "")})
    return out


def _prices(syms: list[str]) -> dict[str, pd.DataFrame]:
    import yfinance as yf
    d = yf.download(syms, period="1y", auto_adjust=False, progress=False, group_by="ticker", threads=True)
    out = {}
    for s in syms:
        try:
            df = (d[s] if len(syms) > 1 else d)[["Close", "Volume"]].dropna()
            df = df[df["Volume"] > 0]
            if len(df) >= 10:
                out[s] = df
        except Exception:
            pass
    return out


def _r(a, b):
    return round((float(a) / float(b) - 1) * 100, 2) if a and b else None


def _stock(info: dict, df: pd.DataFrame, wk0: date, news: list[dict]) -> dict:
    """wk0 = 그 주 월요일. 그 주(월~금) 기준 숫자 + 최근일 숫자."""
    c, v = df["Close"], df["Volume"]
    tv = c * v / EOK
    days = c.index.date
    mask = (days >= wk0) & (days <= wk0 + timedelta(days=4))
    before = c[days < wk0]
    wk_c = c[mask]
    base = before.iloc[-1] if len(before) else None
    wk_last = wk_c.iloc[-1] if len(wk_c) else None
    d0, d1 = (wk0 - timedelta(days=3)).isoformat(), (wk0 + timedelta(days=6)).isoformat()
    return {
        "code": info["code"], "name": info["name"], "market": info["market"],
        "close": round(float(c.iloc[-1])), "r1d": _r(c.iloc[-1], c.iloc[-2]), "tv1": round(float(tv.iloc[-1]), 1),
        "wk_r": _r(wk_last, base), "wk_tv": round(float(tv[mask].sum()), 1), "wk_days": int(mask.sum()),
        "after_r": _r(c.iloc[-1], wk_last) if wk_last is not None and c.index[-1].date() > wk0 + timedelta(days=4) else None,
        "news": [n for n in news if d0 <= n["d"] <= d1][:3],
    }


def _sum(rows, k):
    vs = [r[k] for r in rows if r.get(k) is not None]
    return round(sum(vs), 1) if vs else None


def _avg(rows, k):
    vs = [r[k] for r in rows if r.get(k) is not None]
    return round(sum(vs) / len(vs), 2) if vs else None


def collect_leaders(ctx: dict | None = None) -> dict:
    cfg = json.loads(STORE.read_text(encoding="utf-8"))
    weeks_cfg = sorted(cfg["weeks"], key=lambda w: w["week"], reverse=True)
    names = sorted({s for w in weeks_cfg for t in w["themes"] for s in t["stocks"]})
    with ThreadPoolExecutor(8) as ex:
        info = dict(zip(names, ex.map(resolve, names)))
    codes = {i["code"]: i for i in info.values() if i}
    ysym = {c: c + (".KS" if i["market"] == "KOSPI" else ".KQ") for c, i in codes.items()}
    px = _prices(list(ysym.values()))
    with ThreadPoolExecutor(8) as ex:
        news = dict(zip(codes, ex.map(lambda c: _news(c, codes[c]["name"]), codes)))

    # 테마 이름별로 나온 주 → 그 주부터 거꾸로 몇 주 연속인지
    seen = {}
    for w in weeks_cfg:
        for t in w["themes"]:
            seen.setdefault(t["name"], set()).add(w["week"])

    def streak(name, wk):
        n, d = 0, date.fromisoformat(wk)
        while d.isoformat() in seen.get(name, ()):
            n += 1
            d -= timedelta(days=7)
        return n

    weeks = []
    for w in weeks_cfg:
        wk0 = date.fromisoformat(w["week"])
        themes = []
        for t in w["themes"]:
            rows, missing = [], []
            for s in t["stocks"]:
                i = info.get(s)
                df = px.get(ysym[i["code"]]) if i else None
                if df is None:
                    missing.append(s)
                    continue
                rows.append(_stock(i, df, wk0, news.get(i["code"], [])))
            tot = _sum(rows, "wk_tv") or 0
            for r in rows:
                r["share"] = round(r["wk_tv"] / tot * 100, 1) if tot else None
            rows.sort(key=lambda r: -(r["wk_tv"] or 0))
            themes.append({
                "name": t["name"], "why": t.get("why") or [], "events": t.get("events") or [],
                "streak": streak(t["name"], w["week"]),
                "wk_r": _avg(rows, "wk_r"), "wk_tv": _sum(rows, "wk_tv"), "tv1": _sum(rows, "tv1"),
                "r1d": _avg(rows, "r1d"), "after_r": _avg(rows, "after_r"),
                "up": sum(1 for r in rows if (r["wk_r"] or 0) > 0), "n": len(rows),
                "stocks": rows, "missing": missing,
            })
        themes.sort(key=lambda z: -(z["wk_tv"] or 0))
        weeks.append({"week": w["week"], "label": w.get("label") or w["week"],
                      "range": f"{wk0:%m/%d}~{wk0 + timedelta(days=4):%m/%d}", "themes": themes})
    asof = max((df.index[-1] for df in px.values()), default=None)
    miss = [s for s, i in info.items() if not i or ysym.get(i["code"]) not in px]
    log(f"주간 테마: {len(weeks)}주, {sum(len(w['themes']) for w in weeks)}개 테마, 종목 {len(codes)}개" + (f", 못 찾음 {miss}" if miss else ""))
    return {"updated": now_kst().strftime("%Y-%m-%d %H:%M"), "asof": asof.strftime("%Y-%m-%d") if asof is not None else None,
            "weeks": weeks}
