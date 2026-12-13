"""배포 점검 (2026-12-14 07:00 배포에서 app.js 등이 0바이트로 올라가 화면이 깨진 일 이후 추가).

  python scripts/sitecheck.py pre  web            배포 전: 빈 파일(0바이트)이 있으면 실패 → 배포 안 함(직전 화면 유지)
  python scripts/sitecheck.py post URL 폴더       배포 후: 실제 사이트에서 빈 파일로 나오는 게 있으면 실패
  python scripts/sitecheck.py alert "메시지"      텔레그램 알림 (TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID)

외부 패키지 없이 표준 라이브러리만 쓴다 (배포 job 에는 pip 설치를 하지 않음).
"""
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

CHECK_EXT = {".html", ".js", ".css", ".json"}   # 화면·데이터 파일만 (업로드 사진은 제외)
SKIP_NAMES = {".gitkeep"}


def targets(root: Path) -> list[Path]:
    return sorted(p for p in root.rglob("*")
                  if p.is_file() and p.suffix in CHECK_EXT and p.name not in SKIP_NAMES
                  and "uploads" not in p.relative_to(root).parts)


def pre(root: Path) -> int:
    empty = [p for p in targets(root) if p.stat().st_size == 0]
    for p in empty:
        print(f"::error::빈 파일 {p.relative_to(root)}")
    print(f"배포 전 점검: {len(targets(root))}개 중 빈 파일 {len(empty)}개")
    return 1 if empty else 0


def _live_size(url: str) -> int | None:
    req = urllib.request.Request(url, headers={"Accept-Encoding": "identity", "Cache-Control": "no-cache",
                                               "User-Agent": "market-view-sitecheck"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return len(r.read())
    except Exception as e:
        print(f"  {url} 받기 실패: {e}")
        return None


def post(base: str, root: Path, tries: int = 3, wait: int = 30) -> int:
    base = base.rstrip("/") + "/"
    files = [p for p in targets(root) if p.stat().st_size > 0]
    bad: list[str] = []
    for t in range(tries):
        time.sleep(wait)   # 배포 직후 CDN 반영 대기
        bad = []
        for p in files:
            rel = p.relative_to(root).as_posix()
            n = _live_size(base + urllib.parse.quote(rel))
            if n == 0 or n is None:
                bad.append(rel)
        print(f"배포 후 점검 {t + 1}/{tries}: {len(files)}개 중 이상 {len(bad)}개 {bad[:10]}")
        if not bad:
            return 0
    for rel in bad:
        print(f"::error::사이트에서 빈 파일/받기 실패 {rel}")
    return 1


def alert(msg: str) -> int:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    chats = [x for x in os.environ.get("TELEGRAM_CHAT_ID", "").replace(" ", "").split(",") if x]
    if not token or not chats:
        print("텔레그램 설정 없음 → 알림 생략")
        return 0
    for c in chats:
        data = urllib.parse.urlencode({"chat_id": c, "text": msg, "disable_web_page_preview": "true"}).encode()
        try:
            urllib.request.urlopen(f"https://api.telegram.org/bot{token}/sendMessage", data=data, timeout=20).read()
        except Exception as e:
            print("알림 실패:", type(e).__name__)
    return 0


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "pre":
        sys.exit(pre(Path(sys.argv[2])))
    if cmd == "post":
        sys.exit(post(sys.argv[2], Path(sys.argv[3])))
    if cmd == "alert":
        sys.exit(alert(sys.argv[2]))
    print(__doc__)
    sys.exit(2)
