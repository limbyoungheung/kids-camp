#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
fetch_data.py — 한국관광공사 「전국 야영장 등록 현황」(공공데이터포털 파일데이터 15037499) 자동 수집·정규화

  · 원천     : https://www.data.go.kr/data/15037499/fileData.do  (CSV, 반기 갱신, 로그인·인증키 불필요)
  · 수집     : 데이터포털 페이지에서 최신 파일 ID 자동 탐색(POST selectFileDataDownload.do) → CSV 다운로드
  · 원천 필드: 야영장명, 도, 시군구, 주소, 주요시설(일반/자동차/글램핑/카라반/개인 카라반/덤프스테이션),
               사이트 크기·수량, 인허가일자·사업장명, 부대시설, 주변이용가능시설, 테마환경,
               소화기·방화수·방화사·화재감지기 개수, 반려동물출입
  · 출력     : data/items.json   (정규화 항목 + 지역/시도 집계·메타)
  · 갱신     : 매일 04:00 KST (GitHub Actions) — 원천 데이터는 반기 1회 갱신

사용:
  python3 fetch_data.py                              # 탐색→다운로드→정규화 (전체)
  python3 fetch_data.py --file raw/파일.csv          # 받아 둔 CSV 로 오프라인 정규화
  python3 fetch_data.py --force                      # 같은 파일이어도 다시 내려받음
