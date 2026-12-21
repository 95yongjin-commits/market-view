"""키맨 레이더 (테스트 화면 /test/ 전용 섹션 'keyman')

시장 주도 산업의 핵심 인물(아모데이·젠슨 황·머스크·올트먼)에 관한 소식을 모으고,
제목에 나온 관심 분야 단어를 주 단위로 센다.
  - 출처: 구글 뉴스 RSS(해외·국내 검색) + 회사 공식 사이트(앤트로픽·엔비디아·오픈AI, 구글 뉴스 site: 검색)
  - 제목·링크만 저장(본문 저장·요약 없음). 유료 기사도 제목·링크까지만.
  - 실행마다 직전 데이터와 합쳐 최근 90일을 쌓는다. 구글 뉴스는 기간 내 관련도순 100건만 주므로
    평소엔 최근 1일만 받고(오늘 기사 누락 방지), 직전 데이터가 없을 때만 30일로 채운다.
인물을 늘리려면 KEYMEN에 항목을 추가한다.
"""
from __future__ import annotations

import email.utils
import re
import time
from datetime import datetime, timedelta

import requests

from collect import KST, UA, _clean, _rss_items, log, now_kst

GN = "https://news.google.com/rss/search"
KEEP_DAYS = 90

KEYMEN = [
    # official: 회사 공식 발표(구글 뉴스 site: 검색). 보도는 must 단어가 제목에 있어야 인정(동명이인·가족 기사 제외)
    {
        "id": "amodei", "name": "다리오 아모데이", "role": "앤트로픽 CEO", "official": "Anthropic",
        "feeds": [
            # (구분, 지역, 검색어, 언어)
            ("official", "global", "site:anthropic.com", "en"),
            ("news", "global", '"Dario Amodei"', "en"),
            ("news", "kr", '"다리오 아모데이" OR (아모데이 -다니엘라)', "ko"),
        ],
        "must": re.compile(r"Dario|다리오|아모데이|Amodei", re.I),
        "exclude": re.compile(r"다니엘라|Daniela", re.I),
    },
    {
        "id": "altman", "name": "샘 올트먼", "role": "오픈AI CEO", "official": "OpenAI",
        "feeds": [
            ("official", "global", "site:openai.com/index", "en"),
            ("news", "global", '"Sam Altman"', "en"),
            ("news", "kr", '"샘 올트먼" OR 올트먼 OR 알트먼', "ko"),
        ],
        "must": re.compile(r"Altman|올트먼|알트먼", re.I),
    },
    {
        "id": "musk", "name": "일론 머스크", "role": "테슬라·스페이스X·xAI CEO", "official": "",
        "feeds": [
            ("news", "global", '"Elon Musk"', "en"),
            ("news", "kr", '"일론 머스크" OR 머스크', "ko"),
        ],
        "must": re.compile(r"Musk|머스크", re.I),
        "exclude": re.compile(r"킴벌|Kimbal|메이 머스크|Maye Musk", re.I),
    },
    {
        "id": "huang", "name": "젠슨 황", "role": "엔비디아 CEO", "official": "NVIDIA",
        "feeds": [
            ("official", "global", "site:nvidianews.nvidia.com", "en"),
            ("news", "global", '"Jensen Huang"', "en"),
            ("news", "kr", '"젠슨 황" OR 젠슨황', "ko"),
        ],
        "must": re.compile(r"Jensen|젠슨", re.I),
    },
]
# 관심 분야: 제목에 이 단어가 있으면 해당 분야로 센다
FIELDS = {
    "바이오·신약": ["biology", "biotech", "drug", "drugs", "medicine", "disease", "diseases", "cancer", "protein",
               "genome", "genomic", "gene", "life sciences", "pharma",
               "생물", "바이오", "신약", "질병", "항암", "암 치료", "단백질", "유전체", "유전자", "생명과학", "제약"],
    "헬스케어": ["health", "healthcare", "hospital", "clinical", "doctor", "doctors", "patients", "medical",
             "의료", "헬스케어", "병원", "임상", "의사", "환자"],
    "반도체·인프라": ["chip", "chips", "GPU", "GPUs", "TPU", "TPUs", "compute", "data center", "data centers",
                "semiconductor", "hardware", "HBM", "memory",
                "반도체", "칩", "데이터센터", "컴퓨팅", "인프라", "메모리", "HBM"],
    "에너지·전력": ["energy", "power", "electricity", "grid", "nuclear", "gigawatt", "gigawatts",
               "에너지", "전력", "원전", "전기료", "전력망"],
    "일자리·경제": ["jobs", "job", "employment", "labor", "workers", "economy", "unemployment", "white-collar",
               "일자리", "고용", "실업", "노동", "경제"],
    "안전·보안": ["safety", "risk", "risks", "security", "cyber", "cybersecurity", "rogue", "safeguards", "danger",
              "dangerous", "안전", "위험", "보안", "해킹", "사이버"],
    "정책·규제": ["regulation", "policy", "Congress", "export", "export controls", "China", "government",
              "Pentagon", "White House", "규제", "정책", "수출", "정부", "중국", "법안", "국방"],
    "로봇·우주": ["robot", "robots", "robotics", "humanoid", "Optimus", "space", "SpaceX", "Starship", "satellite", "Starlink",
              "로봇", "휴머노이드", "옵티머스", "우주", "스페이스X", "스타십", "위성", "스타링크"],
    "자율주행·전기차": ["robotaxi", "self-driving", "autonomous", "FSD", "EV", "EVs", "electric vehicle", "Tesla",
                 "로보택시", "자율주행", "전기차", "테슬라"],
    "수학·과학": ["math", "mathematics", "science", "scientific", "research", "Nobel", "physics",
              "수학", "과학", "연구", "노벨"],
}
_FIELD_RX = {
    f: re.compile("|".join(
        (rf"\b{re.escape(w)}\b" if re.match(r"^[A-Za-z \-]+$", w) else re.escape(w)) for w in words), re.I)
    for f, words in FIELDS.items()
}


