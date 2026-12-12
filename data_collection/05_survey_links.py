"""2단계 링크 조사 — 정책 링크가 실제로 무엇을 돌려주는지 분류한다.
네트워크 요청은 이 파일에서만 한다. 원문 다운로드는 하지 않고 첨부 '후보'만 센다.

입력: data/collection/01_api/policies_scoped.jsonl
출력: data/collection/archive/s1_link_survey/link_survey.csv     URL 1행. 한 줄씩 바로 기록하므로 끊겨도 다시 실행하면 이어받는다.
      data/collection/archive/s1_link_survey/html/<url_id>.html  HTML 원문 (화면에는 출력하지 않음)

실행 예 (프로젝트 루트에서, venv 켠 상태):
  python data_collection/05_survey_links.py --limit 30          # 시범 실행
  python data_collection/05_survey_links.py                     # 전체 실행(이어받기)
  python data_collection/05_survey_links.py --detail-probe 20   # 온통청년 상세 페이지 탐침
요약은 06_summarize_survey.py 로 본다.
"""
import argparse
import csv
import hashlib
import json
import re
import time
from collections import Counter, defaultdict
from urllib import robotparser
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from common import DATA

# ── 설정 ──────────────────────────────────────────────
UA = "youth-policy-rag-survey/0.1 (portfolio research)"
TIMEOUT = 15          # 초
GAP = 1.5             # 같은 도메인 요청 간격(초)
MIN_TEXT = 200        # 본문 텍스트가 이보다 짧으면 js_needed (휴리스틱 → 표본 검증 대상)
MAX_BYTES = 5_000_000 # HTML 최대 읽기 크기
# 상세 페이지 주소 패턴: 데이터의 refUrl 값에서 확인함 (.../ythPlcyDetail/<plcyNo>?isNew=N)
DETAIL_URL = "https://www.youthcenter.go.kr/youthPolicy/ythPlcyTotalSearch/ythPlcyDetail/{}"

LINK_FIELDS = ("aplyUrlAddr", "refUrlAddr1", "refUrlAddr2")
EXT_RE = re.compile(r"\.(pdf|hwpx|hwp|docx|doc|xlsx|xls|zip)(?=$|[?#&\"' )\]])", re.I)
# 다운로드 링크 패턴. 'fileid=' 처럼 '='까지 요구해 ProfileId 같은 오탐을 막는다.
FILE_HINT = re.compile(r"(filedown|file_down|downfile|download|atchfileid|atch_file|fileid=|file_id=|"
                       r"getfile|attachfile|filesn=|fileno=)", re.I)
PREVIEW = re.compile(r"(preview|viewer|docview|미리보기|바로보기|뷰어)", re.I)  # 같은 파일의 보기 링크는 제외
LOGIN_HINT = re.compile(r"(login|signin|/sso|member/log|/auth/)", re.I)
FILE_CT = ("application/pdf", "application/x-hwp", "application/haansoft", "application/vnd.hancom",
           "application/octet-stream", "application/msword", "application/vnd.openxmlformats",
           "application/vnd.ms-excel", "application/zip", "application/x-zip")
CT_EXT = {"pdf": "pdf", "hwp": "hwp", "hancom": "hwp", "haansoft": "hwp", "msword": "doc",
          "wordprocessingml": "docx", "spreadsheetml": "xlsx", "ms-excel": "xls", "zip": "zip"}
# js_needed 원인 단서
REFRESH_RE = re.compile(r"<meta[^>]+http-equiv=[\"']?refresh[^>]*?url=\s*[\"']?([^\"'>\s]+)", re.I)
JSLOC_RE = re.compile(r"location(?:\.href)?\s*=\s*[\"']([^\"']+)[\"']|location\.replace\(\s*[\"']([^\"']+)[\"']", re.I)
FRAME_RE = re.compile(r"<i?frame[^>]+src=[\"']([^\"']+)[\"']", re.I)
SPA_RE = re.compile(r"id=[\"'](root|app|__next|__nuxt)[\"']", re.I)
# 정책명 관련도 계산에서 뺄 흔한 단어
STOP = {"청년", "청년들", "지원", "지원사업", "사업", "서울", "서울시", "서울특별시", "정책", "운영",
        "모집", "프로그램", "안내", "2024", "2025", "2026", "년도"}

