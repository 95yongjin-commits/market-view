# 데일리 마켓뷰 — 작업 안내 (Claude용)

PB용 사내 참고 시황 사이트. GitHub Pages(web/) + GitHub Actions 자동 갱신. 서버 없음.
사용자는 집 PC와 회사 PC 양쪽에서 작업한다. 코딩을 하지 않는 사용자이므로 설명은 쉬운 말로.

## 작업 규칙 (반드시)
- 작업 시작 전 `git pull`, 끝나면 `git push`. 다른 PC에서 올린 변경이 있을 수 있다.
- 코드 수정·push 전에는 항상 사용자에게 먼저 묻는다. 사이트 문구는 사용자 허락 후 기입.
- 큰 화면 변경은 로컬 미리보기(스크린샷)로 먼저 보여주고 확인받는다.
- git 작성자는 저장소 로컬 설정 `95yongjin-commits` / `293265930+95yongjin-commits@users.noreply.github.com` (개인 메일 금지). 새 PC면 `git config user.name/user.email`을 저장소에만 설정.
- 커밋 메시지 끝: `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`

## 원칙 (공개 사이트·공개 저장소)
- 비밀값(KRX_ID/KRX_PW, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, DART_API_KEY)은 GitHub Secrets와 로컬 `.env`에만. 출력·커밋 금지.
- 블룸버그·데이터가이드 등 유료 데이터 사용 금지. 신규 기능에 KRX는 가급적 쓰지 않는다.
- 타사 리포트 원문·목표주가·추정치는 옮기지 않는다. 리포트 PDF는 다운로드 정보가 찍혀 있으므로 저장소에 절대 넣지 않는다.
- 화면·코드에 회사명·소속·개인 이름을 넣지 않는다(2026-11-27 사용자 요청으로 모두 제거). 회사명이 들어간 도메인 금지.

## 구조
- `scripts/collect.py`: 섹션별 수집(SECTIONS), `--only`, `--prev`(라이브 data URL 폴백) 지원. 결과는 `web/data/*.json`.
- `scripts/scan.py`: 밸류체인·테마·차트 포착기 가격(yfinance). `scripts/disclosures.py`: DART 공시(시총 8,000억 이상). `scripts/links.py`: 텔레그램 KIM봇(추천 링크·이슈 일정).
- `web/index.html` + `web/assets/*.js` (공용 헬퍼 `window.MV`). 정적 파일을 바꾸면 index.html의 `?v=` 번호를 올린다.
- 워크플로: `update.yml`(시세), `disclosures.yml`(공시 10:00·14:00·18:10), `links.yml`(봇 30분마다). 배포(deploy)는 모두 concurrency group `pages`. checkout은 `ref: main`(예약·수동 실행이 대기하는 사이 새 화면 코드가 올라와도 옛 화면으로 덮어쓰지 않게, 2026-12-04 공시 갱신이 차트 포착기 수정본을 덮어쓴 일 이후).

