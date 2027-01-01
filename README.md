# 🏕️ 아이랑캠프 (Kids Camp) — 아이랑 나들이·캠핑장 지도 웹툴 (공공데이터 생활 웹툴 3탄)

> 파이프라인 #32 · **공공데이터 생활정보 웹** · 2026-12-31 (KST)
> 원천: 공공데이터포털 파일데이터 **한국관광공사 전국 야영장 등록 현황(15037499, 2026-09-23 반영본)** · 초기·유지 비용 **0원** · 로그인·인증키 불필요
> 파킹노트(`parking-note`)·오늘진료(`today-care`)와 **별도 폴더·별도 사이트** — 두 사이트 파일 무변경(중복 0건)
> **현재 상태: 라이브 배포 완료 (2027-01-01)** — 🌐 **https://limbyoungheung.github.io/kids-camp/** (HTML 6,442개 · HTTP 200 확인)
> **배포 방식**: 공개 저장소 [limbyoungheung/kids-camp](https://github.com/limbyoungheung/kids-camp) · `main` = 원천 소스, **`gh-pages` = 빌드된 정적 사이트(dist/.nojekyll 포함)** → Settings → Pages → Deploy from a branch(`gh-pages` / root)
> **자동 갱신 상태**: GitHub 앱 권한에 `workflows` 쓰기 권한이 없어 `.github/workflows/daily.yml` 은 아직 저장소에 올리지 못함(로컬 초안 `github_actions_daily.yml` 그대로 보관). GitHub 웹에서 이 파일을 `.github/workflows/daily.yml` 로 추가하고 Pages Source를 **GitHub Actions** 로 바꾸면 매일 04:00 KST 자동 갱신이 켜짐(오늘진료와 동일).

![홈 모바일](../../../downloads/kids-camp-mobile.png)
![홈 데스크톱](../../../downloads/kids-camp-desktop.png)

---

## 1. 한눈에 보기

| 항목 | 결과 |
| --- | --- |
| 원천 데이터 | **한국관광공사 전국 야영장 등록 현황** (파일데이터 15037499, `…_20260923`, CSV 1,034,861B, SHA-256 `fbbde70d…7823689`) — **로그인 없이 HTTP 200** 다운로드 |
| 수집 방법 | 데이터포털 페이지에서 **최신 첨부파일 자동 탐색**(`selectFileDataDownload.do` → `atchFileId=FILE_000000007716222`) → CSV(CP949) 다운로드 → 정규화 (`fetch_data.py`, 인증키 없음) |
| 원천 규모 | **4,672행 · 31컬럼** |
| 수록 캠핑장 | **4,672곳** · 시·도 **16** · 시·군·구 **204** |
| 유형(중복) | 일반야영장 1,774 · 오토캠핑(자동차야영장) 1,257 · 글램핑 931 · 카라반 778 · 유형 미기재 1,175 |
| 아이 동반 시설 | 물놀이장 **1,909** · 놀이터 **1,503** · 트렘폴린 795 · 온수 3,020 · 전기 3,307 · 무선인터넷 2,372 · 반려동물 가능(소형견 포함) **1,644** |
| 주변시설 | 계곡 물놀이 1,513 · 어린이놀이시설 543 · 해수욕 399 · 수영장 254 · 강/물놀이 471 · 산책로 1,959 등 11종 |
| 빌드 산출물 | `dist/` **HTML 6,442개** (상세 4,672 · 시군구 204 · 시군구×테마 1,535 · 시도 16 · 전국 테마 9 · 고정 6) · **약 112MB** (빌드 약 2초) |
| SEO | 페이지별 title·description·canonical·OG·viewport, JSON-LD(WebSite / CollectionPage / **Campground** / BreadcrumbList), `sitemap.xml` 6,441 URL, `robots.txt`, 중복 title 0 |
| 수익화 자리 | `ads.txt`(`google.com, pub-8891008381559704, DIRECT, …`) + 핵심 페이지 4,902개에 `ca-pub-8891008381559704` **광고 슬롯 주석**(승인 후 활성화) — 활성 스크립트 0 |
| 법적 페이지 | 소개 / **이용약관**(정보 정확성·면책·출처) / **개인정보처리방침**(쿠키·제3자 광고·localStorage) / 404 — 모든 페이지 하단 면책 문구 |
| 핵심 UX | 시도·시군구 필터, 캠핑 유형(오토캠핑/일반야영장/글램핑/카라반/미기재), **부대시설 체크박스 11종**(전기·온수·무선인터넷(와이파이)·물놀이장·놀이터·트렘폴린·운동시설·산책로·마트·편의점·장작판매·운동장), **반려동물**(가능/소형견/불가능), **주변시설 11종**, 키워드 검색, **카카오맵/네이버지도 연결**, **즐겨찾기(localStorage)** |
| 검증 | 정적 검증 **41/41 통과**(`verify/verify-report.json`) · Playwright 렌더·동작 **78/78 통과**(`verify/render-report.json`) · 깨진 링크 0 · 민감정보 0 · 콘솔 오류 0 |
| 금지사항 | API 키 하드코딩 0 · 유료 결제·도메인 구매 0 · 기존 파킹노트·오늘진료 무변경 · **요금·예약·전화·홈페이지·좌표 지어내기 0** |

---

## 2. 데이터 선정 — 왜 「전국 야영장 등록 현황」 파일데이터인가

후보 실호출 결과(상세: [`data-verification-2026-12-31.md`](data-verification-2026-12-31.md)):

| 후보 | 호출 | 결과 | 판정 |
| --- | --- | --- | --- |
| **① 한국관광공사 전국 야영장 등록 현황 (파일 15037499)** | 파일 CSV 직접 | **200 · 1,034,861B · 4,672행/31컬럼** | ✅ **채택** |
| ② 한국관광공사 고캠핑 정보 조회서비스_GW (오픈API 15101933) | `GoCamping/basedList` | 403 `SERVICE_KEY_IS_NOT_REGISTERED_ERROR`(30) | 활용신청 필요(보류 — 승인 시 좌표 보강 가능) |
| ③ 지자체별 무료 캠핑장 CSV | — | ①이 전 지자체 인허가 등록 현황을 통합 제공 | 불필요 |

①에는 **지역·주소·주요시설(일반/자동차/글램핑/카라반/개인 카라반/덤프스테이션)·사이트 크기·부대시설·주변이용가능시설·테마환경·안전시설(소화기/방화수/방화사/화재감지기)·반려동물출입·인허가일자**가 들어 있어 아이 동반 필터에 필요한 필드를 전부 갖췄습니다.

### 데이터에 없는 것 (지어내지 않음)

원천 파일에는 **요금·예약·운영시간·전화번호·공식 홈페이지·위도/경도 좌표**가 없습니다.
→ 해당 항목은 사이트에 만들지 않고, 상세 페이지에 "원천 데이터에 포함되어 있지 않아 제공하지 않습니다"라고 표시합니다.
→ 지도는 좌표 대신 **캠핑장 이름+주소 검색 링크**(카카오맵 `map.kakao.com/link/search/…`, 네이버지도 `map.naver.com/p/search/…`)로 연결합니다.
→ 부대시설 공란(1,177곳)은 "미기재"로 안내(없음으로 해석하지 않음), 주소 공란(5곳)은 "등재되어 있지 않습니다"로 표시, 주요시설 수가 모두 0인 1,175곳은 유형 "미기재"로 분류.

---

## 3. 파이프라인 (완전자동)

```
data.go.kr 파일데이터 15037499 페이지 ─▶ 최신 첨부파일 자동 탐색(POST selectFileDataDownload.do)
        └─▶ raw/camping_latest.csv (1.0MB, CP949 CSV 31컬럼)
                 └─▶ fetch_data.py ─▶ data/items.json (2.7MB · 4,672곳 + 집계·메타)
                             └─▶ build_site.py ─▶ dist/ (6,442 HTML · sitemap · robots · ads.txt · search-index)
                                         └─▶ verify_site.py (41검사) · render_check.py (Playwright 78검사)
```

| 파일 | 역할 |
| --- | --- |
| `fetch_data.py` | 최신 첨부파일 자동 탐색·다운로드 → CSV 정규화 → `data/items.json`. `--file`(오프라인), `--force`(재다운로드) |
| `build_site.py` | 정적 SEO HTML 6,442개 생성. 설정 상수(`SITE_NAME`, `SITE_URL`, `AD_CLIENT`, `THEMES`)는 파일 상단 |
| `assets/style.css` · `assets/app.js` | 모바일 우선 반응형 CSS · 홈 검색 · 시군구 필터 · 즐겨찾기(localStorage) (외부 라이브러리 0) |
| `verify_site.py` | 인벤토리·메타·깨진 링크 0·canonical·JSON-LD·애드센스 자리·약관 문구·민감정보 0·sitemap·검색색인·면책 문구·테마 건수 → `verify/verify-report.json` |
| `render_check.py` | 헤드리스 Chromium으로 실제 렌더(로컬 HTTP) → 360/390/768/1280px 넘침 0 · 검색·필터·즐겨찾기·상세·테마·404·콘솔 오류 0 → `verify/render-report.json` + 스크린샷 |
| `github_actions_daily.yml` | 매일 04:00 KST 크론 워크플로 초안 → 저장소 `.github/workflows/daily.yml` 로 복사 |
| `.gitignore` | `dist/`·`raw/`·`verify/screenshots/` 제외 (워크플로가 매번 새로 빌드) |

### 로컬 실행

```bash
cd work/biz-automation/32-kids-camp
python3 fetch_data.py                        # 최신 첨부파일 자동 탐색·다운로드·정규화 (~3초)
python3 fetch_data.py --file raw/camping_latest.csv   # 받아 둔 CSV 로 오프라인 정규화
python3 build_site.py                        # dist/ 빌드 (~2초 · 6,442 HTML)
python3 build_site.py --site-url https://내도메인/
python3 verify_site.py                       # 41개 검사 (모두 통과해야 종료코드 0)
LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu python3 render_check.py   # Playwright 78검사
python3 -m http.server 8000 -d dist          # 미리보기 → http://127.0.0.1:8000/
```

---

## 4. 사이트 구성

| 경로 | 내용 | 페이지 수 |
| --- | --- | ---: |
| `index.html` | 홈 — 검색(색인 지연 로드), 통계 6종, **조건별 타일 9종**(물놀이장·놀이터·글램핑·카라반·오토캠핑·반려동물·전기·와이파이·온수), **내 즐겨찾기**, 시·도 타일, 이용 안내 | 1 |
| `region/index.html` | 전국 지역 인덱스 (16개 시·도) | 1 |
| `region/{시도}/index.html` | 시·도 개요(통계·시군구 타일·조건별 칩·시설 많은 캠핑장 12곳) | 16 |
| `region/{시도}/{시군구}/index.html` | 시군구 목록 + **필터(키워드·유형·반려동물·주변시설·부대시설 체크박스 11종)** + 카드별 즐겨찾기 | 204 |
| `region/{시도}/{시군구}/{테마}/index.html` | 시군구×조건 목록 — `water`·`playground`·`glamping`·`caravan`·`auto`·`pet`·`electric`·`wifi`·`hotwater` (해당 캠핑장이 있는 경우만) | 1,535 |
| `camp/{slug}.html` | 캠핑장 상세 — 배지, 기본 정보, 사이트 구성, 부대시설·주변시설·테마 칩, 안전시설, **카카오맵/네이버지도**, 같은 시군구 다른 캠핑장, 출처·면책, 즐겨찾기 | 4,672 |
| `theme/{테마}/index.html` | 전국 조건별 페이지 — 시·도별 현황표 + 시군구 타일 + 시설 많은 예시 30곳 | 9 |
| `about.html` · `terms.html` · `privacy.html` · `404.html` | 소개(FAQ) · 이용약관 · 개인정보처리방침 · 404 | 4 |
| `sitemap.xml` · `robots.txt` · `ads.txt` · `.nojekyll` | 검색엔진·애드센스용 (sitemap 6,441 URL) | — |
| `data/search-index.json` | 홈 검색 색인 4,672건 — `[이름, 지역, slug, 유형, 주소, 부대시설]` 지연 로드 | — |

**클라이언트 동작 (서버 없음)**
- 시군구 페이지는 카드 전체를 정적 HTML로 렌더한 뒤, `assets/app.js`가 `data-*` 속성으로 필터링(모든 조건 AND). JS 없이도 전체 목록 열람 가능.
- 즐겨찾기는 `localStorage` 키 `kids-camp-favs-v1`에만 저장(서버 전송 없음). 카드·상세 페이지의 ☆ 버튼으로 추가/해제하고, 홈 "내 즐겨찾기"에 목록이 나타납니다.

---

## 5. 완전자동 갱신 (매일 04:00 KST) — 배포 절차

`github_actions_daily.yml` → 저장소 `.github/workflows/daily.yml`:

1. `cron: "0 19 * * *"` (UTC 19:00 = **KST 04:00 다음 날**) + 수동 `workflow_dispatch`
2. 체크아웃 → Python 3.12 → `fetch_data.py`(최신 첨부파일 자동 탐색·다운로드 — **시크릿 불필요**) → `build_site.py`(`vars.SITE_URL`) → `verify_site.py`(실패 시 배포 중단)
3. `data/items.json` 변경 시 봇 커밋(`kids-camp-bot`)으로 이력 보관
4. `actions/upload-pages-artifact@v3` → `actions/deploy-pages@v4`
5. 수집(1단계)이 실패하면 경고·진단 로그만 남기고 저장소에 커밋된 `data/items.json` 으로 빌드·배포를 계속함(`continue-on-error`)

### 배포 절차 (저장소 생성 권한이 있는 곳에서 1회)

이번 작업 환경의 GitHub 연결(앱)은 **새 저장소 생성 권한이 없어**(`POST /user/repos` 403) 배포는 저장소를 만든 뒤 진행합니다. 파킹노트·오늘진료와 같은 공개 저장소 구조입니다.

1. GitHub에서 공개 저장소 **`limbyoungheung/kids-camp`** 생성 (README 없이 빈 저장소)
2. 로컬 폴더를 그대로 푸시:
   ```bash
   cd work/biz-automation/32-kids-camp
   git remote add origin https://github.com/limbyoungheung/kids-camp.git   # 있으면 생략
   git push -u origin main
   ```
   (원격이 없으면 `gh repo create` 대신 웹에서 만든 뒤 위 주소로 push)
3. 저장소 → **Add file → Create new file** → 경로 `.github/workflows/daily.yml` 에 `github_actions_daily.yml` 내용을 붙여 커밋 (GitHub 앱에는 workflows 파일 쓰기 권한이 없어 `git push` 로는 추가되지 않음 — 오늘진료와 동일)
4. Settings → **Pages → Build and deployment → Source: GitHub Actions**
5. Settings → **Actions → General → Workflow permissions: Read and write permissions**
6. (선택) Settings → Secrets and variables → Actions → Variables → `SITE_URL` = `https://limbyoungheung.github.io/kids-camp/`
7. Actions 탭 → "아이랑캠프 일일 갱신·배포" → **Run workflow** (또는 매일 04:00 KST 자동 실행)

→ 라이브 주소(예정): **https://limbyoungheung.github.io/kids-camp/**

---

## 6. 개인정보·책임 한계

- 하단 표기: `경기도 용인시 처인구`까지만 (상세 주소·전화번호·개인 이름·`qc-note.kr` **0건** — 정적 검증으로 확인). 운영 표기는 오늘진료와 동일한 사업자 정보(`비에이치(BH) · 사업자등록번호 120-43-01203`)와 문의 메일만 사용.
- 모든 페이지에 면책 문구: **"운영 여부·요금·예약 가능 여부는 변동될 수 있으니 방문 전 공식 홈페이지나 전화로 확인하세요."**
- 상세 페이지에 "요금·예약·운영시간·전화번호·공식 홈페이지는 원천 데이터에 포함되어 있지 않아 제공하지 않습니다" 안내.
- 캠핑장 전화번호·요금은 원천에 없으므로 `tel:` 링크 0건, 임의 금액 표기 0건.
- 이용약관 제3조(정보 정확성 및 면책), 개인정보처리방침(수집 없음·localStorage·제3자 광고 쿠키) 명시.

---

## 7. 검증 결과 (2026-12-31 KST)

- **정적 검증 41/41 통과** — `verify/verify-report.json`
  - 상세 4,672 = 원천 항목 · 시도 16 · 시군구 204 · 전국 테마 9 · 시군구×테마 1,535 · 고정 6
  - 중복 title 0 · description 200자 이하 · canonical 전 페이지 일치 · JSON-LD 11,341블록 파싱 성공
  - 내부 링크·자산 **237,229개 검사 → 깨짐 0** · 외부 링크 허용 도메인만(data.go.kr·카카오맵·네이버지도)
  - 면책 문구·하단 표기 전 페이지 · 민감정보 0 · 활성 애드센스 0 · ads.txt 형식 · sitemap 6,441 = HTML 6,442 − 404
  - 테마 건수 9종 원천 계산값 일치 · 시군구 페이지 카드 합 4,672 = 원천 항목
- **Playwright 렌더·동작 78/78 통과** — `verify/render-report.json`
  - 홈(1280×800 → `downloads/kids-camp-desktop.png`, 390×844 → `downloads/kids-camp-mobile.png`) 육안 검수
  - 홈 검색(가평 물놀이장 40곳+)·결과 없음 안내·헤더 검색 이동·즐겨찾기 빈 안내
  - 가평군 318곳: 글램핑 113 · 반려동물 가능 119 · 계곡 물놀이 161 · 놀이터 80 · 놀이터+물놀이장 59 · 키워드 '물놀이' 216 · 결과 없음 0 · 초기화 318
  - 즐겨찾기 추가 → 새로고침 유지 → 홈 목록 반영 → 링크 이동 → 해제
  - 상세: 카카오맵/네이버지도 링크·면책·요금 미제공 안내·데이터 출처 링크·JSON-LD Campground·즐겨찾기 버튼·미기재 안내
  - 테마(물놀이장 1,909)·시군구×테마·소개/약관/개인정보/404(noindex)
  - 360·390·768·1280px 가로 넘침 0 · **콘솔 오류 0** · 활성 애드센스 요소 0
- 스크린샷: `downloads/kids-camp-mobile.png`, `downloads/kids-camp-desktop.png`, `verify/screenshots/*.png`

---

## 8. 이어서 할 수 있는 것 (선택)

- **고캠핑 API(15101933) 활용신청 승인 시**: 좌표·상세 소개·이미지를 보강해 진짜 지도 임베드/거리순 정렬 추가 (현재는 이름+주소 검색 링크).
- AdSense 승인 후 `build_site.py`의 `ads_comment()` 주석을 해제하고 `data-ad-slot`에 광고 단위 ID 입력 → 재빌드.
- 첫 배포 후 Search Console·네이버 서치어드바이저에 `sitemap.xml` 제출.