def _fetch(kind: str, region: str, q: str, lang: str, official: str = "", window: str = "30d") -> list[dict]:
    hl, gl, ceid = ("ko", "KR", "KR:ko") if lang == "ko" else ("en-US", "US", "US:en")
    # 구글 뉴스는 요청이 몰리면 429(잠시 차단)를 준다 → 기다렸다 다시 시도, 브라우저 UA도 번갈아 사용
    for i, wait in enumerate((0, 6, 20)):
        time.sleep(wait)
        r = requests.get(GN, params={"q": f"{q} when:{window}", "hl": hl, "gl": gl, "ceid": ceid},
                         headers=UA if i % 2 else {"User-Agent": "Mozilla/5.0"}, timeout=15)
        if r.status_code not in (429, 503):
            break
    r.raise_for_status()
    out = []
    for it in _rss_items(r.content):
        title = _clean(it["title"])
        try:
            dt = email.utils.parsedate_to_datetime(it["pub"]).astimezone(KST)
        except Exception:
            continue
        src = official if kind == "official" else ""
        m = re.match(r"^(.*) - ([^-]+)$", title)
        if m:
            title, s2 = m.group(1).strip(), m.group(2).strip()
            src = src or s2
        title = title.lstrip("-–· ").strip()
        if len(title) < 6 or title.lower() in ("anthropic", "news") or "opens in new tab" in title.lower():
            continue
        out.append({"t": dt.strftime("%Y-%m-%d %H:%M"), "kind": kind, "region": region, "src": src,
                    "title": title, "url": (it["link"] or "").strip()})
    return out


def _key(title: str) -> str:
    return re.sub(r"[\W_]+", "", title.lower())[:40]


def _weeks(items: list[dict], n: int = 8) -> list[dict]:
    """최근 n주(월요일 시작) 분야별 건수. 맨 뒤가 이번 주."""
    today = now_kst().date()
    mon = today - timedelta(days=today.weekday())
    weeks = []
    for i in range(n - 1, -1, -1):
        s = mon - timedelta(weeks=i)
        e = s + timedelta(days=7)
        its = [x for x in items if s.isoformat() <= x["t"][:10] < e.isoformat()]
        weeks.append({"wk": f"{s.month}/{s.day}", "n": len(its),
                      "f": {f: sum(f in x["fields"] for x in its) for f in FIELDS}})
    return weeks


def collect_keyman(ctx: dict) -> dict:
    prev = (ctx.get("load_prev") or (lambda n: None))("keyman") or {}
    prev_by = {p["id"]: p for p in prev.get("people", [])}
    cutoff = (now_kst() - timedelta(days=KEEP_DAYS)).strftime("%Y-%m-%d")
    people, ok = [], 0
    for km in KEYMEN:
        # 구글 뉴스는 기간 안에서 '관련도순 100건'만 준다 → 30일로 검색하면 오늘 기사가 빠진다(2026-12-21 확인).
        # 직전 데이터가 있으면 최근 1일만 받아 쌓고(하루 8번·주말 3번 갱신이라 빈틈 없음), 처음일 때만 30일로 채운다.
        window = "1d" if (prev_by.get(km["id"]) or {}).get("items") else "30d"
        got, status = [], []
        for kind, region, q, lang in km["feeds"]:
            try:
                rows = _fetch(kind, region, q, lang, km["official"], window)
                if kind != "official":
                    ex = km.get("exclude")
                    rows = [x for x in rows if km["must"].search(x["title"]) and not (ex and ex.search(x["title"]))]
                got += rows
                status.append(f"{kind}/{region}:{len(rows)}")
                ok += 1
            except Exception as e:
                status.append(f"{kind}/{region}:ERR")
                log("키맨 뉴스 실패", km["id"], q, e)
            time.sleep(2)   # 연속 요청 간격
        log("키맨", km["id"], ", ".join(status))
        # 새로 받은 것 우선(공식 표시 유지), 직전 목록과 합쳐 중복 제거
        merged, seen = [], set()
        for x in got + (prev_by.get(km["id"], {}).get("items") or []):
            k = _key(x["title"])
            if k in seen or x["t"][:10] < cutoff:
                continue
            seen.add(k)
            x["fields"] = [f for f, rx in _FIELD_RX.items() if rx.search(x["title"] + " ")]
            merged.append(x)
        merged.sort(key=lambda x: x["t"], reverse=True)
        people.append({"id": km["id"], "name": km["name"], "role": km["role"], "official": km["official"],
                       "items": merged[:600], "weeks": _weeks(merged)})
    if not ok:
        raise RuntimeError("키맨 뉴스 수신 실패")
    return {"people": people, "fields": list(FIELDS.keys()), "keep_days": KEEP_DAYS}