## 비밀번호 잠금 · 화면 구성 (2026-11-27 본 사이트 적용)
- `scripts/seal.py`: collect.py 마지막에 `web/data/*.json`을 GitHub Secret `SITE_PASSWORD`로 암호화 → `web/data/enc/`, **평문은 삭제**. Actions에서 Secret이 없거나 잠금이 실패하면 배포 중단(평문 노출 방지).
- 직전 배포본은 `load_prev` → `seal.load_sealed()`로 풀어서 읽는다. 비밀번호를 막 바꾼 직후 부분 갱신(공시·링크)은 직전본을 못 읽으므로 배포하지 않고 끝남 → 다음 전체 갱신(update.yml)이 새 비밀번호로 다시 잠근다. 비밀번호 변경 뒤에는 '데이터 갱신 및 배포'를 수동 실행하라고 안내.
- `web/assets/gate.js`: 비밀번호 입력 화면 + `data/*.json` 요청을 가로채 enc를 풀어서 돌려줌. 같은 탭에선 한 번만 입력(sessionStorage). 비밀번호는 사용자가 매달 Secret에서 직접 변경.
- `web/assets/layout.js`·`layout.css`: 탭 4개(홈·시장 데이터·섹터·종목·뉴스·공시, 휴대폰은 아래 탭), 글씨 크기 3단계. 기존 섹션(id 그대로)을 탭으로 옮기고 홈 블록(대표 지수 6개·업종 강약 TOP5)을 그린다. 홈 맨 위는 '오늘의 시장 체크' 판정 카드(#sec-guide, 2026-11-27 사용자 요청으로 복원, 휴대폰은 한 줄에 하나), 숫자 한 줄 요약은 삭제. 추천 영상은 뉴스·공시 탭 아래, 섹터별 종목은 섹터당 5개+더 보기. (mnav.js·왼쪽 메뉴는 이 구성으로 대체)
- 공개 저장소이므로 코드·화면 틀은 보이고, 데이터 내용만 보호된다. `web/uploads/`(봇 게시 사진)는 잠기지 않음.

## 갱신 시각
- GitHub 자체 예약 실행은 수 시간 지연·누락이 잦다 → 정시 실행은 cron-job.org가 workflow_dispatch로 호출, GitHub cron은 예비.
- 현재 cron-job.org: 평일 06:20·07:00 update.yml (목표: 07:30까지 데이터 준비, 08시 회의용).
- 추가 예정(사용자 설정 필요): update 9·11·13시 30분 / 16:10 / 18·23시, disclosures 10·14시 / 18:10, links 30분마다.
- cron-job.org에 넣은 GitHub 토큰 만료 2027-11-24 → 만료 전 갱신 안내.

## 데이터 주의
- 국내 종가: 야후(.KS/.KQ) 일봉 종가 = KRX 15:30 종가. **네이버 closePrice는 장 마감 후 NXT(~20:00) 체결가가 반영되어 KRX 종가가 아님** — 덮어쓰지 말 것.
- 장중 갱신분은 장중 가격(약 20분 지연).
- 차트 포착기는 최근 10거래일 거래량이 모두 0인 종목(거래정지)을 뺀다. 가격이 멈춘 채 1년이 지나면 '52주 신고가'로 잘못 잡히기 때문(2026-12-08 금양).

## 신기술 테마 추가 방법
1. 사용자가 바탕화면 `데일리 마켓 신기술 카테고리 리포트\<테마명>` 폴더에 리포트를 넣는다.
2. PDF 텍스트를 뽑아 읽고, 일정·수치는 웹 검색으로 최신 사실을 확인한다. 확인되지 않는 주장은 빼거나 "회사 측 발표 기준"으로 표기.
3. `scripts/themes.json`에 항목 추가(기존 테마 형식 그대로). 종목 `rel`: direct/indirect/expect/alt(대체 관계, 테마 지수에서 제외). 티커는 실제 존재 확인.
4. 로컬 미리보기(`collect.py --only themes`) → 사용자 확인 → push.
- 현재 테마: cpo, sst(전고체), glass(유리기판), pqc(양자암호, 2026-12-04 본 사이트 공개 → 2026-12-07 '사이버보안 · 양자암호'로 확대, 7종목 추가 본 사이트 적용).
- 화면 순서는 themes.json 역순(최근 추가가 맨 앞) — 새 테마는 배열 끝에 추가. 내용 기준일(asof)이 7일 이내면 카드에 NEW.
- 테마에 `"test": true`를 넣으면 테스트 화면(/test/)에서만 보인다. 본 사이트 공개 시 그 줄만 삭제.
- 종목에도 `"test": true`를 넣을 수 있다: 테스트 화면에서만 '추가 예정' 표시와 함께 보이고, 테마 지수에서는 빠진다(본 사이트 지수 불변). 공개 시 그 줄만 삭제. (2026-12-07 pqc에 아톤·아이티센피엔에스·파이오링크·이글루·인스피언·삼성에스디에스·LG CNS 테스트 추가)
- 테마에 `"test_patch": {...}`를 넣으면 테스트 화면에서만 그 값(name·summary·why 등)으로 덮어쓴다. 공개 시 test_patch 내용을 본 필드로 옮기고 삭제. (2026-12-07 pqc → "사이버보안 · 양자암호" 이름 변경 테스트, LG엔솔 해킹 반영)
