"""4단계 시범: 시행 중 정책의 정책문서 PDF를 네이버 웹문서 검색(NAVER API HUB)으로 찾는다.

대상: data/collection/02_targets/active_targets.csv 의 pilot=1 (10이 seed 고정으로 뽑은 30건)
흐름 (정책마다)
  1) 검색어 3개로 웹문서 검색 → 결과 링크 수집. 응답은 data/collection/archive/s3_search_pilot/naver/에 저장해 다시 실행해도 API를 다시 부르지 않는다
     - 서울시·자치구 정책인데 정책명에 '서울'이 없으면 검색어 앞에 '서울'을 붙인다 (다른 지역 문서가 걸리는 것 방지)
     - 3번째 검색어의 기관: 운영기관(raw JSON operInstCdNm)이 있으면 그것, 없으면 주관기관 첫 단어
  2) 공공 도메인(go.kr·or.kr·re.kr + 기존 정책 링크에 나온 도메인)만 남긴다. 블로그·뉴스 제외
     - 링크가 .pdf로 끝나면 바로 후보 (route=direct)
     - 링크가 파일 다운로드 주소(fileDown·downloadFile 등, 05의 FILE_HINT)면 받아서 형식 판정 (route=file)
     - 아니면 제목이 정책명과 맞는(REL 이상) 페이지만 열어 첨부 링크를 뽑는다 (route=page)
     - 뷰어·프로그램 설치 링크(한컴오피스 다운로드 등)는 후보에서 뺀다
  관련도(rel): 05의 name_match와 같되, 핵심어 끝의 '사업'을 뗀 형태(3자 이상)도 일치로 본다
     (정책명 '청년예술지원사업' ↔ 페이지 '청년예술지원'). '지원사업'까지 떼면 '청년예술'이 되어
     다른 지역 '청년예술활동 지원사업'까지 맞으므로 '사업'만 뗀다. 11 안에서만 적용, 05는 그대로
  2.5) 받기 전에 검색 결과 제목·링크 라벨·URL 파일명의 정책명 관련도(pre_rel)로 정렬하고, 0이면 받지 않는다(skip_rel0)
  3) 후보를 받아 실제 형식을 판정(08), PDF면 텍스트 층·관련도 검사(09), 문서 유형 판정(doc_type)
     정책당 페이지 PAGES_PER_POLICY개, 받는 파일 FILES_PER_POLICY개 상한
문서 유형(doc_type, 파일명 + 앞 2쪽 키워드, 휴리스틱 → review_sample.csv로 사람 판정과 대조)
  보도자료 > 양식 > 정책문서 > 기타 순으로 먼저 맞는 것
문서 연도(doc_year): 파일명 연도 우선, 없으면 본문 앞부분 최빈 연도. 지난 연도 문서도 탈락시키지 않는다(HANDOFF_07 결정)
문서 형식(doc_form): 텍스트 / 이미지(포스터·스캔, OCR 필요). 관련 있는 이미지 PDF는 '이미지(OCR필요)'로 따로 집계
규칙: robots.txt 준수, 같은 도메인 1.5초 간격, 로그인 페이지 미진입 (05·08과 같은 Surveyor 사용). LLM 호출 없음

입력: data/collection/02_targets/active_targets.csv, data/collection/archive/s1_link_survey/link_classified.csv, .env(NAVER_CLIENT_ID, NAVER_CLIENT_SECRET)
출력: data/collection/archive/s3_search_pilot/naver/<해시>.json   검색 응답 캐시
      data/collection/archive/s3_search_pilot/files/<att_id>.<형식> 받은 파일
      data/collection/archive/s3_search_pilot/candidates.csv      후보 1행 (검색 결과 → 다운로드 → 판정)
      data/collection/archive/s3_search_pilot/pilot_policies.csv  정책 1행 (가장 좋은 결과)
      data/collection/archive/s3_search_pilot/review_sample.csv   사람 판정용 (PDF 전부, 판정 칸 비움)

실행 (프로젝트 루트, venv 켠 상태):
  python data_collection/11_find_pdf_pilot.py --limit 3   # 먼저 3건만
  python data_collection/11_find_pdf_pilot.py             # 시범 30건 (이미 끝난 정책은 건너뜀)
  python data_collection/11_find_pdf_pilot.py --redo      # candidates.csv를 새로 씀 (열 구성이 바뀌면 필수)
  python data_collection/11_find_pdf_pilot.py --summary   # 검색·다운로드 없이 요약만 다시 계산 (10을 다시 돌린 뒤)
  python data_collection/11_find_pdf_pilot.py --all --limit 3   # 시범 외 대상(pilot=0)을 data/collection/archive/s4_search_full/에 (먼저 3건)
  python data_collection/11_find_pdf_pilot.py --all             # 시범 외 대상 전체 (끝난 정책은 건너뜀, 중단 후 이어서 가능)
  python data_collection/11_find_pdf_pilot.py --all --summary   # data/collection/archive/s4_search_full/ 요약만 다시 계산
요약은 현재 active_targets.csv의 pilot=1만 센다 (10에서 대상에서 빠진 정책의 후보 행은 집계에서 제외)
※ 2026-12-12 정리 때 archive 안의 naver/ 캐시 폴더를 지웠다. 다시 실행하면 검색 API를 다시 호출한다(16번만 data/collection/cache/naver/ 사용).
"""
import argparse
import csv
import hashlib
import importlib
import json
import os
import re
import sys
import time
from collections import Counter
from pathlib import Path
from urllib.parse import unquote, urljoin, urlparse