OUT_CSV = DATA / "archive" / "s1_link_survey" / "link_survey.csv"
HTML_DIR = DATA / "archive" / "s1_link_survey" / "html"
FIELDS = ["url_id", "source", "url", "domain", "is_root", "scopes", "policy_count", "plcyNos",
          "status", "js_hint", "http", "redirect", "final_url", "html_id", "content_type", "text_len",
          "name_match", "attach_n", "attach_ext", "attach_sample", "elapsed_s", "error"]
# status: ok / js_needed / file_direct / login_redirect / forbidden / not_found / http_error /
#         other_type / timeout / ssl_error / conn_error / robots_blocked / invalid_url / error
# js_hint (js_needed일 때): meta_refresh / js_redirect / iframe / spa / unknown
#   meta_refresh·js_redirect·iframe은 대상 주소를 한 번 따라가 다시 판정한다(redirect 열에 기록).
# html_id: 분석에 쓴 HTML 파일(data/html/<html_id>.html). 리다이렉트를 따라갔으면 따라간 페이지의 파일.
# name_match: 연결된 정책명의 핵심 단어가 본문에 나온 비율(정책별 최댓값). 정책 전용 페이지인지 가늠한다.


def normalize(u):
    """스킴 없는 URL에 http://를 붙인다. URL로 볼 수 없으면 'INVALID:' 접두어."""
    u = (u or "").strip()
    if not u:
        return None
    if u.startswith("//"):
        u = "https:" + u
    if not re.match(r"^https?://", u, re.I):
        u = "http://" + u
    host = urlparse(u).netloc
    return u if re.match(r"^[\w.-]+\.[a-z]{2,}(:\d+)?$", host, re.I) else "INVALID:" + u


def new_info():
    return {"plcy": set(), "scope": set(), "names": set()}


def collect_links():
    """정책 링크를 URL 단위로 모은다."""
    links = defaultdict(new_info)
    for line in open(DATA / "01_api" / "policies_scoped.jsonl", encoding="utf-8"):
        r = json.loads(line)
        for f in LINK_FIELDS:
            u = normalize(r.get(f))
            if u:
                links[u]["plcy"].add(r["plcyNo"])
                links[u]["scope"].add(r["scope"])
                links[u]["names"].add(r.get("plcyNm", ""))
    return links


