"""재수집: 대상 정책(active_targets.csv)의 최신 핵심 문서를 웹검색으로 찾고, 형식(PDF/HWP/HWPX/HTML)을 기록한다.

기준: docs/COLLECTION_CRITERIA.md (최신 핵심 문서 = 공고·정정공고·안내문·지침·매뉴얼, PDF만 채택)
이 스크립트는 후보를 모으고 형식을 기록할 뿐이다. 채택(핵심 여부·1개 정책 문서 여부) 판정은 결과를 보고 사람/클로드가 한다.

흐름 (정책마다)
  1) 네이버 웹검색(NAVER API HUB) 3개: '2026 {정책명} 공고' / '2026 {정책명} 안내' / '{정책명} {기관} 2026'
     응답은 data/collection/cache/naver/에 캐시 (다시 실행해도 API를 다시 부르지 않음)
  2) 공공 도메인(go.kr·or.kr·re.kr·ac.kr + 정책 JSON 링크 도메인)만 남긴다. 블로그·뉴스·온통청년 제외
     (온통청년 첨부는 별도 조회 완료: data/collection/archive/s7_recollect/youthcenter_attach_144.csv)
  3) 링크 형식 판정: URL·라벨 확장자 → pdf/hwp/hwpx, 다운로드 주소 → 받아서 매직 바이트로 판정, 나머지 → html
  4) 관련도(정책명 핵심어 비율) ≥ REL 인 공식 html 페이지는 열어서 첨부 목록(파일명 확장자)을 기록
  5) 관련 pdf 후보는 받아서 앞 3쪽 텍스트로 연도·문서 종류·관련도를 추정
규칙: robots.txt 준수, 같은 도메인 1.5초 간격, 로그인 페이지 미진입, LLM 호출 없음
의존성: requests 만 (dotenv·bs4 없이 동작). PDF 텍스트는 pdftotext(poppler) → 없으면 pymupdf

입력: data/collection/02_targets/active_targets.csv, data/collection/01_api/policies_scoped.jsonl, data/collection/archive/s7_recollect/core_survey.csv(이미 조사한 정책 건너뜀),
      .env(NAVER_CLIENT_ID, NAVER_CLIENT_SECRET)
출력: data/collection/cache/naver/*.json            검색 응답 캐시
      data/collection/archive/s7_recollect/files/s16_<해시>.pdf    받은 PDF
      data/collection/archive/s7_recollect/search_candidates.csv   후보 1행 (중단 후 다시 실행하면 끝난 정책은 건너뜀)
      data/collection/archive/s7_recollect/s16_policy_summary.csv  정책 1행 요약 (매 실행마다 candidates 전체로 다시 만듦)

실행 (프로젝트 루트):
  python data_collection/16_find_core_docs.py --limit 5
  python data_collection/16_find_core_docs.py            # 이어서 전체
  python data_collection/16_find_core_docs.py --summary  # 요약만 다시 만들기
"""
import argparse
import csv
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from collections import Counter, defaultdict
from html import unescape
from pathlib import Path
from urllib import robotparser
from urllib.parse import unquote, urljoin, urlparse

import requests

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "collection"  # 2026-12-13 구조 재설계로 이동
OUT = DATA / "archive" / "s7_recollect"
CACHE = DATA / "cache" / "naver"
FILES = OUT / "files"
CAND_CSV = OUT / "search_candidates.csv"
SUM_CSV = OUT / "s16_policy_summary.csv"

API_URL = "https://naverapihub.apigw.ntruss.com/search/v1/webkr"
DISPLAY = 20
REL = 0.5
PAGES_PER_POLICY = 5
PDFS_PER_POLICY = 5
UA = "youth-policy-rag-survey/0.2 (portfolio research)"
TIMEOUT = 15
GAP = 1.5
MAX_BYTES = 40_000_000