from bs4 import BeautifulSoup

import common

_s = importlib.import_module("05_survey_links")       # robots·간격·UA·name_match
_d = importlib.import_module("08_download_attachments")  # 다운로드·매직 바이트 판정
_c = importlib.import_module("09_summarize_docs")     # pdf_check

API_URL = "https://naverapihub.apigw.ntruss.com/search/v1/webkr"
DISPLAY = 20
REL = 0.5
PAGES_PER_POLICY = 5        # 실제로 연 페이지만 센다 (robots 차단·중복은 세지 않음)
FILES_PER_POLICY = 6
PUBLIC_SUFFIX = (".go.kr", ".or.kr", ".re.kr")
DENY = re.compile(r"(blog\.|cafe\.|tistory|news|press|naver\.com|daum\.net|youtube|instagram|facebook|"
                  r"youthcenter\.go\.kr)", re.I)   # 온통청년 상세 페이지는 첨부가 없음(05 탐침 20/20 무관)

# 뷰어·프로그램 설치 링크. 파일 다운로드 주소처럼 보여도 문서가 아니다 (opengov.seoul '한컴오피스 다운로드 바로가기')
INSTALL = re.compile(r"(hancom|한컴|acrobat|adobe|뷰어\s*(설치|다운)|(프로그램|오피스|리더|reader)\s*(설치|다운))", re.I)

DOC_TYPES = [   # (유형, 정규식) — 위에서부터 먼저 맞는 것
    ("보도자료", re.compile(r"보도\s*자료|보도\s*참고|보도일시|배포일시|엠바고|press\s*release", re.I)),
    ("양식", re.compile(r"서식|양식|신청서|동의서|확인서|서약서|계획서\s*\(작성|\[별지", re.I)),
    ("정책문서", re.compile(r"공고|모집|안내|가이드|지침|시행\s*계획|매뉴얼|요강|운영\s*계획|사업\s*개요|Q&A|FAQ", re.I)),
]
CAND_FIELDS = ["plcyNo", "plcyNm", "route", "query", "rank", "result_title", "page_url", "url", "att_id",
               "pre_rel", "status", "real_type", "pdf_state", "pages", "chars", "rel", "doc_type", "years", "filename",
               "saved", "error"]


def doc_type(filename, head, pages):
    """파일명은 앞에 두 번 넣어 본문보다 무겁게 본다. 양식은 4쪽 이하일 때만."""
    text = f"{filename} {filename} {head[:3000]}"
    for name, rx in DOC_TYPES:
        if rx.search(text) and (name != "양식" or (pages or 0) <= 4 or rx.search(filename)):
            return name
    return "기타"