def detail_targets(n):
    """상세 페이지 탐침 대상: scope별로 고르게, plcyNo 순서에서 등간격으로 n건."""
    by_scope = defaultdict(list)
    for line in open(DATA / "01_api" / "policies_scoped.jsonl", encoding="utf-8"):
        r = json.loads(line)
        by_scope[r["scope"]].append((r["plcyNo"], r.get("plcyNm", "")))
    scopes = sorted(by_scope)
    links = {}
    for i, s in enumerate(scopes):
        k = n // len(scopes) + (1 if i < n % len(scopes) else 0)
        items = sorted(by_scope[s])
        for j in range(min(k, len(items))):
            pid, name = items[j * len(items) // k]
            links[DETAIL_URL.format(pid)] = {"plcy": {pid}, "scope": {s}, "names": {name}}
    return links


def round_robin(urls):
    """도메인을 번갈아 배치해 같은 도메인 대기 시간을 줄인다."""
    groups = defaultdict(list)
    for u in urls:
        groups[urlparse(u).netloc.lower()].append(u)
    order, queues = [], [groups[d] for d in sorted(groups, key=lambda d: -len(groups[d]))]
    while any(queues):
        for q in queues:
            if q:
                order.append(q.pop(0))
    return order


def name_tokens(name):
    toks = [t for t in re.findall(r"[가-힣A-Za-z0-9]{2,}", name)]
    core = [t for t in toks if t not in STOP]
    return core or toks


def name_match(names, text):
    """정책명 핵심 단어가 본문(공백 제거)에 나온 비율. 정책이 여럿이면 최댓값."""
    flat = re.sub(r"\s+", "", text)
    best = 0.0
    for n in names:
        toks = name_tokens(n)
        if toks:
            best = max(best, sum(t in flat for t in toks) / len(toks))
    return round(best, 2)


class Surveyor:
    def __init__(self):
        self.s = requests.Session()
        self.s.headers.update({"User-Agent": UA, "Accept-Language": "ko-KR,ko;q=0.9"})
        self.last = {}
        self.robots = {}

    def wait(self, dom):
        t = self.last.get(dom)
        if t is not None:
            d = GAP - (time.time() - t)
            if d > 0:
                time.sleep(d)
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
                    rp.disallow_all = True          # 표준 라이브러리 read()와 같은 처리
                    rp.modified()
                else:                               # 200은 내용대로, 404 등은 전체 허용
                    rp.parse(r.text.splitlines() if r.status_code == 200 else [])
            except Exception:
                rp.parse([])                        # robots.txt에 닿지 못하면 허용으로 본다
            self.robots[base] = rp
        return self.robots[base].can_fetch(UA, url)

    def probe(self, url, names):
        row = {"js_hint": "", "http": "", "redirect": "", "final_url": "", "html_id": "", "content_type": "",
               "text_len": "", "name_match": "", "attach_n": "", "attach_ext": "", "attach_sample": "", "error": ""}
        if url.startswith("INVALID:"):
            return {**row, "status": "invalid_url", "elapsed_s": 0}
        if not self.allowed(url):
            return {**row, "status": "robots_blocked", "elapsed_s": 0}
        t0 = time.time()
        row.update(self.fetch(url, names, hops=1))
        row["elapsed_s"] = round(time.time() - t0, 2)
        return row

    def fetch(self, url, names, hops):
        """GET 한 번 + 판정. 예외는 상태로 바꿔 돌려준다."""
        self.wait(urlparse(url).netloc.lower())
        try:
            r = self.s.get(url, timeout=TIMEOUT, allow_redirects=True, stream=True)
            try:
                return self.classify(url, r, names, hops)
            finally:
                r.close()
        except requests.exceptions.SSLError as e:
            return {"status": "ssl_error", "error": str(e)[:150]}
        except requests.exceptions.Timeout:
            return {"status": "timeout"}
        except requests.exceptions.ConnectionError as e:
            return {"status": "conn_error", "error": str(e)[:150]}
        except Exception as e:
            return {"status": "error", "error": f"{type(e).__name__}: {str(e)[:150]}"}

    def classify(self, url, r, names, hops):
        ct = r.headers.get("Content-Type", "").split(";")[0].strip().lower()
        cd = r.headers.get("Content-Disposition", "").lower()
        final = r.url
        a, b = urlparse(url).netloc.lower(), urlparse(final).netloc.lower()
        redirect = "" if final.rstrip("/") == url.rstrip("/") else (
            "cross_domain" if a.removeprefix("www.") != b.removeprefix("www.") else "same_domain")
        out = {"http": r.status_code, "redirect": redirect, "final_url": final if redirect else "",
               "content_type": ct}
        code = r.status_code
        if code in (404, 410):
            return {**out, "status": "not_found"}
        if code in (401, 403):
            return {**out, "status": "forbidden"}
        if code >= 400:
            return {**out, "status": "http_error"}
        if ct.startswith(FILE_CT) or "attachment" in cd or EXT_RE.search(urlparse(final).path):
            m = EXT_RE.search(cd) or EXT_RE.search(urlparse(final).path)
            ext = m.group(1).lower() if m else next((e for k, e in CT_EXT.items() if k in ct), "unknown")
            return {**out, "status": "file_direct", "attach_n": 1, "attach_ext": ext}
        if LOGIN_HINT.search(final) and not LOGIN_HINT.search(url):
            return {**out, "status": "login_redirect"}
        if ct and "html" not in ct and "xml" not in ct:
            return {**out, "status": "other_type"}
        raw = r.raw.read(MAX_BYTES, decode_content=True)
        enc = r.encoding if r.encoding and r.encoding.lower() != "iso-8859-1" else None
        html = raw.decode(enc, errors="replace") if enc else _decode(raw)
        HTML_DIR.mkdir(parents=True, exist_ok=True)
        (HTML_DIR / f"{uid(url)}.html").write_text(html, encoding="utf-8")
        out["html_id"] = uid(url)
        text, cands = analyze(html)
        if len(text) < MIN_TEXT:
            hint, target = js_hint(html)
            if target and hops > 0:
                nxt = urljoin(final, target)
                if nxt.startswith("http") and nxt.rstrip("/") != final.rstrip("/"):
                    if not self.allowed(nxt):
                        return {**out, "status": "robots_blocked", "js_hint": hint, "redirect": hint, "final_url": nxt}
                    res = self.fetch(nxt, names, hops - 1)
                    return {**res, "js_hint": hint, "redirect": hint,
                            "final_url": res.get("final_url") or nxt}
            return {**out, "status": "js_needed", "js_hint": hint, "text_len": len(text)}
        ext = Counter(e for _, e in cands)
        return {**out, "status": "ok", "text_len": len(text), "name_match": name_match(names, text),
                "attach_n": len(cands), "attach_ext": "|".join(f"{k}:{v}" for k, v in ext.most_common()),
                "attach_sample": " || ".join(c for c, _ in cands[:2])}


def js_hint(html):
    """본문이 비었을 때 원인 추정: (종류, 따라갈 주소)."""
    m = REFRESH_RE.search(html)
    if m:
        return "meta_refresh", m.group(1)
    m = JSLOC_RE.search(html)
    if m:
        return "js_redirect", m.group(1) or m.group(2)
    m = FRAME_RE.search(html)
    if m:
        return "iframe", m.group(1)
    if SPA_RE.search(html):
        return "spa", ""
    return "unknown", ""


def _decode(raw):
    """헤더에 문자셋이 없을 때: meta charset → utf-8 → cp949 순으로 시도."""
    m = re.search(rb'charset=["\']?([\w-]+)', raw[:4000], re.I)
    for enc in ([m.group(1).decode()] if m else []) + ["utf-8", "cp949"]:
        try:
            return raw.decode(enc)
        except (LookupError, UnicodeDecodeError):
            continue
    return raw.decode("utf-8", errors="replace")


def analyze(html):
    """(본문 텍스트, 첨부 후보 [(근거 문자열, 확장자)]) 반환."""
    soup = BeautifulSoup(html, "html.parser")
    cands, seen = [], set()
    for el in soup.find_all(["a", "button", "area", "input"]):
        href = el.get("href") or ""
        oc = el.get("onclick") or ""
        label = el.get_text(" ", strip=True)[:80] or el.get("title") or el.get("alt") or el.get("value") or ""
        if not (EXT_RE.search(href) or FILE_HINT.search(href) or FILE_HINT.search(oc) or EXT_RE.search(label)):
            continue
        if PREVIEW.search(href) or PREVIEW.search(oc) or PREVIEW.search(label):
            continue
        key = (href or oc)[:200]
        if not key or key in seen:
            continue
        seen.add(key)
        m = EXT_RE.search(href) or EXT_RE.search(label) or EXT_RE.search(el.get("title") or "")
        if not m and el.parent is not None:   # 라벨이 '다운로드'뿐이면 같은 칸의 파일명에서 찾는다
            m = EXT_RE.search(el.parent.get_text(" ", strip=True)[:200])
        cands.append((f"{label[:40]} <{key[:100]}>", m.group(1).lower() if m else "unknown"))
    for t in soup(["script", "style", "noscript", "template"]):
        t.decompose()
    return soup.get_text(" ", strip=True), cands


def uid(url):
    return hashlib.sha1(url.encode("utf-8")).hexdigest()[:12]


def main():
    ap = argparse.ArgumentParser(description="2단계 링크 조사")
    ap.add_argument("--limit", type=int, default=0, help="이번 실행에서 새로 조사할 URL 수 (0=전부)")
    ap.add_argument("--detail-probe", type=int, default=0, metavar="N",
                    help="정책 링크 대신 온통청년 상세 페이지 N건만 탐침")
    args = ap.parse_args()

    source = "detail_probe" if args.detail_probe else "policy_link"
    links = detail_targets(args.detail_probe) if args.detail_probe else collect_links()

    done = set()
    if OUT_CSV.exists():
        with open(OUT_CSV, encoding="utf-8") as f:
            done = {row["url"] for row in csv.DictReader(f)}
    remain = [u for u in links if u not in done]
    todo = round_robin(remain)
    if args.limit:
        todo = todo[: args.limit]
    print(f"[{source}] 전체 {len(links)}개 / 이미 조사 {len(links) - len(remain)}개 / 이번 {len(todo)}개")

    new_file = not OUT_CSV.exists()
    sv, cnt = Surveyor(), Counter()
    with open(OUT_CSV, "a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new_file:
            w.writeheader()
        for i, u in enumerate(todo, 1):
            info = links[u]
            p = urlparse(u.removeprefix("INVALID:"))
            row = {"url_id": uid(u), "source": source, "url": u, "domain": p.netloc.lower(),
                   "is_root": int(p.path in ("", "/") and not p.query),
                   "scopes": "|".join(sorted(info["scope"])), "policy_count": len(info["plcy"]),
                   "plcyNos": "|".join(sorted(info["plcy"])), **sv.probe(u, info["names"])}
            w.writerow(row)
            f.flush()
            cnt[row["status"]] += 1
            if i % 25 == 0 or i == len(todo):
                print(f"  {i}/{len(todo)}  " + ", ".join(f"{k} {v}" for k, v in cnt.most_common()))
    print(f"저장: {OUT_CSV.relative_to(DATA.parent)}  → 요약: python data_collection/06_summarize_survey.py")


if __name__ == "__main__":
    main()