PUBLIC_SUFFIX = (".go.kr", ".or.kr", ".re.kr", ".ac.kr", ".seoul.kr")
DENY = re.compile(r"(blog|cafe\.|tistory|news|press|naver\.com|daum\.net|youtube|instagram|facebook|"
                  r"youthcenter\.go\.kr|korea\.kr/news|wikidocs)", re.I)
EXT_RE = re.compile(r"\.(pdf|hwpx|hwp|docx?|xlsx?|zip)(?=$|[?#&\"' )\]])", re.I)
FILE_HINT = re.compile(r"(filedown|file_down|downfile|download|atchfile|atch_file|fileid=|file_id=|getfile|"
                       r"attachfile|filesn=|fileno=|attach/down)", re.I)
PREVIEW = re.compile(r"(preview|viewer|docview|미리보기|바로보기|뷰어)", re.I)
INSTALL = re.compile(r"(hancom|한컴|acrobat|adobe|(프로그램|오피스|리더|reader)\s*(설치|다운))", re.I)
LOGIN = re.compile(r"(login|signin|/sso|member/log|/auth/)", re.I)
STOP = {"청년", "청년들", "지원", "지원사업", "사업", "서울", "서울시", "서울특별시", "정책", "운영",
        "모집", "프로그램", "안내", "2024", "2025", "2026", "년도"}

# 문서 종류 (기준 문서 2절). 위에서부터 먼저 맞는 것. 핵심 = 공고·정정공고·안내문·지침·매뉴얼
KINDS = [
    ("보도자료", r"보도\s*자료|보도\s*참고|보도일시|배포일시|엠바고"),
    ("정정공고", r"정정\s*공고|수정\s*공고|변경\s*공고|재공고"),
    ("공고", r"공고|모집\s*요강|모집\s*안내|모집\s*공고"),
    ("지침", r"지침|시행\s*계획|업무\s*처리\s*기준|운영\s*규정"),
    ("매뉴얼", r"매뉴얼|가이드\s*북|가이드라인|업무\s*편람"),
    ("FAQ/Q&A", r"FAQ|Q\s*&\s*A|자주\s*묻는|질의\s*응답"),
    ("리플렛", r"리플[렛릿]|팜플[렛릿]|브로[셔슈]어"),
    ("포스터", r"포스터|홍보물|카드\s*뉴스"),
    ("안내문", r"안내|사업\s*개요|사업\s*소개"),
    ("양식", r"서식|양식|신청서|동의서|확인서|서약서|\[별지"),
]
KINDS = [(k, re.compile(p, re.I)) for k, p in KINDS]
CORE = {"공고", "정정공고", "안내문", "지침", "매뉴얼"}

CAND_FIELDS = ["plcyNo", "plcyNm", "route", "query", "rank", "result_title", "page_url", "url", "label",
               "domain", "fmt", "pre_rel", "status", "pages", "chars", "rel", "kind", "years", "has_2026",
               "saved", "error"]
SUM_FIELDS = ["plcyNo", "plcyNm", "lclsf", "result", "best_title", "best_kind", "best_years", "best_rel",
              "best_url", "best_file", "n_pdf", "n_hwp", "n_hwpx", "n_image", "n_html_pages", "hwp_titles", "html_urls"]


# ---------------------------------------------------------------- 공용
def load_env():
    env = {}
    p = ROOT / ".env"
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            m = re.match(r"\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)\s*$", line)
            if m:
                env[m.group(1)] = m.group(2).strip().strip('"').strip("'")
    return {**env, **{k: v for k, v in os.environ.items() if k.startswith("NAVER_")}}


def strip_tags(t):
    return unescape(re.sub(r"<[^>]+>", "", t or "")).strip()


def name_tokens(name):
    toks = re.findall(r"[가-힣A-Za-z0-9]{2,}", name)
    core = [t for t in toks if t not in STOP]
    return core or toks


def rel(name, text):
    flat = re.sub(r"\s+", "", text or "")
    toks = name_tokens(name)
    if not toks:
        return 0.0
    hit = 0
    for t in toks:
        vs = [t, t[:-2]] if t.endswith("사업") and len(t) >= 5 else [t]
        hit += any(v in flat for v in vs)
    return round(hit / len(toks), 2)