def years(filename, head):
    ys = sorted(set(re.findall(r"20[12]\d(?=년|\.|\s|_|-|\)|$)", f"{filename} {head[:3000]}")))
    return "|".join(ys[-3:])


def doc_year(filename, head):
    """문서 연도 1개 (years는 언급된 연도 나열이라 2026 공고도 '2025|2026|2027'이 된다).
    1) 파일명의 20XX 중 가장 큰 값  2) 없으면 본문 앞부분 '20XX년'·'20XX. 월' 중 가장 많이 나온 값(동률이면 큰 값)
    3) 둘 다 없으면 빈칸 → 사람 확인 (이미지 PDF는 본문이 없어 파일명에 연도가 없으면 빈칸)"""
    fn = unquote(filename or "")
    ys = re.findall(r"(?<!\d)(20[12]\d)(?!\d)", fn)
    if ys:
        return max(ys)
    c = Counter(re.findall(r"(?<!\d)(20[12]\d)\s*(?:년|\.\s*\d)", head or ""))
    if not c:
        return ""
    return max(c.items(), key=lambda kv: (kv[1], kv[0]))[0]


def doc_form(pdf_state):
    """텍스트 층 유무. scan = 쪽당 글자 수가 09의 SCAN_CPP 미만 (포스터·이미지·스캔본, OCR 필요)."""
    return {"text": "텍스트", "scan": "이미지"}.get(pdf_state, pdf_state or "")


def is_image_related(r):
    """이미지 PDF는 본문으로 관련도를 못 재므로 파일명 관련도(rel)와 받기 전 관련도(pre_rel) 중 큰 값으로 본다."""
    vals = [float(v) for v in (r.get("rel"), r.get("pre_rel")) if v not in (None, "")]
    return r.get("pdf_state") == "scan" and bool(vals) and max(vals) >= REL


def fix_mojibake(s):
    """UTF-8/CP949 바이트가 latin-1로 읽혀 깨진 파일명(예: 'ê²½ê¸°…')을 되살린다. 한글이 이미 있으면 그대로."""
    if not s or re.search(r"[가-힣]", s) or not re.search(r"[\x80-\xff]", s):
        return s
    for src in ("latin-1", "cp1252"):
        for enc in ("utf-8", "cp949"):
            try:
                t = s.encode(src).decode(enc)
            except (UnicodeEncodeError, UnicodeDecodeError):
                continue
            if re.search(r"[가-힣]", t):
                return t
    return s


def clean(t):
    return re.sub(r"<[^>]+>", "", t or "").replace("&quot;", '"').replace("&amp;", "&").strip()


class Naver:
    def __init__(self, cache_dir, api_url):
        from dotenv import load_dotenv
        load_dotenv(common.ROOT / ".env")
        self.id, self.secret = os.getenv("NAVER_CLIENT_ID"), os.getenv("NAVER_CLIENT_SECRET")
        self.cache, self.url, self.calls = cache_dir, api_url, 0
        cache_dir.mkdir(parents=True, exist_ok=True)

    def search(self, q):
        f = self.cache / (hashlib.sha1(q.encode()).hexdigest()[:16] + ".json")
        if f.exists():
            return json.loads(f.read_text(encoding="utf-8")).get("items", [])
        if not (self.id and self.secret):
            sys.exit(".env에 NAVER_CLIENT_ID / NAVER_CLIENT_SECRET가 없습니다")
        import requests
        r = requests.get(self.url, params={"query": q, "display": DISPLAY},
                         headers={"X-NCP-APIGW-API-KEY-ID": self.id, "X-NCP-APIGW-API-KEY": self.secret}, timeout=15)
        self.calls += 1
        time.sleep(0.2)
        if r.status_code != 200:   # 키 오류·한도 초과는 계속해 봐야 같으므로 멈춘다
            sys.exit(f"검색 API HTTP {r.status_code}: {r.text[:200]}")
        data = r.json()
        f.write_text(json.dumps({"query": q, **data}, ensure_ascii=False), encoding="utf-8")
        return data.get("items", [])