"""
from __future__ import annotations

import argparse
import collections
import csv
import datetime as dt
import hashlib
import json
import pathlib
import re
import shutil
import sys
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent
RAW = ROOT / "raw"
DATA = ROOT / "data"

DATASET_PK = "15037499"
DATASET_PAGE = "https://www.data.go.kr/data/15037499/fileData.do"
DATASET_NAME = "한국관광공사 전국 야영장 등록 현황"
PROVIDER = "한국관광공사"
LICENSE = "이용허락범위 제한 없음 (공공데이터포털)"
KST = dt.timezone(dt.timedelta(hours=9))
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/120 Safari/537.36")
# 자동 탐색이 실패했을 때 쓰는 마지막 확인 URL (2026-12-31 확인, 2026-09-23 반영본)
FALLBACK_FILE_URL = ("https://www.data.go.kr/cmm/cmm/fileDownload.do"
                     "?atchFileId=FILE_000000007716222&fileDetailSn=1&insertDataPrcus=N")
FALLBACK_DATA_NAME = "한국관광공사 전국 야영장 등록 현황_20260923"

# ---------------------------------------------------------------------------
# 시도 표준명/slug (원천 도 값이 이미 표준명 — 2026-07-01 전남광주통합특별시 반영)
# ---------------------------------------------------------------------------
SIDO_ORDER = [
    "서울특별시", "부산광역시", "대구광역시", "인천광역시", "대전광역시", "울산광역시",
    "세종특별자치시", "경기도", "강원특별자치도", "충청북도", "충청남도",
    "전북특별자치도", "전남광주통합특별시", "경상북도", "경상남도", "제주특별자치도",
]
SIDO_SLUG = {
    "서울특별시": "seoul", "부산광역시": "busan", "대구광역시": "daegu",
    "인천광역시": "incheon", "대전광역시": "daejeon", "울산광역시": "ulsan",
    "세종특별자치시": "sejong", "경기도": "gyeonggi", "강원특별자치도": "gangwon",
    "충청북도": "chungbuk", "충청남도": "chungnam", "전북특별자치도": "jeonbuk",
    "전남광주통합특별시": "jeonnam-gwangju", "경상북도": "gyeongbuk",
    "경상남도": "gyeongnam", "제주특별자치도": "jeju",
}

# 한글 → 로마자 slug (국어의 로마자 표기법 간이 규칙; URL slug 용도)
_CHO = ['g', 'kk', 'n', 'd', 'tt', 'r', 'm', 'b', 'pp', 's', 'ss', '', 'j', 'jj', 'ch', 'k', 't', 'p', 'h']
_JUNG = ['a', 'ae', 'ya', 'yae', 'eo', 'e', 'yeo', 'ye', 'o', 'wa', 'wae', 'oe', 'yo', 'u', 'wo', 'we',
         'wi', 'yu', 'eu', 'ui', 'i']
_JONG = ['', 'k', 'k', 'k', 'n', 'n', 'n', 't', 'l', 'k', 'k', 'l', 'l', 'l', 'p', 'l', 'm', 'p', 'p', 't',
         't', 'ng', 't', 't', 't', 'k', 't', 'p', 't']


def romanize(text: str) -> str:
    out = []
    for ch in text:
        code = ord(ch)
        if 0xAC00 <= code <= 0xD7A3:
            s = code - 0xAC00
            out.append(_CHO[s // 588] + _JUNG[(s % 588) // 28] + _JONG[s % 28])
        elif ch.isalnum() and ord(ch) < 128:
            out.append(ch.lower())
        elif ch in (' ', '-', '_', '.'):
            out.append('-')
    return re.sub(r'-+', '-', ''.join(out)).strip('-')


def sigungu_slug(name: str) -> str:
    name = (name or "").strip()
    if not name:
        return "etc"
    parts = []
    for p in name.split():
        m = re.match(r'^(.+?)(구|시|군|읍|면)$', p)
        if m and len(m.group(1)) >= 1:
            parts.append(romanize(m.group(1)) + "-" + romanize(m.group(2)))
        else:
            parts.append(romanize(p))
    return "-".join(x for x in parts if x) or "etc"


def s(v) -> str:
    return "" if v is None else str(v).strip()


def num(v) -> int:
    t = re.sub(r'[^0-9-]', '', s(v))
    if not t or t == '-':
        return 0
    try:
        return int(t)
    except ValueError:
        return 0


def tokens(v) -> list[str]:
    return [t.strip() for t in s(v).split(",") if t.strip()]


# ---------------------------------------------------------------------------
# 다운로드
# ---------------------------------------------------------------------------
def http_get(url: str, timeout: int = 90) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": DATASET_PAGE})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def discover_latest_file() -> dict | None:
    """데이터포털 파일데이터 페이지에서 최신 첨부파일 ID 를 찾는다."""
    try:
        html = http_get(DATASET_PAGE, timeout=60).decode("utf-8", "replace")
        m = re.search(
            r"fn_fileDataDown\('(\d+)',\s*'([^']+)',\s*'([^']*)',\s*'([^']*)',\s*'(\d+)'\)", html)
        if not m:
            return None
        pk, uddi, atch, sn, _hist = m.groups()
        body = urllib.parse.urlencode({
            "publicDataDetailPk": uddi, "publicDataPk": pk, "atchFileId": atch,
            "fileDetailSn": sn, "publicDataTyCode": "PR0051",
        }).encode()
        req = urllib.request.Request(
            "https://www.data.go.kr/tcs/dss/selectFileDataDownload.do", data=body,
            headers={"User-Agent": UA, "X-Requested-With": "XMLHttpRequest",
                     "Referer": DATASET_PAGE,
                     "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8"})
        with urllib.request.urlopen(req, timeout=60) as r:
            j = json.loads(r.read().decode("utf-8"))
        if not j.get("status") or not j.get("atchFileId"):
            return None
        info = j.get("dataSetFileDetailInfo") or {}
        return {
            "url": ("https://www.data.go.kr/cmm/cmm/fileDownload.do"
                    f"?atchFileId={j['atchFileId']}&fileDetailSn={j.get('fileDetailSn', '1')}"
                    "&insertDataPrcus=N"),
            "atch": j["atchFileId"],
            "name": info.get("dataNm") or info.get("publicDataSj") or DATASET_NAME,
        }
    except Exception as e:  # noqa: BLE001
        print(f"  · 최신 파일 자동 탐색 실패({type(e).__name__}) → 마지막 확인 URL 사용", flush=True)
        return None


def fetch_csv(force: bool = False) -> tuple[pathlib.Path, dict]:
    RAW.mkdir(parents=True, exist_ok=True)
    disc = discover_latest_file()
    if disc:
        url, data_name, atch = disc["url"], disc["name"], disc.get("atch", "")
    else:
        url, data_name, atch = FALLBACK_FILE_URL, FALLBACK_DATA_NAME, "FILE_000000007716222"

    meta_p = RAW / "download_meta.json"
    target = RAW / "camping_latest.csv"
    if target.exists() and not force and meta_p.exists():
        try:
            prev = json.loads(meta_p.read_text(encoding="utf-8"))
            if prev.get("url") == url and prev.get("size") == target.stat().st_size:
                print(f"  · 이미 받은 파일 재사용: {prev.get('name')} ({target.stat().st_size:,}B)", flush=True)
                return target, prev
        except Exception:  # noqa: BLE001
            pass
    print(f"  · 다운로드: {data_name}", flush=True)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": DATASET_PAGE})
    with urllib.request.urlopen(req, timeout=180) as r:
        blob = r.read()
        disp = r.headers.get("Content-Disposition", "")
    m = re.search(r'filename\*?=(?:UTF-8\'\')?"?([^";]+)"?', disp)
    fname = urllib.parse.unquote(m.group(1)) if m else f"{data_name}.csv"
    if not blob or len(blob) < 10000:
        raise RuntimeError(f"다운로드 실패 — {len(blob)}B")
    target.write_bytes(blob)
    meta = {
        "url": url, "atch": atch, "name": data_name, "filename": fname,
        "size": len(blob), "sha256": hashlib.sha256(blob).hexdigest(),
        "fetched_at": dt.datetime.now(KST).isoformat(timespec="seconds"),
    }
    meta_p.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"  · 저장: {fname} ({len(blob):,}B)", flush=True)
    return target, meta


# ---------------------------------------------------------------------------
# 정규화
# ---------------------------------------------------------------------------
def parse_csv(path: pathlib.Path) -> tuple[list[dict], list[str]]:
    raw = path.read_bytes()
    text = None
    for enc in ("cp949", "utf-8-sig", "utf-8"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        raise RuntimeError("CSV 인코딩 해석 실패")
    rows = list(csv.reader(text.splitlines()))
    hdr = [h.strip() for h in rows[0]]
    out = []
    for r in rows[1:]:
        if not any(x.strip() for x in r):
            continue
        d = dict(zip(hdr, r))
        out.append(d)
    return out, hdr


def normalize(rows: list[dict]) -> dict:
    items = []
    used_slugs: set[str] = set()
    for d in rows:
        name = s(d.get("야영장명"))
        if not name:
            continue
        sido = s(d.get("도"))
        if sido not in SIDO_SLUG:
            # 예외 표기 보정 (예: '강원도' → '강원특별자치도')
            alias = {"강원도": "강원특별자치도", "전라북도": "전북특별자치도",
                     "전라남도": "전남광주통합특별시", "광주광역시": "전남광주통합특별시",
                     "제주도": "제주특별자치도", "충북": "충청북도", "충남": "충청남도",
                     "경북": "경상북도", "경남": "경상남도", "경기": "경기도"}
            sido = alias.get(sido, sido)
        sg = s(d.get("시군구"))
        addr = s(d.get("주소"))
        c = {
            "gen": num(d.get("주요시설 일반야영장")),
            "auto": num(d.get("주요시설 자동차야영장")),
            "glamp": num(d.get("주요시설 글램핑")),
            "caravan": num(d.get("주요시설 카라반")),
            "pcaravan": num(d.get("주요시설 개인 카라반")),
            "dump": num(d.get("주요시설 덤프스테이션")),
            "gap": num(d.get("사이트간 거리")),
        }
        types = []
        if c["auto"] > 0:
            types.append("auto")
        if c["gen"] > 0:
            types.append("gen")
        if c["glamp"] > 0:
            types.append("glamp")
        if c["caravan"] > 0 or c["pcaravan"] > 0:
            types.append("caravan")
        sizes = []
        for i in (1, 2, 3):
            w = num(d.get(f"사이트 크기{i} 가로"))
            h = num(d.get(f"사이트 크기{i} 세로"))
            q = num(d.get(f"사이트 크기{i} 수량"))
            if w or h or q:
                sizes.append([w, h, q])
        fac = tokens(d.get("부대시설"))
        around = tokens(d.get("주변이용가능시설"))
        theme = tokens(d.get("테마환경"))
        pet = s(d.get("반려동물출입"))
        sf = {
            "fire": num(d.get("소화기 개수")),
            "water": num(d.get("방화수 개수")),
            "shovel": num(d.get("방화사 개수")),
            "detector": num(d.get("화재감지기 개수")),
        }
        sslug = SIDO_SLUG.get(sido, "etc")
        gslug = sigungu_slug(sg)
        base = f"{gslug}-{romanize(name)[:34] or 'camp'}"
        h = hashlib.sha1(f"{name}|{addr}|{sido}|{sg}".encode("utf-8")).hexdigest()[:6]
        slug = f"{base}-{h}"
        n = 1
        while slug in used_slugs:
            n += 1
            slug = f"{base}-{h}{n}"
        used_slugs.add(slug)
        items.append({
            "s": slug, "n": name, "sd": sido, "ss": sslug, "sg": sg, "gs": gslug,
            "a": addr, "t": types, "c": c, "sz": sizes,
            "f": fac, "ar": around, "th": theme, "pet": pet, "sf": sf,
            "pm": s(d.get("인허가일자")), "bn": s(d.get("인허가 사업장 명")),
        })

    # 정렬: 시도 순서 → 시군구 → 이름
    sido_rank = {n: i for i, n in enumerate(SIDO_ORDER)}
    items.sort(key=lambda x: (sido_rank.get(x["sd"], 99), x["sg"], x["n"]))

    # 집계
    by_sido = collections.OrderedDict()
    for sd in SIDO_ORDER:
        sgs = collections.OrderedDict()
        for it in items:
            if it["sd"] != sd:
                continue
            sgs.setdefault(it["sg"], {"name": it["sg"], "slug": it["gs"], "count": 0})
            sgs[it["sg"]]["count"] += 1
        if sgs:
            by_sido[sd] = {"name": sd, "slug": SIDO_SLUG[sd],
                           "count": sum(v["count"] for v in sgs.values()),
                           "sigungu": list(sgs.values())}

    fac_counts = collections.Counter()
    around_counts = collections.Counter()
    theme_counts = collections.Counter()
    type_counts = collections.Counter()
    pet_counts = collections.Counter()
    for it in items:
        for t in it["f"]:
            fac_counts[t] += 1
        for t in it["ar"]:
            around_counts[t] += 1
        for t in it["th"]:
            theme_counts[t] += 1
        for t in it["t"]:
            type_counts[t] += 1
        pet_counts[it["pet"] or "미기재"] += 1

    meta = {
        "dataset": DATASET_NAME,
        "dataset_pk": DATASET_PK,
        "source_url": DATASET_PAGE,
        "provider": PROVIDER,
        "license": LICENSE,
        "total": len(items),
        "sido_count": len(by_sido),
        "sigungu_count": sum(len(v["sigungu"]) for v in by_sido.values()),
        "type_counts": dict(type_counts),
        "pet_counts": dict(pet_counts),
        "facility_counts": dict(fac_counts.most_common()),
        "around_counts": dict(around_counts.most_common()),
        "theme_counts": dict(theme_counts.most_common()),
        "no_facility_info": sum(1 for it in items if not it["f"]),
        "no_address": sum(1 for it in items if not it["a"]),
        "no_pet_info": sum(1 for it in items if not it["pet"]),
        "no_type_info": sum(1 for it in items if not it["t"]),
        "water_play": sum(1 for it in items if "물놀이장" in it["f"]),
        "playground": sum(1 for it in items if "놀이터" in it["f"]),
        "pet_ok": sum(1 for it in items if it["pet"] in ("가능", "가능(소형견)")),
        "electric": sum(1 for it in items if "전기" in it["f"]),
        "hotwater": sum(1 for it in items if "온수" in it["f"]),
        "wifi": sum(1 for it in items if "무선인터넷" in it["f"]),
        "by_sido": by_sido,
    }
    return {"meta": meta, "items": items}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", help="받아 둔 CSV 경로(오프라인 정규화)")
    ap.add_argument("--force", action="store_true", help="같은 파일이어도 다시 다운로드")
    args = ap.parse_args()

    DATA.mkdir(parents=True, exist_ok=True)
    if args.file:
        csv_path = pathlib.Path(args.file)
        dmeta = {"name": csv_path.name, "filename": csv_path.name,
                 "size": csv_path.stat().st_size, "url": "", "fetched_at": ""}
    else:
        csv_path, dmeta = fetch_csv(force=args.force)

    rows, hdr = parse_csv(csv_path)
    print(f"  · 원천 CSV: {len(rows):,}행 · 컬럼 {len(hdr)}개", flush=True)
    result = normalize(rows)
    meta = result["meta"]
    meta.update({
        "data_name": dmeta.get("name", ""),
        "file_name": dmeta.get("filename", ""),
        "file_sha256": dmeta.get("sha256", hashlib.sha256(csv_path.read_bytes()).hexdigest()),
        "fetched_at": dmeta.get("fetched_at") or dt.datetime.now(KST).isoformat(timespec="seconds"),
        "built_at": dt.datetime.now(KST).isoformat(timespec="seconds"),
        "columns": hdr,
    })
    out = DATA / "items.json"
    out.write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"  · 정규화: {meta['total']:,}곳 · 시도 {meta['sido_count']} · 시군구 {meta['sigungu_count']}", flush=True)
    print(f"  · 유형: {meta['type_counts']}", flush=True)
    print(f"  · 반려동물: {meta['pet_counts']}", flush=True)
    print(f"  · 저장: {out.relative_to(ROOT)} ({out.stat().st_size:,}B)", flush=True)


if __name__ == "__main__":
    main()
