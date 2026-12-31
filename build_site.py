#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_site.py — 「아이랑캠프 (Kids Camp)」 정적 SEO 사이트 빌더

  입력 : data/items.json  (fetch_data.py 산출 — 한국관광공사 전국 야영장 등록 현황 15037499)
  출력 : dist/  (정적 HTML · sitemap.xml · robots.txt · ads.txt · search-index.json)

사용:
  python3 build_site.py
  python3 build_site.py --site-url https://limbyoungheung.github.io/kids-camp/
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import html
import json
import pathlib
import shutil
import sys
import urllib.parse

ROOT = pathlib.Path(__file__).resolve().parent
DATA = ROOT / "data"
ASSETS = ROOT / "assets"
DIST = ROOT / "dist"

SITE_NAME = "아이랑캠프"
SITE_URL = "https://limbyoungheung.github.io/kids-camp/"
SITE_SHORT = "아이랑캠프 — 아이랑 가기 좋은 캠핑장 찾기"
AD_CLIENT = "ca-pub-8891008381559704"
AD_TXT = "google.com, pub-8891008381559704, DIRECT, f08c47fec0942fa0"
BIZ_FOOTER = "운영: 비에이치(BH) · 사업자등록번호: 120-43-01203 · 소재지: 경기도 용인시 처인구 · 문의: lbhab123@gmail.com"
DISCLAIMER = "운영 여부·요금·예약 가능 여부는 변동될 수 있으니 방문 전 공식 홈페이지나 전화로 확인하세요."
DATA_NOTE = ("이 페이지는 공공데이터포털의 「한국관광공사 전국 야영장 등록 현황」"
             "(한국관광공사, 이용허락범위 제한 없음)을 바탕으로 자동 생성되었습니다.")
DATA_NOTE_HTML = ('이 페이지는 공공데이터포털의 <a href="https://www.data.go.kr/data/15037499/fileData.do" '
                  'target="_blank" rel="noopener">한국관광공사 전국 야영장 등록 현황</a>'
                  '(한국관광공사, 이용허락범위 제한 없음)을 바탕으로 자동 생성되었습니다.')
KST = dt.timezone(dt.timedelta(hours=9))

TYPE_LABEL = {"auto": "오토캠핑", "gen": "일반야영장", "glamp": "글램핑", "caravan": "카라반"}
TYPE_ORDER = ["auto", "gen", "glamp", "caravan"]
FAC_LABEL = {
    "전기": "전기", "온수": "온수", "무선인터넷": "무선인터넷(와이파이)", "물놀이장": "물놀이장",
    "놀이터": "놀이터", "트렘폴린": "트렘폴린", "운동시설": "운동시설", "산책로": "산책로",
    "마트.편의점": "마트·편의점", "장작판매": "장작판매", "운동장": "운동장", "덤프스테이션": "덤프스테이션",
}
FAC_FILTERS = ["전기", "온수", "무선인터넷", "물놀이장", "놀이터", "트렘폴린", "운동시설", "산책로",
               "마트.편의점", "장작판매", "운동장"]
AROUND_ORDER = ["계곡 물놀이", "어린이놀이시설", "해수욕", "수영장", "강/물놀이", "농어촌체험시설",
                "청소년체험시설", "산책로", "운동장", "낚시", "수상레저"]
PET_LABEL = {"가능": "반려동물 가능", "가능(소형견)": "반려동물 가능(소형견)", "불가능": "반려동물 불가"}

THEMES = [
    {"key": "water", "ico": "💦", "title": "물놀이장 있는 캠핑장",
     "card": "물놀이장 있는 곳", "short": "물놀이장",
     "desc": "부대시설에 물놀이장이 등재된 캠핑장입니다. 아이와 물놀이를 즐기기 좋은 곳을 찾아보세요.",
     "test": lambda it: "물놀이장" in it["f"]},
    {"key": "playground", "ico": "🛝", "title": "놀이터 있는 캠핑장",
     "card": "놀이터 있는 곳", "short": "놀이터",
     "desc": "부대시설에 놀이터가 등재된 캠핑장입니다. 아이가 놀 거리를 찾아보세요.",
     "test": lambda it: "놀이터" in it["f"]},
    {"key": "glamping", "ico": "⛺", "title": "글램핑 캠핑장",
     "card": "글램핑", "short": "글램핑",
     "desc": "글램핑 시설을 운영하는 것으로 등재된 캠핑장입니다. 장비 없이 편하게 아이와 함께할 수 있는 유형입니다.",
     "test": lambda it: "glamp" in it["t"]},
    {"key": "caravan", "ico": "🚐", "title": "카라반 캠핑장",
     "card": "카라반", "short": "카라반",
     "desc": "카라반(개인 카라반 포함) 시설을 운영하는 것으로 등재된 캠핑장입니다.",
     "test": lambda it: "caravan" in it["t"]},
    {"key": "auto", "ico": "🚗", "title": "오토캠핑장",
     "card": "오토캠핑", "short": "오토캠핑",
     "desc": "자동차야영장(오토캠핑) 시설을 운영하는 것으로 등재된 캠핑장입니다.",
     "test": lambda it: "auto" in it["t"]},
    {"key": "pet", "ico": "🐶", "title": "반려동물 동반 캠핑장",
     "card": "반려동물 동반", "short": "반려동물",
     "desc": "반려동물 출입이 가능(소형견 가능 포함)으로 등재된 캠핑장입니다. 방문 전 해당 캠핑장 규정을 확인하세요.",
     "test": lambda it: it["pet"] in ("가능", "가능(소형견)")},
    {"key": "electric", "ico": "🔌", "title": "전기 시설 캠핑장",
     "card": "전기 시설", "short": "전기",
     "desc": "부대시설에 전기가 등재된 캠핑장입니다.",
     "test": lambda it: "전기" in it["f"]},
    {"key": "wifi", "ico": "📶", "title": "와이파이 캠핑장",
     "card": "와이파이", "short": "와이파이",
     "desc": "부대시설에 무선인터넷(와이파이)이 등재된 캠핑장입니다.",
     "test": lambda it: "무선인터넷" in it["f"]},
    {"key": "hotwater", "ico": "🚿", "title": "온수 캠핑장",
     "card": "온수", "short": "온수",
     "desc": "부대시설에 온수가 등재된 캠핑장입니다. 아이 씻기 편한 곳을 찾아보세요.",
     "test": lambda it: "온수" in it["f"]},
]
THEME_BY_KEY = {t["key"]: t for t in THEMES}

FAVICON = ("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E"
           "%3Crect width='64' height='64' rx='14' fill='%231d6f42'/%3E"
           "%3Cpath d='M32 12 14 48h11l7-16 7 16h11z' fill='%23fff'/%3E%3Cpath d='M32 34l-5 14h10z' fill='%23d9731a'/%3E%3C/svg%3E")


def esc(v) -> str:
    return html.escape("" if v is None else str(v), quote=True)