def load_oper(D):
    """raw JSON에서 정책번호 → 운영기관명. 없으면 빈 dict (주관기관으로 대체)."""
    out = {}
    for f in sorted((D / "01_api" / "raw").glob("page_*.json")):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        items = d if isinstance(d, list) else ((d.get("result") or {}).get("youthPolicyList") or [])
        for it in items:
            if (it.get("operInstCdNm") or "").strip():
                out[it.get("plcyNo")] = it["operInstCdNm"].strip()
    return out


def org_name(row, oper):
    """3번째 검색어용 기관: 운영기관 우선, 없으면 주관기관. 법인 접두어를 떼고 첫 단어만 (부서명 제외)."""
    raw = oper.get(row["plcyNo"]) or row["기관"]
    raw = re.sub(r"^\s*(재단법인|사단법인|\(재\)|\(사\))\s*", "", raw)
    return (raw.split() or [""])[0]


def queries(row, oper=None):
    name = re.sub(r"\s+", " ", row["plcyNm"]).strip()
    if row.get("scope", "").startswith("seoul") and "서울" not in name:
        name = f"서울 {name}"
    inst = org_name(row, oper or {})
    third = f"{name} {inst}" if inst and inst not in name else f"{name} 주관기관"
    return [f"{name} pdf", f"{name} 공고 안내", third]


def rel(names, text):
    """정책명 핵심어가 text(공백 제거)에 나온 비율. 핵심어는 끝의 '사업'을 뗀 형태(3자 이상)도 인정."""
    flat = re.sub(r"\s+", "", text or "")
    best = 0.0
    for n in names:
        toks = _s.name_tokens(n)
        if not toks:
            continue
        hit = 0
        for t in toks:
            vs = [t, t[:-2]] if t.endswith("사업") and len(t) >= 5 else [t]
            hit += any(v in flat for v in vs)
        best = max(best, hit / len(toks))
    return round(best, 2)


def pre_rel(names, c):
    """받기 전 관련도: 검색 결과 제목·링크 라벨·URL 파일명 중 최댓값."""
    fn = unquote(Path(urlparse(c["url"]).path).name).replace("+", " ")
    return max(rel(names, c.get("result_title", "")), rel(names, c.get("_label", "")), rel(names, fn))


def page_key(u):
    """같은 게시글이 메뉴 파라미터만 달리 여러 번 나오는 경우를 하나로 본다."""
    p = urlparse(u)
    q = "&".join(sorted(x for x in p.query.split("&") if x and not x.lower().startswith(("menuno", "menu_id", "mid="))))
    return (p.netloc.lower().removeprefix("www."), p.path, q)


def page_attachments(html, base):
    """페이지의 첨부 링크(href만, JS 함수형 제외) → [(url, 라벨)]"""
    soup = BeautifulSoup(html, "html.parser")
    out, seen = [], set()
    for a in soup.find_all("a", href=True):
        href, label = a["href"].strip(), a.get_text(" ", strip=True)[:80] or a.get("title") or ""
        if href.lower().startswith(("javascript:", "#", "mailto:")):
            continue
        if not (_s.EXT_RE.search(href) or _s.FILE_HINT.search(href) or _s.EXT_RE.search(label)):
            continue
        if _s.PREVIEW.search(href) or _s.PREVIEW.search(label):
            continue
        if INSTALL.search(href) or INSTALL.search(label):
            continue
        m = _s.EXT_RE.search(href) or _s.EXT_RE.search(label)
        if m and m.group(1).lower() != "pdf":   # 확장자가 보이는데 pdf가 아니면 받지 않는다 (hwp 등)
            continue
        u = urljoin(base, href)
        if u not in seen:
            seen.add(u)
            out.append((u, label))
    return out


