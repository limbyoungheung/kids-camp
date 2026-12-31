#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
render_check.py — 빌드된 dist/ 를 헤드리스 Chromium(Playwright)으로 실제 렌더해 동작·반응형 점검

  · 홈(데스크톱 1280×800 · 모바일 390×844) 스크린샷 → /workspace/downloads/kids-camp-desktop.png · kids-camp-mobile.png
  · 홈 검색(색인 지연 로드) · 헤더 검색 이동
  · 시군구 목록 필터(유형·반려동물·주변시설·부대시설 체크박스·키워드·초기화·결과 없음)
  · 즐겨찾기(localStorage) 추가→새로고침 유지→홈 목록 반영→해제
  · 상세 페이지(배지·지도 링크·데이터 출처·면책·JSON-LD·즐겨찾기 버튼·정보 없음 안내)
  · 지역 인덱스·시도·테마·시군구×테마·소개/약관/개인정보/404
  · 360·390·768·1280px 가로 넘침(overflow) 0 · 콘솔 오류 0 · 활성 애드센스 요소 0

실행: LD_LIBRARY_PATH=/workspace/.pwlibs/root/usr/lib/x86_64-linux-gnu python3 render_check.py
"""
from __future__ import annotations

import json
import pathlib
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parent
DIST = (ROOT / "dist").resolve()
OUT = ROOT / "verify"
SHOTS = OUT / "screenshots"
DOWNLOADS = ROOT.parent.parent.parent / "downloads"


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):  # noqa: A003
        pass


def start_server():
    handler = partial(QuietHandler, directory=str(DIST))
    srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}/"


TYPE_LABEL = {"auto": "오토캠핑", "gen": "일반야영장", "glamp": "글램핑", "caravan": "카라반"}
FAC_LABEL = {
    "전기": "전기", "온수": "온수", "무선인터넷": "무선인터넷(와이파이)", "물놀이장": "물놀이장",
    "놀이터": "놀이터", "트렘폴린": "트렘폴린", "운동시설": "운동시설", "산책로": "산책로",
    "마트.편의점": "마트·편의점", "장작판매": "장작판매", "운동장": "운동장", "덤프스테이션": "덤프스테이션",
}


def card_q(it: dict) -> str:
    return " ".join([it["n"], it["sg"], it["sd"], it["a"], " ".join(FAC_LABEL.get(x, x) for x in it["f"]),
                     " ".join(it["ar"]), " ".join(TYPE_LABEL[t] for t in it["t"]), it["pet"]]).lower()


def main() -> int:
    try:
        from playwright.sync_api import sync_playwright
    except Exception as e:  # noqa: BLE001
        print("playwright 없음:", e)
        return 2
    SHOTS.mkdir(parents=True, exist_ok=True)
    DOWNLOADS.mkdir(parents=True, exist_ok=True)
    srv, base_url = start_server()

    data = json.loads((ROOT / "data" / "items.json").read_text(encoding="utf-8"))
    meta, items = data["meta"], data["items"]
    gap = [it for it in items if it["sg"] == "가평군" and it["ss"] == "gyeonggi"]
    n_all = len(gap)

    results = {"ok": True, "checks": [], "console_errors": [], "screenshots": []}

    def check(name, ok, detail=""):
        results["checks"].append({"name": name, "ok": bool(ok), "detail": str(detail)})
        if not ok:
            results["ok"] = False
        print(("✅" if ok else "❌"), name, "—", detail)

    def url(rel):
        return base_url + rel

    def shot(pg, name, save_as=None, full=False):
        p = SHOTS / name
        pg.screenshot(path=str(p), full_page=full)
        results["screenshots"].append(str(p.relative_to(ROOT)))
        if save_as:
            q = DOWNLOADS / save_as
            pg.screenshot(path=str(q), full_page=full)
            results["screenshots"].append(str(save_as))
        return p

    # 상세 표본: 물놀이장·놀이터 둘 다 있고 주소 있는 곳 / 정보 없는 곳
    sample = next(it for it in items if "물놀이장" in it["f"] and "놀이터" in it["f"] and it["a"])
    nofac = next(it for it in items if not it["f"])
    noaddr = next(it for it in items if not it["a"])

    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1280, "height": 800}, locale="ko-KR")
        pg = ctx.new_page()
        pg.on("console", lambda m: results["console_errors"].append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: results["console_errors"].append("pageerror: " + str(e)))

        def overflow():
            return pg.evaluate("[document.documentElement.scrollWidth, document.documentElement.clientWidth]")

        # ---------- 홈 · 데스크톱 ----------
        pg.set_viewport_size({"width": 1280, "height": 800})
        pg.goto(url("index.html"))
        pg.wait_for_timeout(300)
        check("홈 제목", "아이랑캠프" in pg.title(), pg.title())
        sw, cw = overflow()
        check("홈 데스크톱(1280) 가로 넘침 없음", sw <= cw, f"{sw}/{cw}")
        check("홈 통계 6칸", pg.locator(".stats .stat").count() == 6, str(pg.locator(".stats .stat").count()))
        check("홈 조건별 카드 9개", pg.locator(".topic-card").count() == 9, str(pg.locator(".topic-card").count()))
        check("홈 시·도 타일 16개", pg.locator(".grid-sido .tile").count() == 16, str(pg.locator(".grid-sido .tile").count()))
        check("홈 활성 애드센스 요소 0", pg.locator("ins.adsbygoogle").count() == 0, "")
        shot(pg, "01_home_desktop_1280.png", "kids-camp-desktop.png")

        # ---------- 홈 · 모바일 ----------
        pg.set_viewport_size({"width": 390, "height": 844})
        pg.wait_for_timeout(200)
        sw, cw = overflow()
        check("홈 모바일(390) 가로 넘침 없음", sw <= cw, f"{sw}/{cw}")
        shot(pg, "02_home_mobile_390.png", "kids-camp-mobile.png")

        # ---------- 홈 검색 ----------
        pg.fill("#home-search", "가평 물놀이장")
        pg.wait_for_timeout(1500)
        n = pg.locator("#home-results li").count()
        check("홈 검색 결과(가평 물놀이장)", n > 0, f"{n}건 · {pg.inner_text('#home-search-status')}")
        if n:
            shot(pg, "03_home_search_mobile_390.png")
        pg.fill("#home-search", "존재하지않는캠핑장xyz")
        pg.wait_for_timeout(400)
        check("홈 검색 결과 없음 안내",
              pg.locator("#home-results li").count() == 0 and "없습니다" in pg.inner_text("#home-search-status"),
              pg.inner_text("#home-search-status"))
        pg.fill("#home-search", "강동그린웨이")
        pg.wait_for_timeout(400)
        first_href = pg.locator("#home-results li a").first.get_attribute("href") if pg.locator("#home-results li a").count() else ""
        check("홈 검색 결과 링크 형식", first_href.startswith("./camp/") and first_href.endswith(".html"), first_href)

        # ---------- 헤더 검색 → 이동 ----------
        pg.fill(".header-search input[name='q']", "제주 글램핑")
        pg.press(".header-search input[name='q']", "Enter")
        pg.wait_for_timeout(1500)
        check("헤더 검색 → 홈 검색 이동", "index.html?q=" in pg.url and pg.locator("#home-results li").count() > 0,
              f"{pg.url.split('/')[-1]} · {pg.locator('#home-results li').count()}건")

        # ---------- 즐겨찾기 비어 있음 ----------
        pg.goto(url("index.html"))
        pg.wait_for_timeout(200)
        check("홈 즐겨찾기 빈 안내", "아직 즐겨찾기한" in pg.inner_text("#fav-list"), pg.inner_text("#fav-list")[:40])

        # ---------- 지역 인덱스 → 시도 ----------
        pg.goto(url("region/index.html"))
        pg.wait_for_timeout(200)
        check("지역 인덱스 시·도 16개", pg.locator(".tile").count() == 16, str(pg.locator(".tile").count()))
        pg.goto(url("region/gyeonggi/index.html"))
        pg.wait_for_timeout(200)
        check("시도(경기도) 페이지 제목", "경기도" in pg.locator("h1").inner_text(), pg.locator("h1").inner_text())
        check("시도 시군구 타일 30개", pg.locator(".grid-sgg .tile").count() == 30, str(pg.locator(".grid-sgg .tile").count()))

        # ---------- 시군구 목록 + 필터 ----------
        pg.set_viewport_size({"width": 390, "height": 844})
        pg.goto(url("region/gyeonggi/gapyeong-gun/index.html"))
        pg.wait_for_timeout(300)
        total_cards = pg.locator("#camp-list .camp-card").count()
        check("가평군 카드 수 = 원천 건수", total_cards == n_all, f"{total_cards}/{n_all}")
        sw, cw = overflow()
        check("시군구 모바일(390) 가로 넘침 없음", sw <= cw, f"{sw}/{cw}")
        shot(pg, "04_sigungu_mobile_390.png")

        def vis():
            return pg.locator("#camp-list .camp-card:not([hidden])").count()

        exp_glamp = sum(1 for it in gap if "glamp" in it["t"])
        pg.select_option("#filter-type", "glamp")
        pg.wait_for_timeout(100)
        check("필터: 글램핑", vis() == exp_glamp, f"{vis()}/{exp_glamp}")
        pg.click("#filter-reset")
        pg.wait_for_timeout(100)
        check("필터 초기화 → 전체", vis() == n_all, f"{vis()}/{n_all}")

        exp_pet = sum(1 for it in gap if it["pet"] in ("가능", "가능(소형견)"))
        pg.select_option("#filter-pet", "ok")
        pg.wait_for_timeout(100)
        check("필터: 반려동물 가능", vis() == exp_pet, f"{vis()}/{exp_pet}")
        pg.click("#filter-reset")

        exp_around = sum(1 for it in gap if "계곡 물놀이" in it["ar"])
        pg.select_option("#filter-around", "계곡 물놀이")
        pg.wait_for_timeout(100)
        check("필터: 주변시설(계곡 물놀이)", vis() == exp_around, f"{vis()}/{exp_around}")
        pg.click("#filter-reset")

        exp_play = sum(1 for it in gap if "놀이터" in it["f"])
        pg.check('input[name="fac"][value="놀이터"]')
        pg.wait_for_timeout(100)
        check("필터: 부대시설 놀이터", vis() == exp_play, f"{vis()}/{exp_play}")
        exp_play_water = sum(1 for it in gap if "놀이터" in it["f"] and "물놀이장" in it["f"])
        pg.check('input[name="fac"][value="물놀이장"]')
        pg.wait_for_timeout(100)
        check("필터: 놀이터+물놀이장", vis() == exp_play_water, f"{vis()}/{exp_play_water}")
        check("필터 상태 문구", "표시" in pg.inner_text("#filter-status"), pg.inner_text("#filter-status"))
        shot(pg, "05_sigungu_filtered_mobile_390.png")
        pg.click("#filter-reset")
        pg.wait_for_timeout(100)
        check("필터 초기화(체크박스 포함)", vis() == n_all, f"{vis()}/{n_all}")

        exp_q = sum(1 for it in gap if all(t in card_q(it) for t in "물놀이".split()))
        pg.fill("#filter-q", "물놀이")
        pg.wait_for_timeout(150)
        check("필터: 키워드 '물놀이'", vis() == exp_q, f"{vis()}/{exp_q}")

        pg.fill("#filter-q", "존재하지않는캠핑장zzz")
        pg.wait_for_timeout(150)
        check("필터: 결과 없음 안내",
              vis() == 0 and pg.locator("#filter-empty").is_visible() and "0곳" in pg.inner_text("#filter-status"),
              pg.inner_text("#filter-status"))
        pg.click("#filter-reset")
        pg.wait_for_timeout(100)

        # ---------- 즐겨찾기: 추가 → 새로고침 유지 → 홈 반영 → 해제 ----------
        first_card = pg.locator("#camp-list .camp-card").first
        fav_btn = first_card.locator(".fav-btn")
        fav_slug = fav_btn.get_attribute("data-fav")
        fav_name = fav_btn.get_attribute("data-name")
        fav_btn.click()
        pg.wait_for_timeout(150)
        check("즐겨찾기 추가 → pressed", fav_btn.get_attribute("aria-pressed") == "true", fav_btn.inner_text())
        pg.reload()
        pg.wait_for_timeout(300)
        btn_after = pg.locator(f'.fav-btn[data-fav="{fav_slug}"]').first
        check("새로고침 후 즐겨찾기 유지(localStorage)", btn_after.get_attribute("aria-pressed") == "true",
              btn_after.inner_text())
        stored = pg.evaluate("window.localStorage.getItem('kids-camp-favs-v1') || ''")
        check("localStorage 저장 확인", fav_slug in stored, stored[:120])
        pg.goto(url("index.html"))
        pg.wait_for_timeout(300)
        fav_text = pg.inner_text("#fav-list")
        check("홈 즐겨찾기 목록 반영", fav_name in fav_text and "1곳" in pg.inner_text("#fav-count"), fav_text[:80])
        fav_href = pg.locator("#fav-list a").first.get_attribute("href") if pg.locator("#fav-list a").count() else ""
        check("홈 즐겨찾기 링크 형식", fav_href.startswith("./camp/") and fav_href.endswith(".html"), fav_href)
        shot(pg, "06_home_fav_mobile_390.png")
        pg.locator("#fav-list a").first.click()
        pg.wait_for_timeout(400)
        check("홈 즐겨찾기 링크 이동", fav_name in pg.locator("h1").inner_text(), pg.locator("h1").inner_text())
        # 해제
        pg.goto(url(f"region/gyeonggi/gapyeong-gun/index.html"))
        pg.wait_for_timeout(200)
        b2 = pg.locator(f'.fav-btn[data-fav="{fav_slug}"]').first
        b2.click()
        pg.wait_for_timeout(150)
        check("즐겨찾기 해제 → pressed false", b2.get_attribute("aria-pressed") == "false" and
              pg.evaluate("window.localStorage.getItem('kids-camp-favs-v1') || ''") in ("", "{}"),
              pg.evaluate("window.localStorage.getItem('kids-camp-favs-v1') || ''"))

        # ---------- 상세 페이지 ----------
        pg.goto(url(f"camp/{sample['s']}.html"))
        pg.wait_for_timeout(300)
        check("상세 제목", sample["n"] in pg.locator("h1").inner_text(), pg.locator("h1").inner_text())
        k_href = pg.locator("a.btn-kakao").first.get_attribute("href")
        n_href = pg.locator("a.btn-naver").first.get_attribute("href")
        check("상세 카카오맵 링크", k_href.startswith("https://map.kakao.com/link/search/"), k_href[:70])
        check("상세 네이버지도 링크", n_href.startswith("https://map.naver.com/p/search/"), n_href[:70])
        body_text = pg.inner_text("body")
        check("상세 면책 문구", "운영 여부·요금·예약 가능 여부는 변동될 수 있으니" in body_text, "")
        check("상세 요금·예약 미제공 안내", "요금·예약·운영시간·전화번호·공식 홈페이지는 원천 데이터에 포함되어 있지 않아 제공하지 않습니다" in body_text, "")
        check("상세 데이터 출처 링크", pg.locator('a[href="https://www.data.go.kr/data/15037499/fileData.do"]').count() > 0, "")
        ld_ok = pg.evaluate("""() => {
            const s=[...document.querySelectorAll('script[type="application/ld+json"]')].map(x=>JSON.parse(x.textContent));
            return {n:s.length, camp:s.some(x=>x['@type']==='Campground'), name:(s.find(x=>x['@type']==='Campground')||{}).name||''};
        }""")
        check("상세 JSON-LD Campground", ld_ok["camp"] and ld_ok["name"] == sample["n"], str(ld_ok))
        check("상세 즐겨찾기 버튼", pg.locator(f'.fav-btn[data-fav="{sample["s"]}"]').count() >= 1, "")
        check("상세 활성 애드센스 요소 0", pg.locator("ins.adsbygoogle").count() == 0, "")
        for w, h in ((360, 780), (390, 844), (768, 1024), (1280, 800)):
            pg.set_viewport_size({"width": w, "height": h})
            pg.wait_for_timeout(100)
            sw, cw = overflow()
            check(f"상세 가로 넘침 없음 ({w}px)", sw <= cw, f"{sw}/{cw}")
        pg.set_viewport_size({"width": 390, "height": 844})
        pg.reload()
        pg.wait_for_timeout(300)
        shot(pg, "07_detail_mobile_390.png")
        pg.set_viewport_size({"width": 1280, "height": 800})
        pg.wait_for_timeout(100)
        shot(pg, "08_detail_desktop_1280.png")

        # 정보 없는 상세
        pg.goto(url(f"camp/{nofac['s']}.html"))
        pg.wait_for_timeout(200)
        check("부대시설 미기재 상세 안내", "부대시설 항목이 등재되어 있지 않습니다" in pg.inner_text("body"), nofac["n"])
        pg.goto(url(f"camp/{noaddr['s']}.html"))
        pg.wait_for_timeout(200)
        check("주소 미등재 상세 안내", "주소가 등재되어 있지 않습니다" in pg.inner_text("body"), noaddr["n"])

        # ---------- 테마 ----------
        pg.set_viewport_size({"width": 1280, "height": 800})
        pg.goto(url("theme/water/index.html"))
        pg.wait_for_timeout(200)
        check("테마(물놀이장) 건수", f'{meta["water_play"]:,}' in pg.inner_text(".stats"), pg.inner_text(".stats").replace("\n", " ")[:60])
        check("테마 시군구 타일 존재", pg.locator(".grid-sgg .tile").count() > 100, str(pg.locator(".grid-sgg .tile").count()))
        first_tile = pg.locator(".grid-sgg .tile").first.get_attribute("href")
        pg.goto(base_url + first_tile)
        pg.wait_for_timeout(200)
        check("시군구×테마 페이지 로드", pg.locator("#camp-list, .camp-list").count() > 0 and pg.locator(".camp-card").count() > 0,
              f"{first_tile} · {pg.locator('.camp-card').count()}개")
        for w in (360, 390, 768, 1280):
            pg.set_viewport_size({"width": w, "height": 800})
            pg.wait_for_timeout(100)
            sw, cw = overflow()
            check(f"시군구×테마 가로 넘침 없음 ({w}px)", sw <= cw, f"{sw}/{cw}")

        # ---------- 고정 페이지 ----------
        for rel, must in (("about.html", "아이랑캠프 소개"), ("terms.html", "이용약관"),
                          ("privacy.html", "개인정보처리방침"), ("404.html", "페이지를 찾을 수 없습니다")):
            pg.goto(url(rel))
            pg.wait_for_timeout(150)
            check(f"페이지 {rel}", must in pg.inner_text("h1"), pg.inner_text("h1"))
        pg.goto(url("404.html"))
        check("404 noindex", "noindex" in pg.locator('meta[name="robots"]').get_attribute("content"), "")

        # ---------- 홈·시군구 반응형 넘침 ----------
        for rel in ("index.html", "region/gyeonggi/gapyeong-gun/index.html", "region/index.html", "theme/glamping/index.html"):
            pg.goto(url(rel))
            for w in (360, 390, 768, 1280):
                pg.set_viewport_size({"width": w, "height": 800})
                pg.wait_for_timeout(80)
                sw, cw = overflow()
                check(f"넘침 없음 {rel} ({w}px)", sw <= cw, f"{sw}/{cw}")

        browser.close()

    srv.shutdown()
    results["console_errors"] = [e for e in results["console_errors"] if e.strip()]
    check("콘솔 오류 0", not results["console_errors"], str(results["console_errors"][:3]))

    (OUT / "render-report.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    passed = sum(1 for c in results["checks"] if c["ok"])
    print(f"\n렌더·동작 검증: {passed}/{len(results['checks'])} 통과 → verify/render-report.json")
    return 0 if results["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