def jd(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def quote(s: str) -> str:
    return urllib.parse.quote(s, safe="")


# ---------------------------------------------------------------------------
# 공통 레이아웃
# ---------------------------------------------------------------------------
def ads_comment(label: str) -> str:
    return (f'<!-- [애드센스 광고 슬롯: {label}] 승인 후 이 주석을 해제하고 data-ad-slot에 광고 단위 ID를 넣으세요.\n'
            f' <ins class="adsbygoogle" style="display:block" data-ad-client="{AD_CLIENT}" data-ad-slot="0000000000" '
            f'data-ad-format="auto" data-full-width-responsive="true"></ins>\n'
            f' <script>(adsbygoogle = window.adsbygoogle || []).push({{}});</script> -->')


def header(root: str) -> str:
    return f'''<header class="site-header">
  <div class="container">
    <a class="brand" href="{root}index.html"><span class="brand-mark" aria-hidden="true">⛺</span>{SITE_NAME}</a>
    <nav class="site-nav" aria-label="주요 메뉴">
      <a href="{root}region/index.html">지역별</a>
      <a href="{root}theme/water/index.html">물놀이</a>
      <a href="{root}theme/playground/index.html">놀이터</a>
      <a href="{root}theme/glamping/index.html">글램핑</a>
      <a href="{root}theme/pet/index.html">반려동물</a>
      <a href="{root}about.html">소개</a>
    </nav>
    <form class="header-search" data-search-form role="search" action="{root}index.html" method="get">
      <input type="search" name="q" placeholder="캠핑장·지역·시설 검색" aria-label="캠핑장 검색">
      <button type="submit">검색</button>
    </form>
  </div>
</header>'''


def footer(root: str, meta: dict) -> str:
    return f'''<footer class="site-footer">
  <div class="container">
    <div class="f-links">
      <a href="{root}index.html">홈</a>
      <a href="{root}region/index.html">지역별</a>
      <a href="{root}theme/water/index.html">물놀이장</a>
      <a href="{root}theme/playground/index.html">놀이터</a>
      <a href="{root}theme/glamping/index.html">글램핑</a>
      <a href="{root}theme/caravan/index.html">카라반</a>
      <a href="{root}theme/pet/index.html">반려동물</a>
      <a href="{root}about.html">소개</a>
      <a href="{root}terms.html">이용약관</a>
      <a href="{root}privacy.html">개인정보처리방침</a>
    </div>
    <p>데이터 출처: 공공데이터포털 「한국관광공사 전국 야영장 등록 현황」(한국관광공사 제공). {esc(DISCLAIMER)}</p>
    <p class="f-biz">{SITE_NAME}는 공공데이터를 자동으로 정리해 제공하는 정보 서비스입니다. · {esc(BIZ_FOOTER)}</p>
  </div>
</footer>'''


class Builder:
    def __init__(self, data: dict, site_url: str):
        self.meta = data["meta"]
        self.items = data["items"]
        self.site_url = site_url.rstrip("/") + "/"
        self.built_date = dt.datetime.now(KST).strftime("%Y-%m-%d")
        self.written = 0
        self.urls: list[tuple[str, str]] = []   # (rel, priority)
        self.by_slug = {it["s"]: it for it in self.items}
        # 지역 그룹
        self.sido_map = {s["name"]: s for s in self.meta["by_sido"].values()}
        self.sg_items: dict[tuple[str, str], list[dict]] = collections.defaultdict(list)
        for it in self.items:
            self.sg_items[(it["ss"], it["gs"])].append(it)
        # 상세 페이지 제목 중복 방지용 접미사 (이름·지역·유형이 모두 같은 경우)
        self.dup_suffix: dict[str, str] = {}
        groups: dict[tuple, list[dict]] = collections.defaultdict(list)
        for it in self.items:
            ts = ", ".join(TYPE_LABEL[t] for t in TYPE_ORDER if t in it["t"]) or "유형 미기재"
            groups[(it["n"], it["sd"], it["sg"], ts)].append(it)
        for key, grp in groups.items():
            if len(grp) < 2:
                continue
            seen: set[str] = set()
            for it in grp:
                parts = it["a"].split()
                cand = " ".join(parts[2:]) if len(parts) > 2 else (it["pm"] or it["s"][-6:])
                if cand in seen:
                    cand = f"{cand} ({it['pm'] or it['s'][-4:]})"
                n = 2
                base = cand
                while cand in seen:
                    cand = f"{base} {n}"
                    n += 1
                seen.add(cand)
                self.dup_suffix[it["s"]] = cand
        self.sg_meta = {}
        for sd in self.meta["by_sido"].values():
            for g in sd["sigungu"]:
                self.sg_meta[(sd["slug"], g["slug"])] = {"name": g["name"], "count": g["count"],
                                                        "sd_name": sd["name"], "sd_slug": sd["slug"]}

    # ---------------- 공통 페이지 ----------------
    def page(self, rel: str, root: str, title: str, desc: str, body: str,
             jsonld: list[dict] | None = None, robots: str = "index,follow",
             priority: str | None = "0.5", canonical: str | None = None) -> None:
        canon = self.site_url + (canonical if canonical is not None else rel)
        ld = "".join(f'<script type="application/ld+json">{jd(x)}</script>\n' for x in (jsonld or []))
        doc = f'''<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<meta name="robots" content="{robots}">
<link rel="canonical" href="{esc(canon)}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{SITE_NAME}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{esc(canon)}">
<meta property="og:locale" content="ko_KR">
<meta name="twitter:card" content="summary">
<meta name="theme-color" content="#1d6f42">
<link rel="icon" href="{FAVICON}">
<link rel="stylesheet" href="{root}assets/style.css">
<!-- ============================================================
 [애드센스 승인 후 활성화] 게시자 ID: {AD_CLIENT}
 사이트 승인 후 아래 주석을 해제하면 애드센스 스크립트가 로드됩니다.
 <script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={AD_CLIENT}" crossorigin="anonymous"></script>
 ============================================================ -->
{ld}</head>
<body data-root="{root}">
{header(root)}
<main id="main">
<div class="container">
{body}
</div>
</main>
{footer(root, self.meta)}
<script src="{root}assets/app.js" defer></script>
</body>
</html>
'''
        out = DIST / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(doc, encoding="utf-8")
        self.written += 1
        if priority is not None and robots.startswith("index"):
            self.urls.append((rel, priority))

    # ---------------- 카드 ----------------
    def badges(self, it: dict) -> str:
        b = []
        if it["t"]:
            for t in TYPE_ORDER:
                if t in it["t"]:
                    b.append(f'<span class="badge badge-type">{TYPE_LABEL[t]}</span>')
        else:
            b.append('<span class="badge badge-gray">유형 미기재</span>')
        if it["pet"] in ("가능", "가능(소형견)"):
            b.append(f'<span class="badge badge-pet">{esc(PET_LABEL[it["pet"]])}</span>')
        if "물놀이장" in it["f"]:
            b.append('<span class="badge badge-water">물놀이장</span>')
        if "놀이터" in it["f"]:
            b.append('<span class="badge badge-play">놀이터</span>')
        return "".join(b)

    def fac_chips(self, it: dict, limit: int = 5, cls: str = "chip-fac") -> str:
        f = it["f"]
        out = "".join(f'<span class="chip {cls}">{esc(FAC_LABEL.get(x, x))}</span>' for x in f[:limit])
        if len(f) > limit:
            out += f'<span class="chip chip-fac">+{len(f) - limit}</span>'
        return f'<div class="chips">{out}</div>' if out else ""

    def camp_card(self, it: dict, root: str) -> str:
        href = root + "camp/" + it["s"] + ".html"
        addr = it["a"] or f'{it["sd"]} {it["sg"]} (상세 주소 원천 미등재)'
        pet = it["pet"]
        q = " ".join([it["n"], it["sg"], it["sd"], it["a"], " ".join(FAC_LABEL.get(x, x) for x in it["f"]),
                      " ".join(it["ar"]), " ".join(TYPE_LABEL[t] for t in it["t"]), pet]).lower()
        tattr = " ".join(it["t"]) if it["t"] else "none"
        return (f'<article class="camp-card" data-t="{esc(tattr)}" data-f="{esc("|".join(it["f"]))}" '
                f'data-pet="{esc(pet)}" data-ar="{esc("|".join(it["ar"]))}" data-q="{esc(q)}">'
                f'<h3><a href="{href}">{esc(it["n"])}</a></h3>'
                f'<div class="badges">{self.badges(it)}</div>'
                f'<p class="c-addr">{esc(addr)}</p>'
                f'{self.fac_chips(it, 4)}'
                f'<div class="c-foot"><a class="c-link" href="{href}">상세 정보 보기 ›</a>'
                f'<button class="fav-btn" type="button" data-fav="{esc(it["s"])}" data-name="{esc(it["n"])}" '
                f'data-url="{href}" aria-pressed="false">☆ 즐겨찾기</button></div>'
                f'</article>')

    def link_list(self, items: list[dict], root: str) -> str:
        lis = []
        for it in items:
            href = root + "camp/" + it["s"] + ".html"
            types = " · ".join(TYPE_LABEL[t] for t in TYPE_ORDER if t in it["t"]) or "유형 미기재"
            pet = PET_LABEL.get(it["pet"], "")
            meta = f'{it["sd"]} {it["sg"]} · {types}' + (f' · {pet}' if pet else '') + f' · {it["a"] or "주소 미등재"}'
            lis.append(f'<li><a href="{href}">{esc(it["n"])}</a><span class="l-meta">{esc(meta)}</span></li>')
        return '<ul class="link-list">' + "".join(lis) + "</ul>"

    # ---------------- 홈 ----------------
    def build_home(self) -> None:
        m = self.meta
        root = "./"
        stats = [
            (f'{m["total"]:,}', "등록 야영장"),
            (f'{m["sido_count"]}', "시·도"),
            (f'{m["sigungu_count"]}', "시·군·구"),
            (f'{m["water_play"]:,}', "물놀이장 보유"),
            (f'{m["playground"]:,}', "놀이터 보유"),
            (f'{m["pet_ok"]:,}', "반려동물 가능"),
        ]
        stat_html = "".join(f'<div class="stat"><div class="num">{v}</div><div class="lbl">{esc(l)}</div></div>'
                            for v, l in stats)
        topic_cards = []
        for t in THEMES:
            cnt = sum(1 for it in self.items if t["test"](it))
            topic_cards.append(
                f'<a class="topic-card" href="theme/{t["key"]}/index.html"><span class="tc-ico" aria-hidden="true">{t["ico"]}</span>'
                f'<strong>{esc(t["card"])}</strong><span>{cnt:,}곳</span></a>')
        sido_tiles = []
        maxc = max(s["count"] for s in m["by_sido"].values())
        for s in m["by_sido"].values():
            pct = max(4, round(s["count"] / maxc * 100))
            sido_tiles.append(
                f'<a class="tile" href="region/{s["slug"]}/index.html"><div class="t-name">{esc(s["name"])}</div>'
                f'<div class="t-meta">{s["count"]:,}곳 · {len(s["sigungu"])}개 시군구</div>'
                f'<div class="t-bar"><i style="width:{pct}%"></i></div></a>')

        body = f'''
<section class="hero">
  <h1>아이랑 가기 좋은 캠핑장, 데이터로 찾기</h1>
  <p>공공데이터에 등록된 전국 야영장·캠핑장 {m["total"]:,}곳을 지역·유형·아이 동반 시설(물놀이장·놀이터·온수·전기 등)로 골라보세요.</p>
  <div class="chips hero-chips"><span class="chip">물놀이장 {m["water_play"]:,}곳</span><span class="chip">놀이터 {m["playground"]:,}곳</span><span class="chip">반려동물 가능 {m["pet_ok"]:,}곳</span><span class="chip">글램핑 {m["type_counts"].get("glamp", 0):,}곳</span></div>
</section>

<section class="search-box" aria-label="캠핑장 검색">
  <input id="home-search" type="search" placeholder="캠핑장 이름·지역·시설 검색 (예: 가평 물놀이장)" aria-label="캠핑장 검색" autocomplete="off">
  <p class="filter-status" id="home-search-status" aria-live="polite"></p>
  <ul class="search-results" id="home-results"></ul>
</section>

{ads_comment("홈 상단 배너")}

<div class="stats" aria-label="전국 야영장 통계">{stat_html}</div>

<h2 class="section-title">아이랑 가기 좋은 조건으로 찾기</h2>
<div class="topic-grid">{"".join(topic_cards)}</div>

<section class="card" id="fav-box">
  <h2 class="section-title" style="margin-top:0">내 즐겨찾기 <span class="muted small" id="fav-count"></span></h2>
  <div id="fav-list"></div>
  <p class="small muted" style="margin-bottom:0">즐겨찾기는 이 브라우저(localStorage)에만 저장되며 서버로 전송되지 않습니다.</p>
</section>

<h2 class="section-title">시·도별로 찾기</h2>
<div class="grid grid-sido">{"".join(sido_tiles)}</div>

<section class="card">
  <h2 class="section-title" style="margin-top:0">이용 전 꼭 확인하세요</h2>
  <div class="notice"><strong>데이터 안내</strong> — 수록된 정보는 한국관광공사 「전국 야영장 등록 현황」(공공데이터포털) 파일데이터를 그대로 정리한 것입니다. {esc(DISCLAIMER)}</div>
  <ul class="link-list" style="margin-top:8px">
    <li><strong>요금·예약 정보가 없나요?</strong><span class="l-meta">원천 데이터에 요금·예약·운영시간·전화번호·공식 홈페이지 항목이 없어 제공하지 않습니다. 각 캠핑장 공식 채널에서 확인하세요.</span></li>
    <li><strong>부대시설이 비어 있는 곳이 있나요?</strong><span class="l-meta">원천 데이터에 부대시설이 등재되지 않은 야영장 {m["no_facility_info"]:,}곳은 시설 정보를 비워 두었습니다(없음이 아니라 미기재).</span></li>
    <li><strong>지도 위치는 어떻게 보나요?</strong><span class="l-meta">각 캠핑장 상세 페이지의 카카오맵·네이버지도 버튼으로 주소·이름을 검색해 위치를 확인할 수 있습니다.</span></li>
  </ul>
</section>

{ads_comment("홈 하단 배너")}
'''
        home_desc = (f'전국 등록 야영장·캠핑장 {m["total"]:,}곳을 지역·캠핑 유형(오토캠핑·글램핑·카라반·일반)·'
                     f'아이 동반 편의시설(물놀이장·놀이터·온수·전기·와이파이·반려동물)로 찾아보세요.')
        jsonld = [
            {"@context": "https://schema.org", "@type": "WebSite", "name": SITE_NAME, "url": self.site_url,
             "inLanguage": "ko", "description": home_desc,
             "potentialAction": {"@type": "SearchAction",
                                 "target": self.site_url + "index.html?q={search_term_string}",
                                 "query-input": "required name=search_term_string"}},
            {"@context": "https://schema.org", "@type": "CollectionPage", "name": SITE_SHORT,
             "url": self.site_url + "index.html", "isPartOf": {"@type": "WebSite", "name": SITE_NAME, "url": self.site_url}},
        ]
        self.page("index.html", root, SITE_SHORT, home_desc, body, jsonld, priority="1.0")

    # ---------------- 지역 ----------------
    def build_region_index(self) -> None:
        root = "../"
        tiles = []
        maxc = max(s["count"] for s in self.meta["by_sido"].values())
        for s in self.meta["by_sido"].values():
            pct = max(4, round(s["count"] / maxc * 100))
            tiles.append(
                f'<a class="tile" href="{s["slug"]}/index.html"><div class="t-name">{esc(s["name"])}</div>'
                f'<div class="t-meta">{s["count"]:,}곳 · {len(s["sigungu"])}개 시군구</div>'
                f'<div class="t-bar"><i style="width:{pct}%"></i></div></a>')
        body = f'''
<nav class="breadcrumb" aria-label="현재 위치"><a href="{root}index.html">홈</a> › <span aria-current="page">지역별</span></nav>
<h1 class="page-title">지역별 캠핑장 찾기</h1>
<p class="lead">전국 {self.meta["sido_count"]}개 시·도, {self.meta["sigungu_count"]}개 시·군·구의 등록 야영장 {self.meta["total"]:,}곳을 지역별로 찾아보세요.</p>
<div class="grid grid-sido">{"".join(tiles)}</div>
'''
        self.page("region/index.html", root, f"지역별 캠핑장 찾기 — 시·도·시군구 | {SITE_NAME}",
                  f'전국 {self.meta["total"]:,}곳 등록 야영장을 시·도·시군구별로 찾아보세요.', body,
                  [{"@context": "https://schema.org", "@type": "CollectionPage", "name": "지역별 캠핑장 찾기",
                    "url": self.site_url + "region/index.html"}], priority="0.6")

    def build_sido(self, sd: dict) -> None:
        ss = sd["slug"]
        root = "../../"
        its = [it for it in self.items if it["ss"] == ss]
        n = len(its)
        water = sum(1 for it in its if "물놀이장" in it["f"])
        play = sum(1 for it in its if "놀이터" in it["f"])
        glamp = sum(1 for it in its if "glamp" in it["t"])
        pet = sum(1 for it in its if it["pet"] in ("가능", "가능(소형견)"))
        stats = [(f"{n:,}", "캠핑장"), (f"{len(sd['sigungu'])}", "시군구"), (f"{water:,}", "물놀이장"),
                 (f"{play:,}", "놀이터"), (f"{glamp:,}", "글램핑"), (f"{pet:,}", "반려동물 가능")]
        stat_html = "".join(f'<div class="stat"><div class="num">{v}</div><div class="lbl">{esc(l)}</div></div>'
                            for v, l in stats)
        tiles = []
        maxc = max(g["count"] for g in sd["sigungu"])
        for g in sd["sigungu"]:
            git = self.sg_items[(ss, g["slug"])]
            gw = sum(1 for it in git if "물놀이장" in it["f"])
            gp = sum(1 for it in git if "놀이터" in it["f"])
            pct = max(4, round(g["count"] / maxc * 100))
            tiles.append(
                f'<a class="tile" href="{g["slug"]}/index.html"><div class="t-name">{esc(g["name"])}</div>'
                f'<div class="t-meta">{g["count"]:,}곳 · 물놀이장 {gw} · 놀이터 {gp}</div>'
                f'<div class="t-bar"><i style="width:{pct}%"></i></div></a>')
        theme_links = "".join(
            f'<a class="chip" href="../../theme/{t["key"]}/index.html">{t["ico"]} {esc(t["title"])} <b>{sum(1 for it in its if t["test"](it)):,}</b></a>'
            for t in THEMES)
        top = sorted(its, key=lambda x: (-len(x["f"]), x["n"]))[:12]
        body = f'''
<nav class="breadcrumb" aria-label="현재 위치"><a href="{root}index.html">홈</a> › <a href="../index.html">지역별</a> › <span aria-current="page">{esc(sd["name"])}</span></nav>
<h1 class="page-title">{esc(sd["name"])} 캠핑장·야영장 {n:,}곳</h1>
<p class="lead">{esc(sd["name"])}에 등록된 야영장을 시·군·구별로 모았습니다. 시군구를 선택하면 캠핑 유형·시설 필터로 골라볼 수 있습니다.</p>
<div class="stats">{stat_html}</div>
{ads_comment("시·도 페이지 상단 배너")}
<h2 class="section-title">시·군·구별 캠핑장</h2>
<div class="grid grid-sgg">{"".join(tiles)}</div>
<h2 class="section-title">조건별로 찾기</h2>
<div class="chips">{theme_links}</div>
<h2 class="section-title">{esc(sd["name"])} 시설이 많은 캠핑장</h2>
<section class="card">{self.link_list(top, root)}
<p class="small muted" style="margin-bottom:0">원천 데이터에 등재된 부대시설 항목이 많은 순서입니다. 운영 여부·요금은 방문 전 확인하세요.</p></section>
'''
        desc = (f'{sd["name"]} 등록 야영장·캠핑장 {n:,}곳을 시군구별로 정리했습니다. 물놀이장 {water}곳 · 놀이터 {play}곳 · '
                f'글램핑 {glamp}곳 · 반려동물 가능 {pet}곳.')
        jsonld = [
            {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "홈", "item": self.site_url + "index.html"},
                {"@type": "ListItem", "position": 2, "name": "지역별", "item": self.site_url + "region/index.html"},
                {"@type": "ListItem", "position": 3, "name": sd["name"], "item": self.site_url + f"region/{ss}/index.html"}]},
            {"@context": "https://schema.org", "@type": "CollectionPage", "name": f'{sd["name"]} 캠핑장',
             "url": self.site_url + f"region/{ss}/index.html"},
        ]
        self.page(f"region/{ss}/index.html", root,
                  f'{sd["name"]} 캠핑장·야영장 {n:,}곳 — 시군구별 목록 | {SITE_NAME}', desc, body, jsonld, priority="0.7")

    def build_sigungu(self, ss: str, gs: str) -> None:
        root = "../../../"
        gm = self.sg_meta[(ss, gs)]
        its = self.sg_items[(ss, gs)]
        n = len(its)
        sd_name = gm["sd_name"]
        sg = gm["name"]
        cards = "".join(self.camp_card(it, root) for it in its)
        type_opts = ['<option value="">캠핑 유형 전체</option>'] + \
                    [f'<option value="{t}">{TYPE_LABEL[t]}</option>' for t in TYPE_ORDER] + \
                    ['<option value="none">유형 미기재</option>']
        pet_opts = ['<option value="">반려동물 전체</option>', '<option value="ok">반려동물 가능(소형견 포함)</option>',
                    '<option value="가능">가능</option>', '<option value="가능(소형견)">가능(소형견)</option>',
                    '<option value="불가능">불가능</option>']
        around_opts = ['<option value="">주변시설 전체</option>'] + \
                      [f'<option value="{esc(a)}">{esc(a)}</option>' for a in AROUND_ORDER]
        fac_boxes = "".join(
            f'<label><input type="checkbox" name="fac" value="{esc(f)}">{esc(FAC_LABEL[f])}</label>' for f in FAC_FILTERS)
        body = f'''
<nav class="breadcrumb" aria-label="현재 위치"><a href="{root}index.html">홈</a> › <a href="../../../region/index.html">지역별</a> › <a href="../index.html">{esc(sd_name)}</a> › <span aria-current="page">{esc(sg)}</span></nav>
<h1 class="page-title">{esc(sd_name)} {esc(sg)} 캠핑장·야영장 {n:,}곳</h1>
<p class="lead">{esc(sd_name)} {esc(sg)}에 등록된 캠핑장입니다. 캠핑 유형과 아이 동반 시설로 골라보세요.</p>

<section class="filter-panel" aria-label="캠핑장 필터">
  <div class="filter-row">
    <input id="filter-q" type="search" placeholder="이름·주소·시설 검색" aria-label="이름·주소·시설 검색" autocomplete="off">
    <select id="filter-type" aria-label="캠핑 유형">{"".join(type_opts)}</select>
    <select id="filter-pet" aria-label="반려동물">{"".join(pet_opts)}</select>
    <select id="filter-around" aria-label="주변 이용가능 시설">{"".join(around_opts)}</select>
  </div>
  <div class="filter-label">부대시설 (모두 갖춘 곳만 표시)</div>
  <div class="filter-chips">{fac_boxes}</div>
  <div class="filter-actions"><button class="btn-reset" type="button" id="filter-reset">필터 초기화</button>
  <span class="filter-status" id="filter-status" aria-live="polite">전체 {n:,}곳</span></div>
</section>

{ads_comment("시군구 목록 상단 배너")}

<div class="camp-list" id="camp-list">{cards}</div>
<p class="empty-msg" id="filter-empty" hidden>조건에 맞는 캠핑장이 없습니다. 필터를 줄이거나 초기화해 보세요.</p>

<section class="card">
  <h2 class="section-title" style="margin-top:0">같은 지역 조건별 목록</h2>
  <div class="chips">{"".join(f'<a class="chip" href="{t["key"]}/index.html">{t["ico"]} {esc(t["short"])} <b>{sum(1 for it in its if t["test"](it))}</b></a>' for t in THEMES if any(t["test"](it) for it in its))}</div>
  <p class="small muted" style="margin-bottom:0">{esc(DISCLAIMER)}</p>
</section>

{ads_comment("시군구 목록 하단 배너")}
'''
        desc = (f'{sd_name} {sg} 캠핑장·야영장 {n:,}곳. 오토캠핑·글램핑·카라반·일반야영장 유형과 '
                f'물놀이장·놀이터·온수·전기·와이파이·반려동물 시설로 골라보세요.')
        jsonld = [
            {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "홈", "item": self.site_url + "index.html"},
                {"@type": "ListItem", "position": 2, "name": "지역별", "item": self.site_url + "region/index.html"},
                {"@type": "ListItem", "position": 3, "name": sd_name, "item": self.site_url + f"region/{ss}/index.html"},
                {"@type": "ListItem", "position": 4, "name": sg, "item": self.site_url + f"region/{ss}/{gs}/index.html"}]},
            {"@context": "https://schema.org", "@type": "CollectionPage", "name": f"{sd_name} {sg} 캠핑장",
             "url": self.site_url + f"region/{ss}/{gs}/index.html"},
        ]
        self.page(f"region/{ss}/{gs}/index.html", root,
                  f'{sd_name} {sg} 캠핑장·야영장 {n:,}곳 — 유형·시설 필터 | {SITE_NAME}', desc, body, jsonld, priority="0.6")

    # ---------------- 시군구 × 테마 ----------------
    def build_sigungu_theme(self, ss: str, gs: str, th: dict, its: list[dict]) -> None:
        root = "../../../../"
        gm = self.sg_meta[(ss, gs)]
        n = len(its)
        cards = "".join(self.camp_card(it, root) for it in its)
        body = f'''
<nav class="breadcrumb" aria-label="현재 위치"><a href="{root}index.html">홈</a> › <a href="{root}region/index.html">지역별</a> › <a href="../../index.html">{esc(gm["sd_name"])}</a> › <a href="../index.html">{esc(gm["name"])}</a> › <span aria-current="page">{esc(th["short"])}</span></nav>
<h1 class="page-title">{esc(gm["sd_name"])} {esc(gm["name"])} {esc(th["title"])} {n:,}곳</h1>
<p class="lead">{esc(gm["sd_name"])} {esc(gm["name"])}에서 {esc(th["title"])} 목록입니다. {esc(th["desc"])}</p>
<div class="btn-row"><a class="btn" href="../index.html">← {esc(gm["name"])} 전체 캠핑장 보기</a></div>
<div class="camp-list">{cards}</div>
<p class="small muted">{esc(DISCLAIMER)} {DATA_NOTE_HTML}</p>
'''
        desc = f'{gm["sd_name"]} {gm["name"]}의 {th["title"]} {n:,}곳 목록. 시설 정보와 지도 링크를 확인하세요.'
        jsonld = [{"@context": "https://schema.org", "@type": "CollectionPage",
                   "name": f'{gm["sd_name"]} {gm["name"]} {th["title"]}', "url": self.site_url + f'region/{ss}/{gs}/{th["key"]}/index.html'}]
        self.page(f"region/{ss}/{gs}/{th['key']}/index.html", root,
                  f'{gm["sd_name"]} {gm["name"]} {th["title"]} {n:,}곳 | {SITE_NAME}', desc, body, jsonld, priority="0.4")

    # ---------------- 전국 테마 ----------------
    def build_theme(self, th: dict) -> None:
        root = "../../"
        its = [it for it in self.items if th["test"](it)]
        n = len(its)
        by_sd = collections.OrderedDict()
        by_sg = collections.OrderedDict()
        for it in its:
            by_sd.setdefault(it["sd"], []).append(it)
            by_sg.setdefault((it["ss"], it["gs"]), []).append(it)
        rows = "".join(
            f'<tr><th><a href="{root}region/{self.sido_map[sd]["slug"]}/index.html">{esc(sd)}</a></th>'
            f'<td>{len(v):,}곳</td><td>{len({(x["ss"], x["gs"]) for x in v}):,}</td></tr>'
            for sd, v in by_sd.items())
        tiles = []
        for (ss, gs), v in sorted(by_sg.items(), key=lambda kv: (-len(kv[1]), kv[1][0]["sg"])):
            gm = self.sg_meta[(ss, gs)]
            tiles.append(f'<a class="tile" href="{root}region/{ss}/{gs}/{th["key"]}/index.html">'
                         f'<div class="t-name">{esc(gm["sd_name"])} {esc(gm["name"])}</div>'
                         f'<div class="t-meta">{th["short"]} · {len(v):,}곳</div></a>')
        top = sorted(its, key=lambda x: (-len(x["f"]), x["n"]))[:30]
        body = f'''
<nav class="breadcrumb" aria-label="현재 위치"><a href="{root}index.html">홈</a> › <span aria-current="page">{esc(th["title"])}</span></nav>
<h1 class="page-title">{esc(th["title"])} — 전국 {n:,}곳</h1>
<p class="lead">{esc(th["desc"])}</p>
<div class="stats"><div class="stat"><div class="num">{n:,}</div><div class="lbl">전체</div></div>
<div class="stat"><div class="num">{len(by_sd)}</div><div class="lbl">시·도</div></div>
<div class="stat"><div class="num">{len(by_sg):,}</div><div class="lbl">시·군·구</div></div></div>
{ads_comment("테마 페이지 상단 배너")}
<h2 class="section-title">시·도별 현황</h2>
<div class="table-wrap"><table><thead><tr><th>시·도</th><th>{esc(th["short"])} 캠핑장</th><th>시군구 수</th></tr></thead><tbody>{rows}</tbody></table></div>
<h2 class="section-title">시·군·구별로 찾기</h2>
<div class="grid grid-sgg">{"".join(tiles)}</div>
<h2 class="section-title">시설이 많은 {esc(th["title"])} 예시 30곳</h2>
<section class="card">{self.link_list(top, root)}
<p class="small muted" style="margin-bottom:0">원천 데이터에 등재된 부대시설 항목이 많은 순서입니다. {esc(DISCLAIMER)}</p></section>
'''
        desc = f'{th["title"]} 전국 {n:,}곳을 시·도·시군구별로 정리했습니다. {th["desc"]}'
        jsonld = [
            {"@context": "https://schema.org", "@type": "CollectionPage", "name": th["title"],
             "url": self.site_url + f'theme/{th["key"]}/index.html'},
            {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "홈", "item": self.site_url + "index.html"},
                {"@type": "ListItem", "position": 2, "name": th["title"], "item": self.site_url + f'theme/{th["key"]}/index.html'}]},
        ]
        self.page(f"theme/{th['key']}/index.html", root, f'{th["title"]} 전국 {n:,}곳 — 지역별 목록 | {SITE_NAME}',
                  desc, body, jsonld, priority="0.7")

    # ---------------- 상세 ----------------
    def build_detail(self, it: dict) -> None:
        root = "../"
        name, sd, sg = it["n"], it["sd"], it["sg"]
        ss, gs = it["ss"], it["gs"]
        types = [TYPE_LABEL[t] for t in TYPE_ORDER if t in it["t"]]
        types_str = ", ".join(types) if types else "유형 미기재"
        addr = it["a"] or f"{sd} {sg} (상세 주소 원천 미등재)"
        mapq = f"{name} {it['a'] or (sd + ' ' + sg)}"
        kakao = "https://map.kakao.com/link/search/" + quote(mapq)
        naver = "https://map.naver.com/p/search/" + quote(mapq)

        # 기본 정보
        rows = [
            ("주소", esc(addr) if it["a"] else '<span class="muted">원천 데이터에 주소가 등재되어 있지 않습니다.</span>'),
            ("지역", f'{esc(sd)} {esc(sg)}'),
            ("캠핑 유형", esc(types_str) if it["t"] else '<span class="muted">원천 데이터에 유형별 시설 수가 모두 0으로 기재되어 유형을 확인할 수 없습니다.</span>'),
            ("반려동물 출입", esc(it["pet"]) if it["pet"] else '<span class="muted">원천 미기재</span>'),
            ("인허가일자", esc(it["pm"]) or "-"),
            ("인허가 사업장명", esc(it["bn"]) or "-"),
        ]
        info_rows = "".join(f"<tr><th>{k}</th><td>{v}</td></tr>" for k, v in rows)

        # 사이트 구성
        c = it["c"]
        srows = [
            ("일반야영장", c["gen"]), ("자동차야영장(오토캠핑)", c["auto"]), ("글램핑", c["glamp"]),
            ("카라반", c["caravan"]), ("개인 카라반", c["pcaravan"]),
        ]
        site_tbl = "".join(f"<tr><th>{k}</th><td>{v:,}면</td></tr>" for k, v in srows)
        if c["dump"]:
            site_tbl += f'<tr><th>덤프스테이션</th><td>{c["dump"]:,}개</td></tr>'
        if c["gap"]:
            site_tbl += f'<tr><th>사이트 간 거리</th><td>{c["gap"]:,}m</td></tr>'
        for i, (w, h, q) in enumerate(it["sz"], 1):
            site_tbl += (f'<tr><th>사이트 크기 {i}</th><td>{w} × {h}m'
                         + (f' · {q:,}면' if q else '') + '</td></tr>')
        has_site = any([c["gen"], c["auto"], c["glamp"], c["caravan"], c["pcaravan"], c["dump"], c["gap"], it["sz"]])

        fac_chips = "".join(f'<span class="chip chip-fac">{esc(FAC_LABEL.get(x, x))}</span>' for x in it["f"])
        around_chips = "".join(f'<span class="chip chip-around">{esc(x)}</span>' for x in it["ar"])
        theme_chips = "".join(f'<span class="chip chip-theme">{esc(x)}</span>' for x in it["th"])
        sf = it["sf"]
        sf_tbl = (f'<tr><th>소화기</th><td>{sf["fire"]:,}개</td></tr>'
                  f'<tr><th>방화수</th><td>{sf["water"]:,}개</td></tr>'
                  f'<tr><th>방화사</th><td>{sf["shovel"]:,}개</td></tr>'
                  f'<tr><th>화재감지기</th><td>{sf["detector"]:,}개</td></tr>')

        # 같은 시군구 다른 캠핑장
        same = [x for x in self.sg_items[(ss, gs)] if x["s"] != it["s"]]
        same_sorted = sorted(same, key=lambda x: (-(len(set(x["f"]) & set(it["f"]))), x["n"]))[:8]
        related = self.link_list(same_sorted, root) if same_sorted else ""
        related_html = ""
        if related:
            related_html = (f'<section class="card"><h2 class="section-title" style="margin-top:0">'
                            f'같은 {esc(sg)}의 다른 캠핑장</h2>{related}'
                            f'<p class="small" style="margin-bottom:0"><a href="{root}region/{ss}/{gs}/index.html">'
                            f'{esc(sg)} 캠핑장 전체 보기 ›</a></p></section>')

        desc = (f"{name}은 {sd} {sg}에 있는 {types_str} 캠핑장입니다. "
                f"부대시설: {', '.join(FAC_LABEL.get(x, x) for x in it['f']) if it['f'] else '원천 미기재'}. "
                f"주소: {addr}.")[:158]

        body = f'''
<nav class="breadcrumb" aria-label="현재 위치"><a href="{root}index.html">홈</a> › <a href="{root}region/index.html">지역별</a> › <a href="{root}region/{ss}/index.html">{esc(sd)}</a> › <a href="{root}region/{ss}/{gs}/index.html">{esc(sg)}</a> › <span aria-current="page">{esc(name)}</span></nav>
<h1 class="page-title">{esc(name)}</h1>
<div class="badges">{self.badges(it)}</div>
<p class="lead">{esc(sd)} {esc(sg)} · {esc(addr)}</p>
<div class="btn-row">
  <button class="fav-btn" type="button" data-fav="{esc(it["s"])}" data-name="{esc(name)}" data-url="{root}camp/{it["s"]}.html" aria-pressed="false">☆ 즐겨찾기</button>
  <a class="btn btn-kakao" href="{esc(kakao)}" target="_blank" rel="noopener noreferrer">카카오맵에서 보기</a>
  <a class="btn btn-naver" href="{esc(naver)}" target="_blank" rel="noopener noreferrer">네이버지도에서 보기</a>
</div>

<section class="card">
  <h2 class="section-title" style="margin-top:0">기본 정보</h2>
  <div class="table-wrap"><table class="info"><tbody>{info_rows}</tbody></table></div>
</section>

{ads_comment("상세 정보 위 배너")}

<section class="card">
  <h2 class="section-title" style="margin-top:0">사이트 구성</h2>
  {f'<div class="table-wrap"><table class="info"><tbody>{site_tbl}</tbody></table></div>' if has_site else '<div class="notice">원천 데이터에 주요시설 수·사이트 크기가 모두 0 또는 공란으로 기재되어 있어 사이트 구성을 안내할 수 없습니다.</div>'}
  <p class="small muted" style="margin-bottom:0">원천 데이터(야영장 등록 현황)에 기재된 시설 수입니다. 실제 운영·배치는 캠핑장에 따라 다를 수 있습니다.</p>
</section>

<section class="card">
  <h2 class="section-title" style="margin-top:0">부대시설</h2>
  {f'<div class="chips">{fac_chips}</div>' if fac_chips else '<div class="notice">원천 데이터에 부대시설 항목이 등재되어 있지 않습니다. (시설이 없다는 뜻이 아니라 미기재일 수 있습니다)</div>'}
</section>

<section class="card">
  <h2 class="section-title" style="margin-top:0">주변 이용가능 시설</h2>
  {f'<div class="chips">{around_chips}</div>' if around_chips else '<div class="notice">원천 데이터에 주변 이용가능 시설 정보가 등재되어 있지 않습니다.</div>'}
</section>

<section class="card">
  <h2 class="section-title" style="margin-top:0">테마·환경</h2>
  {f'<div class="chips">{theme_chips}</div>' if theme_chips else '<div class="notice">원천 데이터에 테마·환경 정보가 등재되어 있지 않습니다.</div>'}
</section>

<section class="card">
  <h2 class="section-title" style="margin-top:0">안전시설 (원천 기재값)</h2>
  <div class="table-wrap"><table class="info"><tbody>{sf_tbl}</tbody></table></div>
  <p class="small muted" style="margin-bottom:0">원천 데이터에 기재된 개수입니다. 0은 미기재 또는 미보유를 구분할 수 없으므로 방문 전 캠핑장에 확인하세요.</p>
</section>

<section class="card">
  <h2 class="section-title" style="margin-top:0">지도로 찾기</h2>
  <div class="btn-row"><a class="btn btn-kakao" href="{esc(kakao)}" target="_blank" rel="noopener noreferrer">카카오맵에서 보기</a><a class="btn btn-naver" href="{esc(naver)}" target="_blank" rel="noopener noreferrer">네이버지도에서 보기</a></div>
  <p class="small muted" style="margin-bottom:0">캠핑장 이름과 주소로 지도 앱 검색을 연결합니다. (외부 사이트로 이동합니다)</p>
</section>

{related_html}

<section class="card">
  <h2 class="section-title" style="margin-top:0">데이터 출처 및 안내</h2>
  <p class="small">{DATA_NOTE_HTML}</p>
  <p class="small muted">요금·예약·운영시간·전화번호·공식 홈페이지는 원천 데이터에 포함되어 있지 않아 제공하지 않습니다. {esc(DISCLAIMER)}</p>
  <p class="small muted" style="margin-bottom:0">이 페이지는 공공데이터를 정리한 일반 정보이며, 방문·이용에 대한 책임은 이용자에게 있습니다.</p>
</section>

{ads_comment("상세 하단 배너")}
'''
        ld_addr = {"@type": "PostalAddress", "addressCountry": "KR", "addressRegion": sd, "addressLocality": sg}
        if it["a"]:
            ld_addr["streetAddress"] = it["a"]
        ld = {
            "@context": "https://schema.org", "@type": "Campground", "name": name,
            "url": self.site_url + f"camp/{it['s']}.html", "description": desc,
            "address": ld_addr,
            "amenityFeature": [{"@type": "LocationFeatureSpecification", "name": FAC_LABEL.get(x, x), "value": True}
                               for x in it["f"]],
        }
        if it["pet"] in ("가능", "가능(소형견)"):
            ld["petsAllowed"] = True
        elif it["pet"] == "불가능":
            ld["petsAllowed"] = False
        jsonld = [
            {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "홈", "item": self.site_url + "index.html"},
                {"@type": "ListItem", "position": 2, "name": "지역별", "item": self.site_url + "region/index.html"},
                {"@type": "ListItem", "position": 3, "name": sd, "item": self.site_url + f"region/{ss}/index.html"},
                {"@type": "ListItem", "position": 4, "name": sg, "item": self.site_url + f"region/{ss}/{gs}/index.html"},
                {"@type": "ListItem", "position": 5, "name": name, "item": self.site_url + f"camp/{it['s']}.html"}]},
            ld,
        ]
        title_name = name
        if it["s"] in self.dup_suffix:
            title_name = f"{name} ({self.dup_suffix[it['s']]})"
        self.page(f"camp/{it['s']}.html", root,
                  f"{title_name} — {sd} {sg} {types_str} 캠핑장 | {SITE_NAME}", desc, body, jsonld, priority="0.5")

    # ---------------- 고정 페이지 ----------------
    def build_static(self) -> None:
        root = "./"
        m = self.meta
        # 소개
        body = f'''
<h1 class="page-title">{SITE_NAME} 소개</h1>
<p class="lead">아이와 함께 갈 캠핑장을 공공데이터로 정리해 보여주는 무료 정보 사이트입니다.</p>
<section class="card">
  <h2 class="section-title" style="margin-top:0">무엇을 제공하나요?</h2>
  <ul class="link-list">
    <li>전국 등록 야영장 <strong>{m["total"]:,}곳</strong>의 지역·유형·시설 정보</li>
    <li>시·도·시군구별 목록과 <strong>캠핑 유형·부대시설·반려동물·주변시설 필터</strong></li>
    <li>물놀이장·놀이터·글램핑·카라반·반려동물 등 <strong>조건별 목록</strong></li>
    <li>카카오맵·네이버지도 검색 연결, 브라우저 저장 방식의 <strong>즐겨찾기</strong></li>
  </ul>
</section>
<section class="card">
  <h2 class="section-title" style="margin-top:0">데이터는 어디서 오나요?</h2>
  <p>공공데이터포털의 <a href="https://www.data.go.kr/data/15037499/fileData.do" target="_blank" rel="noopener">한국관광공사 전국 야영장 등록 현황</a>(파일데이터 15037499)을 사용합니다. 지방자치단체 인허가 시스템에 등록된 야영장의 명칭, 위치, 주요시설, 부대시설, 주변 이용가능시설, 안전시설, 반려동물 출입 여부 등을 담은 공식 파일데이터입니다.</p>
  <p class="small muted">원천 데이터에 없는 요금·예약·운영시간·전화번호·공식 홈페이지 등은 지어내지 않고 제공하지 않습니다. 부대시설이 비어 있는 곳은 원천에 정보가 없다는 뜻이며, 시설이 없다는 의미가 아닙니다.</p>
</section>
<section class="card">
  <h2 class="section-title" style="margin-top:0">자주 묻는 질문</h2>
  <ul class="link-list">
    <li><strong>요금과 예약은 어떻게 하나요?</strong><span class="l-meta">요금·예약 정보는 원천 데이터에 없어 제공하지 않습니다. 캠핑장 공식 채널에서 확인하세요.</span></li>
    <li><strong>운영 중인지 확실한가요?</strong><span class="l-meta">원천 데이터는 지자체 인허가·등록 현황 기준이라 폐업·휴업이 반영되지 않았을 수 있습니다. {esc(DISCLAIMER)}</span></li>
    <li><strong>즐겨찾기는 어디에 저장되나요?</strong><span class="l-meta">이용 중인 브라우저의 localStorage에만 저장되며 서버로 전송되지 않습니다.</span></li>
    <li><strong>지도에 정확한 위치가 나오나요?</strong><span class="l-meta">원천 데이터에 좌표가 없어, 캠핑장 이름과 주소로 카카오맵·네이버지도 검색을 연결합니다.</span></li>
  </ul>
</section>
<section class="card">
  <h2 class="section-title" style="margin-top:0">운영 정보</h2>
  <p class="small">{esc(BIZ_FOOTER)}</p>
  <p class="small muted">{SITE_NAME}는 공공데이터를 자동으로 정리해 제공하는 정보 서비스입니다.</p>
</section>
'''
        self.page("about.html", root, f"소개 | {SITE_NAME}",
                  f"{SITE_NAME}는 공공데이터포털의 한국관광공사 전국 야영장 등록 현황으로 전국 캠핑장을 찾아주는 무료 정보 사이트입니다.",
                  body, [{"@context": "https://schema.org", "@type": "AboutPage", "name": SITE_NAME,
                          "url": self.site_url + "about.html"}], priority="0.3")

        # 이용약관
        terms = f'''
<h1 class="page-title">이용약관</h1>
<p class="lead">최종 개정일: {self.built_date}</p>
<section class="card"><h2 class="section-title" style="margin-top:0">제1조 (목적)</h2>
<p>본 약관은 {SITE_NAME}(이하 "서비스")가 제공하는 캠핑장·야영장 정보 서비스의 이용 조건과 절차, 이용자와 서비스의 권리·의무를 정합니다.</p></section>
<section class="card"><h2 class="section-title" style="margin-top:0">제2조 (서비스의 내용)</h2>
<p>서비스는 공공데이터포털에 공개된 「한국관광공사 전국 야영장 등록 현황」을 바탕으로 지역·유형·시설별 캠핑장 정보와 지도 검색 링크를 무료로 제공합니다.</p></section>
<section class="card"><h2 class="section-title" style="margin-top:0">제3조 (정보의 정확성 및 면책)</h2>
<p>서비스의 정보는 원천 공공데이터를 그대로 정리한 것으로, 원천 데이터의 오류·누락·지연 반영이 있을 수 있습니다. {esc(DISCLAIMER)} 서비스는 정보의 정확성·최신성을 보증하지 않으며, 이용자가 정보를 이용해 내린 결정과 그 결과에 대한 책임은 이용자에게 있습니다.</p></section>
<section class="card"><h2 class="section-title" style="margin-top:0">제4조 (이용자의 의무)</h2>
<p>이용자는 관련 법령과 본 약관을 준수해야 하며, 서비스를 통해 제공되는 정보를 무단으로 대량 수집·복제·재판매하거나 서비스 운영을 방해해서는 안 됩니다.</p></section>
<section class="card"><h2 class="section-title" style="margin-top:0">제5조 (지적재산권 및 공공데이터 출처)</h2>
<p>서비스의 화면·구성·편집물에 대한 권리는 운영자에게 있습니다. 원천 데이터는 한국관광공사가 공공데이터포털을 통해 제공한 공개 데이터이며, 공공데이터 이용 조건에 따라 출처를 표시합니다.</p></section>
<section class="card"><h2 class="section-title" style="margin-top:0">제6조 (광고)</h2>
<p>서비스는 운영을 위해 제3자 광고(예: Google AdSense)를 게재할 수 있습니다. 광고에 대한 자세한 내용은 개인정보처리방침의 쿠키·광고 항목을 참고하세요.</p></section>
<section class="card"><h2 class="section-title" style="margin-top:0">제7조 (약관의 변경)</h2>
<p>운영자는 필요에 따라 본 약관을 변경할 수 있으며, 변경된 약관은 서비스 화면에 게시합니다.</p></section>
<section class="card"><h2 class="section-title" style="margin-top:0">제8조 (문의)</h2>
<p>서비스 이용 관련 문의: lbhab123@gmail.com</p></section>
'''
        self.page("terms.html", root, f"이용약관 | {SITE_NAME}", f"{SITE_NAME} 이용약관 — 정보 정확성·면책·출처 안내.",
                  terms, priority="0.2")

        # 개인정보처리방침
        privacy = f'''
<h1 class="page-title">개인정보처리방침</h1>
<p class="lead">최종 개정일: {self.built_date}</p>
<section class="card"><h2 class="section-title" style="margin-top:0">1. 수집하는 개인정보 항목 및 수집 방법</h2>
<p>{SITE_NAME}는 회원가입·로그인 기능이 없으며, 이용자의 개인정보를 직접 수집하지 않습니다. 검색어·필터 설정·즐겨찾기는 이용자의 브라우저(localStorage)에만 저장되고 서버로 전송되지 않습니다.</p></section>
<section class="card"><h2 class="section-title" style="margin-top:0">2. 쿠키 및 광고</h2>
<p>서비스는 운영을 위해 Google AdSense 등 제3자 광고를 게재할 수 있습니다. 광고 사업자는 이용자의 관심에 맞는 광고 제공을 위해 쿠키를 사용할 수 있으며, 이용자는 브라우저 설정에서 쿠키를 차단하거나 삭제할 수 있습니다. Google의 광고 쿠키 사용에 대한 내용은 Google 광고 정책 페이지에서 확인할 수 있습니다.</p></section>
<section class="card"><h2 class="section-title" style="margin-top:0">3. 개인정보의 이용 목적 및 보유 기간</h2>
<p>서비스는 개인정보를 수집하지 않으므로 별도의 이용·보유 기간이 없습니다. 브라우저에 저장된 즐겨찾기는 이용자가 브라우저 데이터를 삭제하면 함께 삭제됩니다.</p></section>
<section class="card"><h2 class="section-title" style="margin-top:0">4. 제3자 제공 및 처리 위탁</h2>
<p>서비스는 이용자의 개인정보를 제3자에게 제공하거나 외부에 처리를 위탁하지 않습니다. 다만 지도 버튼을 누르면 카카오맵·네이버지도 등 외부 사이트로 이동하며, 해당 사이트의 개인정보처리방침이 적용됩니다.</p></section>
<section class="card"><h2 class="section-title" style="margin-top:0">5. 이용자의 권리</h2>
<p>이용자는 언제든지 브라우저 설정을 통해 저장된 즐겨찾기·쿠키를 삭제할 수 있습니다.</p></section>
<section class="card"><h2 class="section-title" style="margin-top:0">6. 개인정보 보호책임자 및 문의처</h2>
<p>문의: lbhab123@gmail.com · 운영: 비에이치(BH)</p></section>
'''
        self.page("privacy.html", root, f"개인정보처리방침 | {SITE_NAME}", f"{SITE_NAME} 개인정보처리방침 — 쿠키·광고·문의 안내.",
                  privacy, priority="0.2")

        # 404
        body404 = f'''
<h1 class="page-title">페이지를 찾을 수 없습니다</h1>
<p class="lead">주소가 바뀌었거나 삭제된 페이지입니다.</p>
<div class="btn-row"><a class="btn btn-primary" href="{root}index.html">홈으로 가기</a><a class="btn" href="{root}region/index.html">지역별로 찾기</a></div>
'''
        self.page("404.html", root, f"페이지를 찾을 수 없습니다 | {SITE_NAME}",
                  "요청하신 페이지를 찾을 수 없습니다.", body404, robots="noindex,follow", priority=None)

    # ---------------- 부가 파일 ----------------
    def write_aux(self) -> None:
        today = self.built_date
        urls = "".join(
            f"  <url><loc>{esc(self.site_url + rel)}</loc><lastmod>{today}</lastmod><priority>{p}</priority></url>\n"
            for rel, p in self.urls)
        (DIST / "sitemap.xml").write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + urls + "</urlset>\n", encoding="utf-8")
        (DIST / "robots.txt").write_text(
            f"User-agent: *\nAllow: /\n\nSitemap: {self.site_url}sitemap.xml\n", encoding="utf-8")
        (DIST / "ads.txt").write_text(AD_TXT + "\n", encoding="utf-8")
        (DIST / ".nojekyll").write_text("", encoding="utf-8")
        # 검색 색인
        sidx = []
        for it in self.items:
            fac = " ".join(FAC_LABEL.get(x, x) for x in it["f"])
            sidx.append([it["n"], f'{it["sd"]} {it["sg"]}', it["s"],
                         " ".join(TYPE_LABEL[t] for t in TYPE_ORDER if t in it["t"]),
                         it["a"], fac])
        (DIST / "data").mkdir(parents=True, exist_ok=True)
        (DIST / "data" / "search-index.json").write_text(
            json.dumps({"items": sidx}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    # ---------------- 전체 빌드 ----------------
    def build(self) -> None:
        if DIST.exists():
            shutil.rmtree(DIST)
        DIST.mkdir(parents=True)
        shutil.copytree(ASSETS, DIST / "assets")
        self.build_home()
        self.build_region_index()
        for sd in self.meta["by_sido"].values():
            self.build_sido(sd)
            for g in sd["sigungu"]:
                ss, gs = sd["slug"], g["slug"]
                self.build_sigungu(ss, gs)
                its = self.sg_items[(ss, gs)]
                for th in THEMES:
                    sub = [it for it in its if th["test"](it)]
                    if sub:
                        self.build_sigungu_theme(ss, gs, th, sub)
        for th in THEMES:
            self.build_theme(th)
        for it in self.items:
            self.build_detail(it)
        self.build_static()
        self.write_aux()
        print(f"  · 빌드 완료: HTML {self.written:,}개 · sitemap {len(self.urls):,} URL", flush=True)


def main() -> None:
    global DIST
    ap = argparse.ArgumentParser()
    ap.add_argument("--site-url", default=SITE_URL)
    ap.add_argument("--out", default=str(DIST))
    args = ap.parse_args()
    DIST = pathlib.Path(args.out).resolve()
    data = json.loads((DATA / "items.json").read_text(encoding="utf-8"))
    b = Builder(data, args.site_url)
    b.build()


if __name__ == "__main__":
    main()
