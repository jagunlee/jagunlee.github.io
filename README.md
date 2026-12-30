# CG Conference Timeline — automatic edition

CCCG, WADS, SWAT, STACS, SODA, SoCG, LATIN, ISAAC, FSTTCS, WALCOM, IWOCA, FOCS, STOC, SEA, ICALP, ESA의 CFP와 개최 일정을 보여주는 정적 웹사이트입니다.

이 버전은 GitHub Pages에 배포하면 **매일 오전 9시 7분(KST)** GitHub Actions가 일정을 확인하고, 검증된 변경만 자동 반영합니다. 별도 유료 서버나 API 키는 필요하지 않습니다.

## 자동 수집 순서

1. 확인된 공식 연도별 홈페이지와 학회 시리즈에서 CFP를 확인합니다.
2. 학회명·연도·공식 도메인을 검증합니다. 로그인 화면과 다른 연도 페이지는 제외합니다.
3. 공식 홈페이지가 아직 발견되지 않을 때만 WikiCFP와 검색을 이용해 공식 링크를 찾습니다.
4. 초록, 논문, 결과 발표, 최종본, 개최 일정은 각각 해당 줄에서 독립적으로 추출합니다.
5. 서로 다른 값이 발견되거나 날짜 순서가 맞지 않으면 기존 확정값을 유지합니다.
6. 미발표 일정은 빈칸으로 유지합니다. 종료된 과거 학회는 다시 덮어쓰지 않습니다.
7. 검증된 날짜별 출처를 저장하고 data.js 및 단일 HTML을 갱신합니다.

## WikiCFP 이용 방식

WikiCFP 검색 URL은 다음 형식입니다.

```text
https://www.wikicfp.com/cfp/servlet/tool.search?q=WADS+2027&year=t
```

WikiCFP의 크롤러 안내에 맞춰 요청 사이에 **최소 5.2초** 간격을 둡니다. 따라서 전체 확인에는 몇 분이 걸릴 수 있지만 GitHub Actions가 서버에서 실행하므로 사용자가 기다릴 필요는 없습니다.

## GitHub에서 배포하기

1. 이 폴더의 파일을 새 GitHub 저장소에 올립니다.
2. 저장소의 **Settings → Pages**로 이동합니다.
3. **Build and deployment → Source**를 `GitHub Actions`로 선택합니다.
4. **Actions** 탭에서 `Daily CFP update and Pages deploy`를 한 번 수동 실행합니다.
5. 이후 매일 오전 9시 7분(KST)에 자동 확인 및 배포됩니다.

저장소가 비공개인 경우 계정 플랜에 따라 GitHub Pages 사용 조건이 달라질 수 있습니다.

## 로컬 실행

```bash
python3 -m http.server 8000
```

브라우저에서 `http://localhost:8000`을 엽니다. 파일을 직접 열 수도 있지만 브라우저에 따라 로컬 스크립트 정책이 다를 수 있어 간단한 로컬 서버 사용을 권장합니다.

## 수동으로 자동 갱신 시험하기

```bash
python -m pip install -r requirements.txt
python scripts/update_conferences.py --verbose
python scripts/build_single_html.py
```

`data.json`이 원본 데이터이고, `data.js`는 웹사이트에서 바로 읽기 위한 자동 생성 파일입니다.

## 학회별 검색 설정

`conference_sources.json`에서 다음을 관리합니다.

- `aliases`: 과거 또는 대체 정식 명칭
- `seriesHomepage`: 매년 바뀌는 홈페이지를 찾기 위한 고정 시작점
- `officialDomains`: 공식 홈페이지 판별에 사용할 허용 도메인
- `years`: 격년 학회의 홀수/짝수 연도 제한

## 안전장치와 한계

- WikiCFP는 공식 링크 탐색에만 사용하고 날짜값을 직접 반영하지 않습니다.
- 날짜 추출이 애매하면 기존 값이 유지됩니다.
- PDF 안에만 CFP가 있거나, JavaScript로만 내용을 표시하거나, 봇 접속을 차단하는 사이트는 자동 추출에 실패할 수 있습니다.
- 실패한 학회는 Actions 실행 요약의 `failures`에 기록되고 다른 학회 업데이트는 계속 진행됩니다.
- 웹 검색 결과가 없거나 공식성 검증을 통과하지 못하면 추정값을 새로 만들지 않습니다.

## 파일 구조

```text
.
├── index.html
├── styles.css
├── app.js
├── data.json
├── data.js
├── conference_sources.json
├── requirements.txt
├── scripts/
│   ├── update_conferences.py
│   ├── build_single_html.py
│   └── build_site.py
└── .github/workflows/
    └── daily-update.yml
```

### ESA

ESA uses the official ALGO edition-specific ESA page. Unannounced dates remain blank; the updater does not reuse dates from another year or another ALGO event.

## Date verification policy (2026-12-30)

All 16 conferences were audited against organizer/official pages. Each confirmed field stores a source URL; unknown fields are blank, not projected from earlier years. The daily updater uses WikiCFP only to discover official sites, verifies the event identity/year, reads labelled rows independently, rejects conflicting or chronologically impossible dates, and retains confirmed archive data. In particular, the main conference dates may be narrower than workshop/AI-day programs (STACS, IWOCA, STOC, ISAAC, FSTTCS). The portable HTML is rebuilt with the same dataset each day.

A narrow, non-writing check: `python scripts/update_conferences.py --conference SEA --year 2027 --dry-run`. If an official page is unavailable or conflicting, the report records it without overwriting the dataset. Main-event dates explicitly distinguished from a wider program are protected from subsequent ambiguous umbrella dates.
