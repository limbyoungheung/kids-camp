#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
verify_site.py — 빌드된 dist/ 정적 검증 (SEO·링크·민감정보·면책·애드센스 자리·색인)

통과 시 종료코드 0, 결과는 verify/verify-report.json.
"""
from __future__ import annotations

import collections
import json
import pathlib
import re
import sys
import urllib.parse

ROOT = pathlib.Path(__file__).resolve().parent
DIST = ROOT / "dist"
OUT = ROOT / "verify"
SITE_URL = "https://limbyoungheung.github.io/kids-camp/"
DISCLAIMER = "운영 여부·요금·예약 가능 여부는 변동될 수 있으니 방문 전 공식 홈페이지나 전화로 확인하세요."
ALLOWED_EXT_HOSTS = ("www.data.go.kr", "map.kakao.com", "map.naver.com",
                     "limbyoungheung.github.io", "pagead2.googlesyndication.com")
SENSITIVE_PATTERNS = [
    (r"임병흥", "본인 이름"),
    (r"qc-note", "qc-note"),
    (r"품질노트", "품질노트"),
    (r"강토", "강토기술단"),
    (r"010[- ]?5832", "휴대폰번호"),
    (r"5832[- ]?3358", "휴대폰번호"),
    (r"소재지:\s*경기도\s+용인시\s+처인구\s+[가-힣0-9]", "처인구 상세주소"),
    (r"limbyeongheung", "핸들"),
]

results = {"ok": True, "checks": []}


def check(name: str, ok: bool, detail: str = "") -> None:
    results["checks"].append({"name": name, "ok": bool(ok), "detail": str(detail)})
    if not ok:
        results["ok"] = False
    print(("✅" if ok else "❌"), name, "—", detail)


def main() -> int:
    if not DIST.exists():
        print("dist/ 없음 — build_site.py 먼저 실행")
        return 2
    OUT.mkdir(parents=True, exist_ok=True)
    data = json.loads((ROOT / "data" / "items.json").read_text(encoding="utf-8"))
    meta, items = data["meta"], data["items"]
    total = meta["total"]

    html_files = sorted(DIST.rglob("*.html"))
    rels = [str(p.relative_to(DIST)).replace("\\", "/") for p in html_files]
    rel_set = set(rels)
    text_cache: dict[str, str] = {}
    for p, rel in zip(html_files, rels):
        text_cache[rel] = p.read_text(encoding="utf-8")

    # 1) 인벤토리
    camp_pages = [r for r in rels if r.startswith("camp/") and r.endswith(".html")]
    sido_pages = [r for r in rels if re.fullmatch(r"region/[^/]+/index\.html", r)]
    sg_pages = [r for r in rels if re.fullmatch(r"region/[^/]+/[^/]+/index\.html", r)]
    sgt_pages = [r for r in rels if re.fullmatch(r"region/[^/]+/[^/]+/[^/]+/index\.html", r)]
    theme_pages = [r for r in rels if re.fullmatch(r"theme/[^/]+/index\.html", r)]
    fixed = ["index.html", "about.html", "terms.html", "privacy.html", "404.html", "region/index.html"]
    check("상세 페이지 수 = 원천 항목", len(camp_pages) == total, f"{len(camp_pages)}/{total}")
    check("시·도 페이지 16", len(sido_pages) == meta["sido_count"] == 16, str(len(sido_pages)))
    check("시·군·구 페이지 204", len(sg_pages) == meta["sigungu_count"] == 204, str(len(sg_pages)))
    check("전국 테마 페이지 9", len(theme_pages) == 9, str(len(theme_pages)))
    check("고정 페이지 존재", all(f in rel_set for f in fixed), str([f for f in fixed if f not in rel_set]))
    check("시군구×테마 페이지 존재", len(sgt_pages) > 1000, f"{len(sgt_pages)}개")
    for f in ["assets/style.css", "assets/app.js", "data/search-index.json", "sitemap.xml",
              "robots.txt", "ads.txt", ".nojekyll"]:
        check(f"부가 파일 {f}", (DIST / f).exists(), "")

    # 2) 메타 (title/description/canonical/viewport/lang)
    titles = collections.Counter()
    bad_meta, bad_canon, dup_titles = [], [], []
    for rel in rels:
        t = text_cache[rel]
        mt = re.search(r"<title>(.+?)</title>", t)
        md = re.search(r'<meta name="description" content="([^"]*)"', t)
        mc = re.search(r'<link rel="canonical" href="([^"]+)"', t)
        if not mt or not mt.group(1).strip() or not md or not md.group(1).strip():
            bad_meta.append(rel)
        else:
            titles[mt.group(1)] += 1
        if not mc or not mc.group(1).startswith(SITE_URL):
            bad_canon.append(rel)
        if 'name="viewport"' not in t or '<html lang="ko">' not in t:
            bad_meta.append(rel + ":viewport/lang")
    check("모든 페이지 title·description·viewport·lang", not bad_meta, f"문제 {len(bad_meta)}: {bad_meta[:5]}")
    check("모든 페이지 canonical = 사이트 URL", not bad_canon, f"문제 {len(bad_canon)}")
    for k, v in titles.items():
        if v > 1:
            dup_titles.append((k, v))
    check("중복 title 0", not dup_titles, str(dup_titles[:5]))
    overlong = []
    for rel in rels:
        md = re.search(r'<meta name="description" content="([^"]*)"', text_cache[rel])
        if md and len(md.group(1)) > 200:
            overlong.append(rel)
    check("description 200자 이하", not overlong, f"{len(overlong)}개")

    # 3) 내부 링크·자산 무결성 + 외부 도메인 화이트리스트
    broken, bad_ext, tel_links = [], [], []
    href_re = re.compile(r'(?:href|src)="([^"]+)"')
    checked_links = 0
    for rel in rels:
        base = (DIST / rel).parent
        for m in href_re.finditer(text_cache[rel]):
            u = m.group(1)
            if u.startswith("#") or u.startswith("data:") or u.startswith("javascript:"):
                continue
            if u.startswith("tel:"):
                tel_links.append((rel, u))
                continue
            if u.startswith("http://") or u.startswith("https://"):
                host = urllib.parse.urlparse(u).hostname or ""
                if host not in ALLOWED_EXT_HOSTS:
                    bad_ext.append((rel, u))
                continue
            # 내부 링크
            if rel == "404.html" and u.startswith("./"):
                pass
            path = u.split("#")[0].split("?")[0]
            if not path:
                continue
            target = (base / path).resolve()
            try:
                trel = str(target.relative_to(DIST.resolve())).replace("\\", "/")
            except ValueError:
                broken.append((rel, u))
                continue
            checked_links += 1
            if not target.exists():
                broken.append((rel, u))
    check("내부 링크·자산 깨짐 0", not broken, f"검사 {checked_links:,} · 깨짐 {len(broken)}: {broken[:5]}")
    check("외부 링크 허용 도메인만", not bad_ext, f"{len(bad_ext)}: {bad_ext[:5]}")
    check("tel: 링크 0 (전화번호 미제공)", not tel_links, str(tel_links[:3]))

    # 4) 면책·하단 표기
    no_disc = [rel for rel in rels if DISCLAIMER not in text_cache[rel]]
    check("모든 페이지 면책 문구 포함", not no_disc, f"누락 {len(no_disc)}: {no_disc[:3]}")
    no_biz = [rel for rel in rels if "경기도 용인시 처인구" not in text_cache[rel]]
    check("모든 페이지 하단 '경기도 용인시 처인구' 표기", not no_biz, f"누락 {len(no_biz)}")

    # 5) 민감정보
    sens = []
    for rel in rels:
        t = text_cache[rel]
        for pat, label in SENSITIVE_PATTERNS:
            if re.search(pat, t):
                sens.append((rel, label))
    check("민감정보 0건", not sens, f"{len(sens)}: {sens[:5]}")

    # 6) 애드센스 자리 (활성 스크립트 0, 슬롯 주석 존재, ads.txt)
    active_ads, active_ins, slot_comment, pub_comment = [], [], [], []
    for rel in rels:
        t = text_cache[rel]
        t_nc = re.sub(r"<!--.*?-->", "", t, flags=re.S)   # 주석 제거 후 활성 요소 검사
        if re.search(r"<script[^>]+pagead2\.googlesyndication\.com", t_nc):
            active_ads.append(rel)
        if re.search(r"<ins class=\"adsbygoogle\"", t_nc):
            active_ins.append(rel)
        if "애드센스 광고 슬롯" in t:
            slot_comment.append(rel)
        if "ca-pub-8891008381559704" in t:
            pub_comment.append(rel)
    check("활성 애드센스 스크립트 0", not active_ads and not active_ins, f"script {len(active_ads)} · ins {len(active_ins)}")
    check("모든 페이지 게시자 ID 주석", len(pub_comment) == len(rels), f"{len(pub_comment)}/{len(rels)}")
    slot_need = camp_pages + sg_pages + sido_pages + theme_pages + ["index.html"]
    slot_missing = [r for r in slot_need if r not in slot_comment]
    check("핵심 페이지 모두 광고 슬롯 주석", not slot_missing, f"누락 {len(slot_missing)} · 주석 {len(slot_comment)}")
    ads = (DIST / "ads.txt").read_text(encoding="utf-8").strip()
    check("ads.txt 형식", ads == "google.com, pub-8891008381559704, DIRECT, f08c47fec0942fa0", ads)

    # 7) 사이트맵·robots
    sm = (DIST / "sitemap.xml").read_text(encoding="utf-8")
    locs = re.findall(r"<loc>([^<]+)</loc>", sm)
    sm_files = [u[len(SITE_URL):] if u.startswith(SITE_URL) else "?" for u in locs]
    missing_sm = [f for f in sm_files if f not in rel_set]
    expected_sm = set(rels) - {"404.html"}
    check("sitemap URL = 전체 페이지 - 404", set(sm_files) == expected_sm and not missing_sm,
          f"sitemap {len(sm_files):,} / html {len(rels):,}")
    robots = (DIST / "robots.txt").read_text(encoding="utf-8")
    check("robots.txt Sitemap", f"Sitemap: {SITE_URL}sitemap.xml" in robots, "")

    # 8) JSON-LD 파싱
    ld_bad, ld_cnt = [], 0
    for rel in rels:
        for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', text_cache[rel], re.S):
            ld_cnt += 1
            try:
                json.loads(m.group(1))
            except Exception as e:  # noqa: BLE001
                ld_bad.append((rel, str(e)[:60]))
    check("JSON-LD 파싱 성공", not ld_bad and ld_cnt > len(rels), f"{ld_cnt:,}개 · 실패 {len(ld_bad)}")

    # 9) 검색 색인
    sidx = json.loads((DIST / "data" / "search-index.json").read_text(encoding="utf-8"))
    check("검색 색인 건수 = 원천 항목", len(sidx.get("items", [])) == total, f'{len(sidx.get("items", [])):,}/{total:,}')
    check("색인 항목 형식", all(len(x) == 6 for x in sidx["items"][:50]), "")

    # 10) 상세 페이지 표본 검사
    by_slug = {it["s"]: it for it in items}
    samples = [items[0], items[len(items) // 2], items[-1],
               next(it for it in items if not it["a"]),
               next(it for it in items if not it["f"]),
               next(it for it in items if not it["t"]),
               next(it for it in items if it["pet"] == "가능")]
    detail_probe_bad = []
    for it in samples:
        t = text_cache[f"camp/{it['s']}.html"]
        if 'property="og:title"' not in t or '"@type":"Campground"' not in t:
            detail_probe_bad.append((it["s"], "ld/og"))
        if "map.kakao.com/link/search/" not in t or "map.naver.com/p/search/" not in t:
            detail_probe_bad.append((it["s"], "map"))
        if DISCLAIMER not in t or "data.go.kr/data/15037499/fileData.do" not in t:
            detail_probe_bad.append((it["s"], "disc/source"))
        if "요금·예약·운영시간·전화번호·공식 홈페이지는 원천 데이터에 포함되어 있지 않아 제공하지 않습니다" not in t:
            detail_probe_bad.append((it["s"], "no-fee-note"))
    check("상세 표본 7곳 검사", not detail_probe_bad, str(detail_probe_bad[:5]))

    # 11) 테마 페이지 건수 = 원천 계산값
    fmap = {"water": lambda it: "물놀이장" in it["f"], "playground": lambda it: "놀이터" in it["f"],
            "glamping": lambda it: "glamp" in it["t"], "caravan": lambda it: "caravan" in it["t"],
            "auto": lambda it: "auto" in it["t"], "pet": lambda it: it["pet"] in ("가능", "가능(소형견)"),
            "electric": lambda it: "전기" in it["f"], "wifi": lambda it: "무선인터넷" in it["f"],
            "hotwater": lambda it: "온수" in it["f"]}
    theme_bad = []
    for key, fn in fmap.items():
        n = sum(1 for it in items if fn(it))
        t = text_cache[f"theme/{key}/index.html"]
        if f'<div class="num">{n:,}</div><div class="lbl">전체</div>' not in t:
            theme_bad.append((key, n))
    check("테마 페이지 건수 일치 (9종)", not theme_bad, str(theme_bad))

    # 12) 시군구 페이지 카드 수 = 원천 건수 (가평군·제주시·세종 읍면 등 표본)
    sg_bad = []
    sg_index = collections.Counter((it["ss"], it["gs"]) for it in items)
    for (ss, gs), n in list(sg_index.items())[:40]:
        t = text_cache.get(f"region/{ss}/{gs}/index.html")
        if t is None:
            sg_bad.append((ss, gs, "missing"))
            continue
        cnt = t.count('<article class="camp-card"')
        if cnt != n:
            sg_bad.append((ss, gs, cnt, n))
    check("시군구 페이지 카드 수 = 원천 건수 (표본 40)", not sg_bad, str(sg_bad[:5]))
    # 전체 시군구 카드 합
    tot_cards = 0
    for rel in sg_pages:
        tot_cards += text_cache[rel].count('<article class="camp-card"')
    check("전체 시군구 페이지 카드 합 = 원천 항목", tot_cards == total, f"{tot_cards}/{total}")

    # 13) 필터 UI 존재 (모든 시군구 페이지)
    no_filter = [rel for rel in sg_pages if 'id="filter-q"' not in text_cache[rel] or 'id="camp-list"' not in text_cache[rel]]
    check("모든 시군구 페이지 필터 UI", not no_filter, f"누락 {len(no_filter)}")
    # 체크박스 11개
    t0 = text_cache[sg_pages[0]]
    check("부대시설 체크박스 11개", t0.count('name="fac"') == 11, str(t0.count('name="fac"')))

    # 14) 즐겨찾기 버튼 (상세 전 페이지)
    no_fav = [r for r in camp_pages if 'data-fav="' not in text_cache[r]]
    check("모든 상세 페이지 즐겨찾기 버튼", not no_fav, f"누락 {len(no_fav)}")

    # 15) 404 noindex
    check("404 noindex", 'content="noindex,follow"' in text_cache["404.html"], "")

    # 16) 원천 필드 외 지어낸 값 없음 — 상세 페이지에 '요금' 금액 표기 없음
    money = [r for r in camp_pages[:500] if re.search(r"\d[\d,]*원\b", text_cache[r])]
    check("상세 페이지 임의 요금 표기 0 (표본 500)", not money, str(money[:3]))

    results["stats"] = {
        "html_pages": len(rels), "camp_pages": len(camp_pages), "sido_pages": len(sido_pages),
        "sigungu_pages": len(sg_pages), "sigungu_theme_pages": len(sgt_pages),
        "theme_pages": len(theme_pages), "sitemap_urls": len(sm_files),
        "internal_links_checked": checked_links, "jsonld_blocks": ld_cnt,
        "dist_size_mb": round(sum(p.stat().st_size for p in DIST.rglob("*") if p.is_file()) / 1048576, 1),
    }
    (OUT / "verify-report.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    passed = sum(1 for c in results["checks"] if c["ok"])
    print(f"\n정적 검증: {passed}/{len(results['checks'])} 통과 → verify/verify-report.json")
    return 0 if results["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