def kind_of(text):
    for k, rx in KINDS:
        if rx.search(text or ""):
            return k
    return "기타"


def years(text):
    return sorted({y for y in re.findall(r"(?<!\d)(20[12]\d)(?!\d)", text or "") if "2015" <= y <= "2027"})


def clean_name(nm):
    nm = re.sub(r"^\s*\([^)]*\)\s*", "", nm)            # '(농식품부) ' 같은 접두어
    nm = re.sub(r"^\s*20\d\d(년도?)?\s*", "", nm)         # '2026 ' 접두어
    nm = re.sub(r"\([^)]*구\)$", "", nm).strip()          # '(성북구)' 꼬리는 따로 붙인다
    return re.sub(r"\s+", " ", nm)


class Naver:
    def __init__(self, env):
        self.id, self.secret, self.calls = env.get("NAVER_CLIENT_ID"), env.get("NAVER_CLIENT_SECRET"), 0
        CACHE.mkdir(parents=True, exist_ok=True)

    def search(self, q):
        f = CACHE / (hashlib.sha1(q.encode()).hexdigest()[:16] + ".json")
        if f.exists():
            return json.loads(f.read_text(encoding="utf-8")).get("items", [])
        if not (self.id and self.secret):
            sys.exit(".env에 NAVER_CLIENT_ID / NAVER_CLIENT_SECRET가 없습니다")
        r = requests.get(API_URL, params={"query": q, "display": DISPLAY}, timeout=15,
                         headers={"X-NCP-APIGW-API-KEY-ID": self.id, "X-NCP-APIGW-API-KEY": self.secret})
        self.calls += 1
        time.sleep(0.2)
        if r.status_code != 200:
            sys.exit(f"검색 API HTTP {r.status_code}: {r.text[:200]}")
        data = r.json()
        f.write_text(json.dumps({"query": q, **data}, ensure_ascii=False), encoding="utf-8")
        return data.get("items", [])


class Web:
    def __init__(self):
        self.s = requests.Session()
        self.s.headers.update({"User-Agent": UA, "Accept-Language": "ko-KR,ko;q=0.9"})
        self.last, self.robots = {}, {}

    def wait(self, dom):
        t = self.last.get(dom)
        if t is not None and GAP - (time.time() - t) > 0:
            time.sleep(GAP - (time.time() - t))
        self.last[dom] = time.time()

    def allowed(self, url):
        p = urlparse(url)
        base = f"{p.scheme}://{p.netloc}"
        if base not in self.robots:
            rp = robotparser.RobotFileParser()
            self.wait(p.netloc.lower())
            try:
                r = self.s.get(base + "/robots.txt", timeout=TIMEOUT)
                if r.status_code in (401, 403):
                    rp.disallow_all = True
                else:
                    rp.parse(r.text.splitlines() if r.status_code == 200 else [])
            except Exception:
                rp.parse([])
            self.robots[base] = rp
        return self.robots[base].can_fetch(UA, url)

    def get(self, url):
        """→ (status, content_bytes, final_url, content_type). 예외는 status 문자열로."""
        if LOGIN.search(url):
            return "login", b"", url, ""
        if not self.allowed(url):
            return "robots_blocked", b"", url, ""
        self.wait(urlparse(url).netloc.lower())
        try:
            r = self.s.get(url, timeout=TIMEOUT, allow_redirects=True, stream=True)
            if LOGIN.search(r.url):
                return "login", b"", r.url, ""
            if r.status_code != 200:
                return f"http_{r.status_code}", b"", r.url, ""
            buf = b""
            for chunk in r.iter_content(65536):
                buf += chunk
                if len(buf) > MAX_BYTES:
                    return "too_big", b"", r.url, r.headers.get("content-type", "")
            return "ok", buf, r.url, r.headers.get("content-type", "")
        except requests.exceptions.Timeout:
            return "timeout", b"", url, ""
        except Exception as e:
            return "error:" + type(e).__name__, b"", url, ""


