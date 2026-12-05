# 통합 자동 게시 (송파구 + 식품·유통 + 경기도)

처음 작성 2026-10-28. 교수님 지시: "클라우드에서 경기도 식품 유통을 다 넣으면 안 되나" → 예약 작업 하나로 세 출처를 한 번에 처리한다. PC 없이 클라우드에서 돈다.
예약 작업이 이 문서를 읽고 그대로 따른다. 출처별 세부 규칙은 각 문서가 기준이다.

## 0. 순서 (한 회차)
1. 준비: 저장소 클론, `git fetch` 후 최신 redesign 기준으로 작업.
2. **송파구** — docs/songpa-auto-publish.md 전체(메일 Gmail 커넥터 → **1-B 구청 누리집 보도자료·공지사항**, 사진 3-0·3-A·3-B, 라벨).
3. **식품·유통** — docs/food-auto-publish.md + docs/canva-card.md (농식품부·식약처, 한 번에 최대 4건, 엠바고 확인).
3-B. **공공데이터(2026-12-05 추가)** — docs/public-data-auto-publish.md 전체. 공정거래위원회 보도자료(korea.kr 경유, 회차마다 최대 2건), **이번 주 장바구니**(월요일 첫 회차, aT 가격 API), **이달의 밥상 전망**(매월 첫 주, KREI 농업관측 월보).
4. ~~경기도~~ — **2026-11-15 교수님 "경기도껀 보지말자"로 중단.** 경기도뉴스포털은 보지 않고 보고에도 적지 않는다. 다시 하라는 지시가 있을 때만 docs/gyeonggi-auto-publish.md를 따른다.
4-B. **칼럼니스트 원고(박현·단지팀장)** — docs/column-publish.md 6절(Gmail `(from:lnclaim@naver.com OR from:taki102@naver.com) -label:뉴스더힐-처리 newer_than:14d`, 원고 그대로, 필자 대표 이미지). 교수님 11/13 "박현 칼럼 안올라갔는데" → "응", "단지팀장것도 있자나".
4-C. **교수님 칼럼 초안(최경집 교수의 시선)** — 2026-12-01 교수님 "오늘 내칼럼이 안들어갓는데" → "그냥 올려". `articles/`에서 `author: 최경집`이고 `draft: true`인 글 중 front matter `date`가 오늘이거나 지난 것은 확인을 기다리지 않고 `draft: true` 줄만 지워 게시한다. 본문·제목·date·time은 고치지 않는다(본문이 그 날짜 기준으로 쓰였으므로 게시일도 그대로 둔다. 12/1 교수님 선택 "11/30 날짜로 게시"). date가 미래인 초안은 그날 회차까지 둔다. 보고에 칼럼 제목 한 줄을 적는다.
5. 송파구·식품·유통·칼럼에서 쓴 글을 **한 번에 검증·빌드·배포**한다(docs/songpa-auto-publish.md 5~6절). 배포를 출처마다 따로 하지 않는다.
6. 송파구·칼럼 메일 라벨(Label_14 '뉴스더힐-처리') 붙이기, 브라우저 탭 닫기, 보고.

## 1. 공통 규칙
- 필자 `author: 뉴스더힐 편집국`(칼럼은 필자명: `박현 손해사정사`, `단지팀장(백효연)`). `time`은 실제 게시 시각(현재보다 뒤로 두지 않음). slug 번호는 그날 마지막 번호 다음부터 출처 순서대로 이어서 붙인다.
- 세 출처 사이 같은 소식(예: 송파구와 경기도가 같은 행사)이 있으면 한 건만 쓴다. `articles/`에 이미 있는 내용은 쓰지 않는다.
- 한 회차 전체 최대 12건. 넘치면 식품 안전(회수) → 송파구 → 식품·유통 → 경기도 순으로 우선.
- Claude in Chrome은 "되면 쓰는" 선택 사항. 없으면 각 문서의 브라우저 없는 방법(Gmail 커넥터, WebFetch, 자체 카드 docs/news-card-style.md)으로 진행하고, 원문 그대로 확인 못 한 문장은 인용하지 않는다. 식약처 PDF를 못 읽으면 그 건은 건너뛴다.
- 한 출처에서 막혀도(사이트 접속 실패 등) 나머지 출처는 계속한다. 막힌 출처는 보고에 적는다.
- 검증에서 판단이 서지 않는 건은 게시하지 않는다(`draft: true`로만 올리고 보고).

## 2. 보고 (한국어 존댓말, "교수님" 호칭, 짧게)
출처별로 한 줄씩(칼럼을 올렸으면 한 줄 추가, 공정위·장바구니·밥상 전망은 docs/public-data-auto-publish.md 5절): 게시한 기사 제목·이미지 종류(제공 사진/Canva 카드/자체 카드·사진 교체 대기), 건너뛴 것과 이유. 세 출처 모두 새 자료가 없으면 "새 보도자료 없음" 한 줄.

## 3. 클라우드에서 출처 읽는 법 (2026-10-30 확인)
- 허용 도메인(mafra.go.kr, mfds.go.kr, korea.kr, gnews.gg.go.kr)은 교수님이 10/30 claude.ai 설정에 추가했다. 12/5 클라우드 환경(Default)에 www.korea.kr·korea.kr·apis.data.go.kr·krei.re.kr·www.krei.re.kr·aglook.krei.re.kr 추가.
- 11/13: gnews.gg.go.kr은 `curl`에 429(요청 제한)가 돌아왔다. 우회(헤더 바꾸기 등)는 하지 않는다.
- 그래도 클라우드 `curl`로는 mafra.go.kr·mfds.go.kr·gnews.gg.go.kr 접속이 끊긴다(connection reset). **korea.kr은 된다.**
- 식품·유통: 정책브리핑 목록 `https://www.korea.kr/briefing/pressReleaseList.do?pageIndex=N`(1~12쪽)에서 농식품부·식약처 글을 고르고, 글 페이지의 `/common/download.do?fileId=…&tblKey=GMN`로 PDF를 받아 `pdftotext -layout`으로 읽는다. 농식품부 사진 zip도 같은 방법으로 받는다. PDF 첫 줄 보도시점(엠바고) 확인.
- 경기도: gnews는 WebFetch(web-fetch 에이전트)로만 읽힌다. 목록·상세가 SERVER_ERROR로 자주 실패하니 읽힌 글만 쓴다. 본문 이미지(.webp)는 클라우드에서 못 받으므로 자체 카드를 쓴다.