def main():
    ap = argparse.ArgumentParser(description="4단계 시범: 네이버 검색으로 정책문서 PDF 찾기")
    ap.add_argument("--limit", type=int, default=0, help="이번에 처리할 정책 수 (0=시범 전체)")
    ap.add_argument("--redo", action="store_true", help="candidates.csv를 새로 쓰고 처음부터 (검색은 캐시 사용)")
    ap.add_argument("--summary", action="store_true", help="검색·다운로드 없이 요약만 다시 계산")
    ap.add_argument("--all", action="store_true",
                    help="시범 외 대상 전체(pilot=0)를 처리하고 결과를 data/full/에 저장 (시범 결과와 섞지 않음)")
    # 아래는 로컬 테스트용
    ap.add_argument("--data", type=Path, default=common.DATA)
    ap.add_argument("--api-url", default=API_URL)
    ap.add_argument("--allow-domain", action="append", default=[], help="테스트용 허용 도메인")
    ap.add_argument("--gap", type=float, default=_s.GAP)
    a = ap.parse_args()
    D = a.data.resolve()
    P = D / "archive" / ("s4_search_full" if a.all else "s3_search_pilot")
    _s.GAP = a.gap
    _d.OUT_DIR = P / "files"
    _d.OUT_DIR.mkdir(parents=True, exist_ok=True)

    with open(D / "02_targets" / "active_targets.csv", encoding="utf-8-sig") as f:
        all_targets = list(csv.DictReader(f))
    targets = [r for r in all_targets if (r["pilot"] != "1") == a.all]
    if a.summary:
        summarize(P, targets, len(all_targets), a.all)
        return
    known = set(a.allow_domain)
    with open(D / "archive" / "s1_link_survey" / "link_classified.csv", encoding="utf-8-sig") as f:
        known |= {r["domain"].lower() for r in csv.DictReader(f) if r["domain"]}
    known = {d for d in known if not DENY.search(d)}

    def public(u):
        dom = urlparse(u).netloc.lower().split(":")[0]
        return not DENY.search(dom) and (dom.endswith(PUBLIC_SUFFIX) or dom in known)

    oper = load_oper(D)
    cand_csv = P / "candidates.csv"
    if cand_csv.exists() and not a.redo:
        with open(cand_csv, encoding="utf-8-sig") as f:
            if next(csv.reader(f), []) != CAND_FIELDS:
                sys.exit("candidates.csv 열 구성이 이전 버전입니다. --redo로 다시 실행하세요 (검색은 캐시 사용)")
    done = set()
    if cand_csv.exists() and not a.redo:
        with open(cand_csv, encoding="utf-8-sig") as f:
            done = {r["plcyNo"] for r in csv.DictReader(f)}
    todo = [t for t in targets if t["plcyNo"] not in done]
    if a.limit:
        todo = todo[: a.limit]
    print(f"{'전체(시범 외)' if a.all else '시범'} 대상 {len(targets)}건 / 끝난 정책 {len(done)} / 이번 {len(todo)}건")

    dropped = Counter()   # 공공 도메인이 아니라 버렸지만 제목 관련도가 REL 이상인 결과의 도메인
    naver, sv, dl = Naver(P / "naver", a.api_url), _s.Surveyor(), _d.Downloader()
    new = a.redo or not cand_csv.exists()
    with open(cand_csv, "w" if a.redo else "a", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CAND_FIELDS)
        if new:
            w.writeheader()
        for i, t in enumerate(todo, 1):
            base = {"plcyNo": t["plcyNo"], "plcyNm": t["plcyNm"]}
            names = [t["plcyNm"]]
            # 1) 검색 → 링크 모으기 (같은 링크는 처음 나온 것만)
            hits, seen = [], set()
            for q in queries(t, oper):
                for rank, it in enumerate(naver.search(q), 1):
                    link = it.get("link", "")
                    if link and link not in seen:
                        seen.add(link)
                        hits.append((q, rank, clean(it.get("title")), link))
            # 2) 후보 만들기
            cands, pages, opened, drop_n = [], 0, set(), 0
            for q, rank, title, link in hits:
                if not public(link):
                    dom = urlparse(link).netloc.lower().removeprefix("www.")
                    if not DENY.search(dom) and rel(names, title) >= REL:
                        dropped[dom] += 1
                        drop_n += 1
                    continue
                row = {**base, "query": q, "rank": rank, "result_title": title[:80]}
                if re.search(r"\.pdf$", urlparse(link).path, re.I):
                    cands.append({**row, "route": "direct", "page_url": "", "url": link})
                    continue
                if INSTALL.search(link) or INSTALL.search(title):
                    continue
                if _s.FILE_HINT.search(link):
                    cands.append({**row, "route": "file", "page_url": "", "url": link, "_label": title})
                    continue
                if pages >= PAGES_PER_POLICY or rel(names, title) < REL:
                    continue
                pkey = page_key(link)
                if pkey in opened:
                    continue
                opened.add(pkey)
                if not sv.allowed(link):
                    w.writerow({**row, "route": "page", "page_url": link, "status": "robots_blocked"})
                    continue
                pages += 1
                sv.wait(urlparse(link).netloc.lower())
                try:
                    r = sv.s.get(link, timeout=_s.TIMEOUT)
                    html = _s._decode(r.content[: _s.MAX_BYTES])
                except Exception as e:
                    w.writerow({**row, "route": "page", "page_url": link, "status": "page_error",
                                "error": f"{type(e).__name__}"[:60]})
                    continue
                atts = page_attachments(html, r.url)
                if not atts:
                    w.writerow({**row, "route": "page", "page_url": link, "status": "no_attachment"})
                for u, label in atts:
                    cands.append({**row, "route": "page", "page_url": link, "url": u, "_label": label})
            # 2.5) 받기 전 관련도로 정렬, 0이면 받지 않음 (상한을 엉뚱한 PDF가 먼저 쓰지 않게)
            for c in cands:
                c["pre_rel"] = pre_rel(names, c)
            cands.sort(key=lambda c: -c["pre_rel"])   # 같은 점수면 원래 순서(검색 순위) 유지
            got = Counter()
            for c in [c for c in cands if c["pre_rel"] == 0]:
                c.pop("_label", None)
                w.writerow({**{k: c.get(k, "") for k in CAND_FIELDS}, "status": "skip_rel0"})
                got["skip_rel0"] += 1
            cands = [c for c in cands if c["pre_rel"] > 0]
            # 3) 받기 + 판정
            for c in cands[:FILES_PER_POLICY]:
                att_id = hashlib.sha1(c["url"].encode()).hexdigest()[:12]
                res = dl.get({"url": c["url"], "page_url": c["page_url"] or c["url"],
                              "name_hint": c.pop("_label", "") or Path(urlparse(c["url"]).path).name, "att_id": att_id})
                out = {**c, "att_id": att_id, **{k: res.get(k, "") for k in ("status", "real_type", "filename", "saved", "error")}}
                out.pop("_label", None)
                out["filename"] = fix_mojibake(out["filename"])
                if res.get("real_type") == "pdf" and res.get("saved"):
                    st, n, chars, head = _c.pdf_check(_d.OUT_DIR / f"{att_id}.pdf")
                    fn = out["filename"]
                    out.update(pdf_state=st, pages=n, chars=chars, rel=rel(names, f"{fn} {head}"),
                               doc_type=doc_type(fn, head, n), years=years(fn, head))
                    if out["rel"] >= REL and st == "text":
                        got[out["doc_type"]] += 1
                    elif is_image_related({**out, "pre_rel": c.get("pre_rel")}):
                        got["이미지(OCR필요)"] += 1
                    else:
                        got["관련낮음·스캔"] += 1
                else:
                    got[res.get("status", "")] += 1
                w.writerow({k: out.get(k, "") for k in CAND_FIELDS})
            if not cands and not got:
                w.writerow({**base, "route": "-", "status": "no_candidate"})
            f.flush()
            print(f"  {i}/{len(todo)} {t['plcyNm'][:30]:30s} 검색결과 {len(hits)} → 후보 {len(cands)}  "
                  + ", ".join(f"{k} {v}" for k, v in got.most_common())
                  + (f"  | 도메인 제외(관련 높음) {drop_n}" if drop_n else ""))
    print(f"검색 API 호출 {naver.calls}회 (캐시 제외)")
    if dropped:
        print(f"공공 도메인이 아니라 버린 결과 중 제목 관련도 {REL} 이상: {sum(dropped.values())}건 (블로그·뉴스 제외)")
        print("  " + ", ".join(f"{d} {n}" for d, n in dropped.most_common(10)))
    summarize(P, targets, len(all_targets), a.all)