def magic(b):
    if b[:5] == b"%PDF-":
        return "pdf"
    if b[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
        return "hwp"            # OLE (hwp·doc·xls 공통 — 공공기관 첨부는 대부분 hwp)
    if b[:2] == b"PK":
        return "hwpx" if b"mimetypeapplication/hwp" in b[:200] else "zip"
    if b[:3] == b"\xff\xd8\xff" or b[:8] == b"\x89PNG\r\n\x1a\n" or b[:4] == b"GIF8":
        return "image"
    head = b[:512].lower()
    if b"<html" in head or b"<!doctype" in head:
        return "html"
    return "unknown"


def pdf_text(path, last=3):
    if shutil.which("pdftotext"):
        try:
            t = subprocess.run(["pdftotext", "-l", str(last), "-enc", "UTF-8", str(path), "-"],
                               capture_output=True, timeout=60).stdout.decode("utf-8", "ignore")
            pages = subprocess.run(["pdfinfo", str(path)], capture_output=True, timeout=30).stdout.decode("utf-8", "ignore")
            m = re.search(r"Pages:\s*(\d+)", pages)
            return t, int(m.group(1)) if m else ""
        except Exception:
            pass
    try:
        import fitz
        d = fitz.open(path)
        return "".join(p.get_text() for p in d[:last]), d.page_count
    except Exception:
        return "", ""


def file_fmt(url, label):
    m = EXT_RE.search(unquote(url)) or EXT_RE.search(label or "")
    if m:
        e = m.group(1).lower()
        return {"doc": "doc", "docx": "doc", "xls": "xls", "xlsx": "xls"}.get(e, e)
    if re.search(r"\.(jpe?g|png|gif)\b", (label or "") + unquote(url), re.I):
        return "image"
    return "file?" if FILE_HINT.search(url) else "html"


def page_links(html, base):
    """페이지의 첨부 링크 → [(url, label, fmt)]. href 링크만 (JS 함수형 제외)."""
    out, seen = [], set()
    for m in re.finditer(r"<a\b([^>]*)>(.*?)</a>", html, re.I | re.S):
        attrs, inner = m.group(1), m.group(2)
        hm = re.search(r"href\s*=\s*[\"']([^\"']+)[\"']", attrs, re.I)
        tm = re.search(r"title\s*=\s*[\"']([^\"']+)[\"']", attrs, re.I)
        if not hm:
            continue
        href = unescape(hm.group(1).strip())
        label = (strip_tags(inner) or (tm.group(1) if tm else ""))[:120]
        if href.lower().startswith(("javascript:", "#", "mailto:")):
            continue
        if not (EXT_RE.search(href) or FILE_HINT.search(href) or EXT_RE.search(label)):
            continue
        if PREVIEW.search(href) or PREVIEW.search(label) or INSTALL.search(href) or INSTALL.search(label):
            continue
        u = urljoin(base, href)
        if u not in seen:
            seen.add(u)
            out.append((u, label, file_fmt(u, label)))
    return out


def html_title(html):
    m = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
    return strip_tags(m.group(1))[:120] if m else ""


# ---------------------------------------------------------------- 대상
def load_targets(skip_done=True, targets_csv=None):
    pol = {}
    for l in (DATA / "01_api" / "policies_scoped.jsonl").read_text(encoding="utf-8").splitlines():
        if l.strip():
            r = json.loads(l)
            pol[r["plcyNo"]] = r
    with open(targets_csv or DATA / "02_targets" / "active_targets.csv", encoding="utf-8-sig") as f:
        targets = list(csv.DictReader(f))
    done = set()
    cs = OUT / "core_survey.csv"
    if skip_done and cs.exists():
        with open(cs, encoding="utf-8-sig") as f:
            done = {r["plcyNo"] for r in csv.DictReader(f)
                    if r.get("step", "").startswith("2_") or r.get("core_status", "").startswith("확보")}
    return [t for t in targets if t["plcyNo"] not in done], pol


def official_domains(p):
    out = set()
    for k in ("aplyUrlAddr", "refUrlAddr1", "refUrlAddr2"):
        u = (p.get(k) or "").strip()
        if u.startswith("http"):
            out.add(urlparse(u).netloc.lower().removeprefix("www."))
    return out - {"youthcenter.go.kr"}


def is_official(dom, extra):
    d = dom.lower().removeprefix("www.")
    return (d.endswith(PUBLIC_SUFFIX) or d in extra) and not DENY.search(d)


def make_queries(t, p):
    nm = clean_name(t["plcyNm"])
    gu = re.search(r"\(([가-힣]+구)\)\s*$", t["plcyNm"])
    if gu:
        nm = f"{gu.group(1)} {nm}"
    elif t.get("scope", "").startswith("seoul") and "서울" not in nm:
        nm = f"서울 {nm}"
    inst = (p.get("operInstCdNm") or p.get("sprvsnInstCdNm") or "").strip()
    inst = re.sub(r"^\s*(재단법인|사단법인|\(재\)|\(사\))\s*", "", inst)
    inst = (inst.split() or [""])[0]
    third = f"{nm} {inst} 2026" if inst and inst not in nm else f"{nm} 2026 지침"
    return nm, [f"2026 {nm} 공고", f"2026 {nm} 안내", third]


# ---------------------------------------------------------------- 정책 1건
def survey(t, p, naver, web):
    no, nm_full = t["plcyNo"], t["plcyNm"]
    nm, qs = make_queries(t, p)
    extra = official_domains(p)
    rows, seen = [], set()

    def add(**kw):
        rows.append({"plcyNo": no, "plcyNm": nm_full, **kw})

    links = []   # (url, title, query, rank)
    for q in qs:
        for i, it in enumerate(naver.search(q), 1):
            u = it.get("link", "")
            if not u or u in seen:
                continue
            seen.add(u)
            links.append((u, strip_tags(it.get("title")), q, i))
    # JSON 참고 링크도 페이지 후보로 넣는다 (기관 사이트 본문·첨부 확인용)
    for k in ("refUrlAddr1", "refUrlAddr2", "aplyUrlAddr"):
        u = (p.get(k) or "").strip()
        if u.startswith("http") and u not in seen and "youthcenter" not in u:
            seen.add(u)
            links.append((u, f"[JSON {k}]", "json", 0))

    pdf_queue, pages_opened = [], 0
    for u, title, q, rank in links:
        dom = urlparse(u).netloc.lower()
        if not is_official(dom, extra):
            continue
        fmt = file_fmt(u, title)
        fn = unquote(Path(urlparse(u).path).name).replace("+", " ")
        pr = max(rel(nm, title), rel(nm, fn))
        base = dict(route="search" if q != "json" else "json", query=q, rank=rank, result_title=title,
                    page_url="", url=u, label="", domain=dom, fmt=fmt, pre_rel=pr)
        if fmt in ("pdf", "file?"):
            pdf_queue.append({**base, "_score": (pr, "2026" in title + fn)})
            continue
        if fmt != "html":
            add(**base, status="listed")
            continue
        if (pr < REL and q != "json") or pages_opened >= PAGES_PER_POLICY:
            continue
        pages_opened += 1
        st, b, final, ct = web.get(u)
        if st != "ok":
            add(**base, status=st)
            continue
        if magic(b) == "pdf":
            pdf_queue.append({**base, "fmt": "pdf", "_score": (pr, True), "_bytes": b})
            continue
        html = b.decode("utf-8", "ignore")
        if "�" in html[:2000]:
            html = b.decode("euc-kr", "ignore")
        text = strip_tags(re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html, flags=re.S | re.I))
        ptitle = html_title(html)
        att = page_links(html, final)
        prel = max(pr, rel(nm, ptitle))
        add(**{**base, "result_title": title or ptitle,
               "label": f"첨부 {len(att)}개: " + " | ".join(f"{a[2]}:{a[1][:40]}" for a in att[:6])},
            status="page_ok", rel=rel(nm, text), kind="",
            years=",".join(years(ptitle + " " + text[:3000])[-3:]), has_2026=int("2026" in text[:5000]))
        for au, al, af in att:
            ar = max(rel(nm, al), rel(nm, unquote(au)), prel if len(att) <= 5 else 0)
            row = dict(route="page_att", query=q, rank=rank, result_title=ptitle, page_url=final, url=au,
                       label=al, domain=urlparse(au).netloc.lower(), fmt=af, pre_rel=ar)
            if af == "pdf" or (af == "file?" and not EXT_RE.search(al)):
                pdf_queue.append({**row, "_score": (ar, "2026" in al)})
            else:
                add(**row, status="listed", kind=kind_of(al), years=",".join(years(al)), has_2026=int("2026" in al))

    # PDF 후보: 관련도·2026 순으로 정렬, 상위만 받는다
    pdf_queue.sort(key=lambda c: (c["_score"][0], c["_score"][1]), reverse=True)
    got = 0
    for c in pdf_queue:
        b = c.pop("_bytes", None)
        c.pop("_score", None)
        if got >= PDFS_PER_POLICY or c["pre_rel"] < REL:   # 받기 전 관련도(제목·라벨·파일명)가 낮으면 받지 않는다
            add(**c, status="skipped")
            continue
        if b is None:
            st, b, final, ct = web.get(c["url"])
            if st != "ok":
                add(**c, status=st)
                continue
        real = magic(b)
        if real != "pdf":
            add(**{**c, "fmt": real}, status="downloaded_not_pdf",
                kind=kind_of(c["label"] + " " + c["result_title"]),
                years=",".join(years(c["label"] + c["result_title"])), has_2026=int("2026" in c["label"] + c["result_title"]))
            continue
        got += 1
        h = hashlib.sha1(b).hexdigest()[:12]
        path = FILES / f"s16_{h}.pdf"
        FILES.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            path.write_bytes(b)
        text, pages = pdf_text(path)
        head = (c["label"] + " " + c["result_title"] + " " + text[:4000])
        add(**{**c, "fmt": "pdf"}, status="pdf_ok", pages=pages, chars=len(text),
            rel=max(rel(nm, text[:4000]), c["pre_rel"]), kind=kind_of(c["label"] + " " + text[:1500]),
            years=",".join(years(head)[-4:]), has_2026=int("2026" in head), saved=str(path.relative_to(ROOT)))
    if not rows:
        add(route="", query=" / ".join(qs), status="no_official_result")
    return rows


