"""데이터 점검 (2026-12-16 추가: 야후가 12/15 국내·미국 종가를 비워 코스피 등락률이 틀리게 나간 일 이후).

collect.py 전체 갱신(update.yml) 끝, 잠금 전에 실행된다.
  ① 이번 갱신에서 수집에 실패한 섹션 (화면에는 '갱신 실패 · 이전 데이터'로 직전 값이 보임)
  ② 값 점검: 지수·환율·금리 개수, 지수 날짜 멈춤·누락일, 비정상 등락
문제가 새로 생기면 한 번, 풀리면 '정상화' 한 번만 알린다(같은 문제로 갱신마다 울리지 않게).
알림 문구는 --alert 파일에 쓰고, 워크플로가 텔레그램으로 보낸다.
"""
from __future__ import annotations

import json
from pathlib import Path

LABEL = {
    "global": "지수·원자재·해외 섹터", "rates": "금리·환율", "calendar": "일정", "korea": "국내 업종·수급",
    "short": "공매도", "stocks_kr": "국내 종목", "stocks_global": "해외 종목", "valuechain": "밸류체인",
    "themes": "신기술 테마", "leaders": "주도주", "deriv": "파생 수급", "scan": "차트 포착기",
    "scan_ath": "신고가 포착", "news": "뉴스", "keyman": "키맨 레이더", "links": "추천 영상", "disclosures": "공시",
}
GRP = {"kr": "국내", "us": "미국", "world": "아시아·유럽"}
LAG = {"kr": 1, "us": 1, "world": 2}   # 같은 묶음 최신 날짜보다 이만큼(거래일) 뒤처지면 이상. 해외는 나라별 휴장이 달라 2
# 유럽 지수(독일 거래소)는 휴장일을 날짜 차이에서 뺀다 (2026-12-28: 12/24~26 크리스마스 휴장을 '멈춤'으로 잘못 알림)
EU_INDEX = {"유로스톡스 50", "독일 DAX"}


def eu_holidays(year: int) -> set[str]:
    """독일 거래소(Xetra) 휴장일: 1/1, 성금요일, 부활절 월요일, 5/1, 12/24·25·26·31"""
    from datetime import timedelta
    from dateutil.easter import easter
    e = easter(year)
    days = {f"{year}-01-01", f"{year}-05-01", f"{year}-12-24", f"{year}-12-25", f"{year}-12-26", f"{year}-12-31"}
    return days | {(e - timedelta(days=2)).isoformat(), (e + timedelta(days=1)).isoformat()}


MOVE = {"index": 15.0, "fx": 5.0}      # 하루 등락률(%) 이 이상이면 잘못된 값 의심 (VIX 제외)


def _read(out: Path, name: str):
    p = out / f"{name}.json"
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
    except Exception:
        return None


def problems(out: Path, failed: list[str], ctx: dict, expect: dict) -> dict[str, str]:
    """{문제 키: 설명}. 키가 같으면 같은 문제로 본다."""
    P: dict[str, str] = {}
    for name in failed:
        P[f"fail:{name}"] = f"{LABEL.get(name, name)} 수집 실패 → 화면에 이전 데이터 표시 중"

    g = _read(out, "global")
    if g and "global" not in failed:
        idx = g.get("indices") or {}
        for grp, names in expect["indices"].items():
            rows = idx.get(grp) or []
            have = {r.get("name") for r in rows}
            miss = [n for n in names if n not in have]
            if miss:
                P[f"idx-miss:{grp}"] = f"{GRP[grp]} 지수 빠짐: {', '.join(miss)}"
            # VIX는 장 시간이 달라 날짜 비교에서 뺀다 (한국 저녁엔 VIX만 하루 앞선 날짜로 나옴)
            dates = sorted({r["date"] for r in rows if r.get("date") and r.get("name") != "VIX"})
            for r in rows:
                if not r.get("date") or not dates or r.get("name") == "VIX":
                    continue
                later = [d for d in dates if d > r["date"]]
                if r.get("name") in EU_INDEX:
                    hol = set().union(*(eu_holidays(int(d[:4])) for d in later)) if later else set()
                    later = [d for d in later if d not in hol]
                lag = len(later)
                if lag >= LAG[grp]:
                    P[f"idx-old:{r['name']}"] = f"{r['name']} 날짜가 {r['date']}에 멈춤 (다른 지수는 {dates[-1]})"
                if r["name"] != "VIX" and r.get("pct") is not None and abs(r["pct"]) >= MOVE["index"]:
                    P[f"idx-move:{r['name']}"] = f"{r['name']} 하루 등락 {r['pct']:+.2f}% → 값 확인 필요"
        # 최근 일봉 누락일: 네이버 대조 결과(collect.py가 남김)
        for t, info in (ctx.get("idx_check") or {}).items():
            if info.get("error"):
                P[f"idx-naver:{t}"] = f"{info['name']} 네이버 대조 실패 (야후 값만 사용, 누락일 확인 불가)"
            elif info.get("missing"):
                P[f"idx-gap:{t}"] = f"{info['name']} 최근 일봉 누락: {', '.join(info['missing'])}"

    r = _read(out, "rates")
    if r and "rates" not in failed:
        fx = [x for x in r.get("fx") or [] if not x.get("test")]
        have = {x.get("name") for x in fx}
        miss = [n for n in expect["fx"] if n not in have]
        if miss:
            P["fx-miss"] = f"환율 빠짐: {', '.join(miss)}"
        have = {x.get("name") for x in r.get("bonds") or []}
        miss = [n for n in expect["bonds"] if n not in have]
        if miss:
            P["bond-miss"] = f"금리 빠짐: {', '.join(miss)}"
        for x in fx:
            if x.get("pct") is not None and abs(x["pct"]) >= MOVE["fx"]:
                P[f"fx-move:{x['name']}"] = f"{x['name']} 하루 등락 {x['pct']:+.2f}% → 값 확인 필요"
    return P


def run(out: Path, meta: dict, failed: list[str], ctx: dict, expect: dict, alert_file: str | None, log) -> None:
    try:
        cur = problems(out, failed, ctx, expect)
    except Exception as e:   # 점검이 갱신을 막으면 안 된다
        log(f"✗ 데이터 점검 오류: {e}")
        return
    prev = meta.get("alerts") or {}
    new = {k: v for k, v in cur.items() if k not in prev}
    fixed = {k: v for k, v in prev.items() if k not in cur}
    meta["alerts"] = cur
    for v in cur.values():
        log(f"⚠ 점검: {v}")
    if not cur:
        log("✓ 데이터 점검 이상 없음")
    if not (new or fixed) or not alert_file:
        return
    lines = [f"마켓 브레이크 데이터 점검 ({meta.get('updated', '')} 갱신)"]
    if new:
        lines += ["", "⚠️ 새로 발견"] + [f"· {v}" for v in new.values()]
    if fixed:
        lines += ["", "✅ 정상화"] + [f"· {v}" for v in fixed.values()]
    still = [v for k, v in cur.items() if k not in new]
    if still:
        lines += ["", "… 계속 이상"] + [f"· {v}" for v in still]
    Path(alert_file).write_text("\n".join(lines), encoding="utf-8")