def summarize(P, targets, total, full=False):
    ids = {t["plcyNo"] for t in targets}
    with open(P / "candidates.csv", encoding="utf-8-sig") as f:
        rows = [r for r in csv.DictReader(f) if r["plcyNo"] in ids]   # 대상에서 빠진 정책은 집계 제외
    order = ["정책문서", "보도자료", "양식", "기타", "이미지(OCR필요)"]
    best = {}
    for r in rows:
        ok = r["real_type"] == "pdf" and r["pdf_state"] == "text" and r["rel"] and float(r["rel"]) >= REL
        if ok:
            k = r["doc_type"]
        elif r["real_type"] == "pdf":
            k = "이미지(OCR필요)" if is_image_related(r) else "pdf_관련낮음·스캔"
        else:
            k = "pdf없음"
        cur = best.get(r["plcyNo"])
        rank = (order + ["pdf_관련낮음·스캔", "pdf없음"]).index(k)
        if cur is None or rank < cur[0]:
            best[r["plcyNo"]] = (rank, k, r["route"])
    with open(P / "pilot_policies.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["plcyNo", "plcyNm", "scope", "status", "best", "route"])
        for t in targets:
            b = best.get(t["plcyNo"])
            if b:
                w.writerow([t["plcyNo"], t["plcyNm"], t["scope"], t["status"], b[1], b[2]])
    pdfs = [r for r in rows if r["real_type"] == "pdf"]
    # doc_year·doc_form은 candidates.csv 열을 늘리지 않고(--redo 불필요) 저장된 PDF를 다시 열어 계산한다
    for r in pdfs:
        head = ""
        if r["saved"] and (P.parent / r["saved"]).exists():
            head = _c.pdf_check(P.parent / r["saved"])[3]
        r["doc_year"], r["doc_form"] = doc_year(r["filename"], head), doc_form(r["pdf_state"])
    human = ["사람_유형(정책문서/보도자료/양식/기타)", "사람_이 정책 문서 맞음(Y/N)", "사람_현재 시행분(Y/N)"]
    rs_csv = P / "review_sample.csv"
    kept = {}   # 다시 써도 사람 판정이 지워지지 않게 saved 기준으로 이전 판정을 옮긴다
    if rs_csv.exists():
        with open(rs_csv, encoding="utf-8-sig") as f:
            for old in csv.DictReader(f):
                vals = [old.get(h, "") or "" for h in human]
                if old.get("saved") and any(v.strip() for v in vals):
                    kept[old["saved"]] = vals
    with open(rs_csv, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["plcyNm", "filename", "pages", "rel", "doc_type", "years", "doc_year", "doc_form", "saved", "url"]
                   + human)
        for r in pdfs:
            w.writerow([r["plcyNm"], r["filename"], r["pages"], r["rel"], r["doc_type"], r["years"],
                        r["doc_year"], r["doc_form"], r["saved"], r["url"]] + kept.pop(r["saved"], ["", "", ""]))
    if kept:   # 대상에서 빠진 정책의 판정은 버리지 않고 따로 보관
        with open(P / "review_orphans.csv", "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["saved"] + human)
            for s, vals in kept.items():
                w.writerow([s] + vals)
        print(f"대상에서 빠진 PDF의 사람 판정 {len(kept)}개 → {P / 'review_orphans.csv'}")
    n = len(best)
    c = Counter(b[1] for b in best.values())
    routes = Counter(b[2] for b in best.values() if b[1] == "정책문서")
    print(f"\n=== {'전체(시범 외)' if full else '시범'} 요약: 처리한 정책 {n}/{len(targets)}건 (정책별 가장 좋은 결과) ===")
    for k in order + ["pdf_관련낮음·스캔", "pdf없음"]:
        print(f"  {k:14s} {c[k]:3d}  {c[k] / n:.0%}" if n else "")
    if n:
        print(f"  정책문서 PDF 경로: " + ", ".join(f"{k} {v}" for k, v in routes.items()))
        if not full:
            print(f"  → 대상 {total}건으로 단순 환산 시 정책문서 PDF 약 {round(total * c['정책문서'] / n)}건 (표본 {n}건, 오차 큼)")
    print(f"사람 판정용 PDF {len(pdfs)}개 → {P / 'review_sample.csv'}")


if __name__ == "__main__":
    main()