# ---------------------------------------------------------------- 요약
def summarize(targets_all):
    if not CAND_CSV.exists():
        return
    with open(CAND_CSV, encoding="utf-8-sig") as f:
        cands = list(csv.DictReader(f))
    by = defaultdict(list)
    for c in cands:
        by[c["plcyNo"]].append(c)
    info = {t["plcyNo"]: t for t in targets_all}
    out = []
    for no, cs in by.items():
        t = info.get(no, {})
        pdfs = [c for c in cs if c["status"] == "pdf_ok" and float(c["rel"] or 0) >= REL]
        core = [c for c in pdfs if c["kind"] in CORE and c["has_2026"] == "1"]
        hwp = [c for c in cs if c["fmt"] == "hwp" and float(c["pre_rel"] or 0) >= REL]
        hwpx = [c for c in cs if c["fmt"] == "hwpx" and float(c["pre_rel"] or 0) >= REL]
        img = [c for c in cs if c["fmt"] == "image" and float(c["pre_rel"] or 0) >= REL]
        pages = [c for c in cs if c["status"] == "page_ok" and float(c["rel"] or 0) >= REL]
        if core:
            res, best = "핵심PDF후보(2026)", max(core, key=lambda c: float(c["rel"]))
        elif pdfs:
            res, best = "PDF(핵심아님·연도미확인)", max(pdfs, key=lambda c: float(c["rel"]))
        elif hwp or hwpx:
            res, best = "HWP/HWPX만", (hwp + hwpx)[0]
        elif img:
            res, best = "이미지만", img[0]
        elif pages:
            res, best = "HTML만", max(pages, key=lambda c: float(c["rel"]))
        else:
            res, best = "못찾음", None
        b = best or {}
        out.append({"plcyNo": no, "plcyNm": cs[0]["plcyNm"], "lclsf": (t.get("lclsfNm") or "").split(",")[0],
                    "result": res, "best_title": (b.get("label") or b.get("result_title") or "")[:100],
                    "best_kind": b.get("kind", ""), "best_years": b.get("years", ""), "best_rel": b.get("rel") or b.get("pre_rel", ""),
                    "best_url": b.get("url", ""), "best_file": b.get("saved", ""), "n_pdf": len(pdfs),
                    "n_hwp": len(hwp), "n_hwpx": len(hwpx), "n_image": len(img), "n_html_pages": len(pages),
                    "hwp_titles": " | ".join((c["label"] or c["result_title"])[:50] for c in (hwp + hwpx)[:3]),
                    "html_urls": " | ".join(c["url"] for c in pages[:2])})
    with open(SUM_CSV, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=SUM_FIELDS)
        w.writeheader()
        w.writerows(out)
    print(f"\n요약 {len(out)}개 정책 → {SUM_CSV.relative_to(ROOT)}")
    for k, v in Counter(r["result"] for r in out).most_common():
        print(f"  {k}: {v}")


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description="대상 정책의 최신 핵심 문서 후보 찾기 + 형식 기록")
    ap.add_argument("--limit", type=int, default=0, help="이번 실행에서 처리할 정책 수 (0=전부)")
    ap.add_argument("--summary", action="store_true", help="검색 없이 요약만 다시 만들기")
    ap.add_argument("--targets", default="", help="대상 CSV(active_targets.csv와 같은 열). 주면 요약은 s16_policy_summary_<파일명>.csv로 따로 저장")
    args = ap.parse_args()

    global SUM_CSV
    tcsv = Path(args.targets) if args.targets else None
    if tcsv:
        SUM_CSV = OUT / f"s16_policy_summary_{tcsv.stem}.csv"
    targets, pol = load_targets(targets_csv=tcsv)
    with open(tcsv or DATA / "02_targets" / "active_targets.csv", encoding="utf-8-sig") as f:
        targets_all = list(csv.DictReader(f))
    if args.summary:
        summarize(targets_all)
        return
    done = set()
    if CAND_CSV.exists():
        with open(CAND_CSV, encoding="utf-8-sig") as f:
            done = {r["plcyNo"] for r in csv.DictReader(f)}
    todo = [t for t in targets if t["plcyNo"] not in done]
    if args.limit:
        todo = todo[: args.limit]
    print(f"대상 {len(targets)}개 (시범 조사분 제외) / 이미 처리 {len(done)} / 이번 {len(todo)}")

    naver, web = Naver(load_env()), Web()
    new = not CAND_CSV.exists()
    OUT.mkdir(parents=True, exist_ok=True)
    with open(CAND_CSV, "a", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=CAND_FIELDS, extrasaction="ignore")
        if new:
            w.writeheader()
        for i, t in enumerate(todo, 1):
            t0 = time.time()
            rows = survey(t, pol.get(t["plcyNo"], {}), naver, web)
            w.writerows(rows)
            f.flush()
            st = Counter(r["status"] for r in rows)
            print(f"[{i}/{len(todo)}] {t['plcyNm'][:30]} — pdf {st.get('pdf_ok', 0)}, page {st.get('page_ok', 0)}, "
                  f"listed {st.get('listed', 0)} ({time.time() - t0:.0f}s, API {naver.calls})", flush=True)
    summarize(targets_all)


if __name__ == "__main__":
    main()
