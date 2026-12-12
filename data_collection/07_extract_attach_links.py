"""3단계-1 첨부 링크 추출 — 저장된 HTML에서 받을 첨부 URL 목록(큐)을 만든다. 네트워크 요청 없음.

입력: data/collection/archive/s1_link_survey/link_classified.csv  (06 출력. 정책전용 페이지 + 첨부 후보가 있는 행만 사용)
      data/collection/archive/s1_link_survey/link_survey.csv      (05 출력. 리다이렉트 후 최종 주소 = 상대경로의 기준)
      data/collection/archive/s1_link_survey/html/<html_id>.html
출력: data/collection/archive/s2_attachments/attach_queue.csv     첨부 1행. 같은 URL은 한 번만(여러 정책이 공유하면 plcyNos에 모두 기록)

URL 확보 방식(method)
  href     : <a href="...">  일반 주소
  js_url   : onclick/javascript: 안의 문자열에서 다운로드 주소를 꺼냄 (예: f_down('./down.do?...'))
  js_func  : 사이트 고유 함수(fn_fileDownload('710471','3') 등) → 주소를 만들 수 없어 받지 않음(기록만)
review=1  : 한 페이지에서 첨부 후보가 REVIEW_MAX개를 넘음 → 게시판 목록을 잡았을 가능성. 08은 기본으로 건너뜀

실행 (프로젝트 루트, venv 켠 상태):
  python data_collection/07_extract_attach_links.py
  python data_collection/07_extract_attach_links.py --selftest   # 판정 규칙 확인용
"""
import argparse
import csv
import hashlib
import importlib
import json
import re
import sys
from collections import Counter, defaultdict
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from common import DATA

# 첨부 판정 규칙은 05와 같은 것을 쓴다 (한 곳에서만 관리)
_s = importlib.import_module("05_survey_links")
EXT_RE, FILE_HINT, PREVIEW = _s.EXT_RE, _s.FILE_HINT, _s.PREVIEW

REVIEW_MAX = 10
NOISE = re.compile(r"(qr|excel|엑셀|목록\s*다운|일괄|전체\s*다운|downloadall)", re.I)  # 파일이 아닌 다운로드 기능
NOT_FILE = re.compile(r"profileid", re.I)   # FILE_HINT의 'fileid='가 ProfileId=에도 걸리는 것을 막음
ANCESTOR_DEPTH, ANCESTOR_MAX_TEXT = 4, 300  # 파일명을 찾을 조상 범위. 너무 넓으면 다른 첨부의 이름을 가져옴
QUOTED = re.compile(r"""['"]([^'"]+)['"]""")
SPLIT = re.compile(r"[;|, ]+")

IN_CLASSIFIED = DATA / "archive" / "s1_link_survey" / "link_classified.csv"
IN_SURVEY = DATA / "archive" / "s1_link_survey" / "link_survey.csv"
IN_POLICIES = DATA / "01_api" / "policies_scoped.jsonl"
HTML_DIR = DATA / "archive" / "s1_link_survey" / "html"
OUT_CSV = DATA / "archive" / "s2_attachments" / "attach_queue.csv"
FIELDS = ["att_id", "method", "url", "js_call", "ext_hint", "name_hint", "domain", "page_url",
          "plcyNos", "n_policies", "review"]


def resolve(href, onclick, base):
    """(method, url, js_call). 받을 수 없으면 url=''."""
    h = (href or "").strip()
    if h and not h.lower().startswith(("javascript", "#")):
        return "href", urljoin(base, h), ""
    js = f"{h} {onclick or ''}".strip()
    if not js or js.lower() in ("#", "javascript:;", "javascript:void(0)", "javascript:void(0);"):
        return "", "", ""
    for q in QUOTED.findall(js):
        if "/" in q and (FILE_HINT.search(q) or EXT_RE.search(q) or ".do" in q):
            return "js_url", urljoin(base, q), js[:150]
    return "js_func", "", js[:150]


def name_and_ext(el, label):
    """파일명 힌트와 확장자. 라벨 → title → 가까운 조상(4단계, 300자 이하) 글자 순으로 찾는다."""
    for t in (label, el.get("title") or "", el.get("href") or ""):
        m = EXT_RE.search(t)
        if m:
            return t.strip()[:100], m.group(1).lower()
    p = el
    for _ in range(ANCESTOR_DEPTH):
        p = p.parent
        if p is None:
            break
        txt = p.get_text(" ", strip=True)
        if len(txt) > ANCESTOR_MAX_TEXT:
            break
        m = EXT_RE.search(txt)
        if m:
            start = max(0, txt.rfind(" ", 0, max(0, m.start() - 60)))
            return txt[start:m.end()].strip()[:100], m.group(1).lower()
    return label[:100], "unknown"


def extract(html, base):
    """페이지 1개 → 첨부 후보 [dict]. 판정 규칙은 05.analyze와 같고, 잡음·라벨 전용 요소를 더 거른다."""
    soup = BeautifulSoup(html, "html.parser")
    out, seen = [], set()
    for el in soup.find_all(["a", "button", "area", "input"]):
        href, oc = el.get("href") or "", el.get("onclick") or ""
        label = el.get_text(" ", strip=True)[:80] or el.get("title") or el.get("alt") or el.get("value") or ""
        if not (EXT_RE.search(href) or FILE_HINT.search(href) or FILE_HINT.search(oc) or EXT_RE.search(label)):
            continue
        if PREVIEW.search(href) or PREVIEW.search(oc) or PREVIEW.search(label):
            continue
        if NOISE.search(label) or NOISE.search(oc) or NOISE.search(href) or NOT_FILE.search(href):
            continue
        method, url, js = resolve(href, oc, base)
        if not method:                       # href·onclick 없는 파일명 글자(라벨) → 옆의 다운로드 버튼이 따로 있음
            continue
        key = url or js
        if key in seen:
            continue
        seen.add(key)
        name, ext = name_and_ext(el, label)
        out.append({"method": method, "url": url, "js_call": js, "name_hint": name, "ext_hint": ext})
    return out


def load_base():
    with open(IN_SURVEY, encoding="utf-8") as f:
        return {r["url_id"]: (r["final_url"] or r["url"]) for r in csv.DictReader(f)}


def main():
    ap = argparse.ArgumentParser(description="3단계-1 첨부 링크 추출")
    ap.add_argument("--selftest", action="store_true")
    if ap.parse_args().selftest:
        return selftest()

    scope = {}
    with open(IN_POLICIES, encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            scope[d["plcyNo"]] = d.get("scope", "")
    base_of = load_base()
    with open(IN_CLASSIFIED, encoding="utf-8-sig") as f:
        pages = [r for r in csv.DictReader(f)
                 if r["page_type"] == "정책전용" and int(r["attach_n"] or 0) > 0]

    q = {}                                  # key → row
    pol_of = defaultdict(set)
    n_review_pages = 0
    for r in pages:
        plcy = [p for p in SPLIT.split(r["matched_plcyNos"]) if p in scope]
        if not plcy:
            continue
        base = base_of.get(r["url_id"], r["url"])
        html = (HTML_DIR / f"{r['html_id']}.html").read_text(encoding="utf-8", errors="ignore")
        cands = extract(html, base)
        review = int(len(cands) > REVIEW_MAX)
        n_review_pages += review
        for c in cands:
            key = c["url"] or f"{r['domain']}|{c['js_call']}"
            if key not in q:
                q[key] = {**c, "att_id": hashlib.sha1(key.encode()).hexdigest()[:12],
                          "domain": urlparse(c["url"]).netloc.lower() if c["url"] else r["domain"],
                          "page_url": base, "review": review}
            else:
                q[key]["review"] = min(q[key]["review"], review)   # 정상 페이지에서도 나왔으면 정상
            pol_of[key].update(plcy)

    rows = []
    for key, row in q.items():
        row["plcyNos"] = "|".join(sorted(pol_of[key]))
        row["n_policies"] = len(pol_of[key])
        rows.append(row)
    rows.sort(key=lambda x: (x["review"], x["method"], x["domain"]))
    with open(OUT_CSV, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)

    # ── 요약 ──
    print(f"입력 페이지 {len(pages)}개 (review 표시 {n_review_pages}개) → 첨부 {len(rows)}개")
    print("method:", dict(Counter(r["method"] for r in rows)))
    ok = [r for r in rows if r["url"] and not r["review"]]
    print(f"받을 대상(url 있음, review 제외) {len(ok)}개  ext_hint:", dict(Counter(r["ext_hint"] for r in ok).most_common()))
    print(f"공유 첨부(정책 2개 이상) {sum(r['n_policies'] > 1 for r in ok)}개")

    def pols(rs, f=lambda r: True):
        return {p for r in rs if f(r) for p in r["plcyNos"].split("|")}
    allp = pols(rows)
    for title, s in [("첨부 후보 있음(전체)", allp),
                     ("받을 대상 있음", pols(ok)),
                     ("  그중 pdf 힌트", pols(ok, lambda r: r["ext_hint"] == "pdf")),
                     ("  pdf/unknown/zip 힌트", pols(ok, lambda r: r["ext_hint"] in ("pdf", "unknown", "zip")))]:
        c = Counter(scope[p] for p in s)
        print(f"정책 · {title:<22} {len(s):>3}  " + ", ".join(f"{k} {v}" for k, v in sorted(c.items())))
    lost = allp - pols(ok)
    if lost:
        print(f"받을 대상이 없어진 정책 {len(lost)}개 (js_func·review만 있음)")
    jf = Counter(r["domain"] for r in rows if r["method"] == "js_func")
    if jf:
        print("js_func(받지 못함) 도메인:", dict(jf.most_common()))
    print(f"저장: {OUT_CSV.relative_to(DATA.parent)}")


def selftest():
    base = "https://ex.go.kr/board/view.do?id=1"
    html = """<div>
    <a href="/files/a.pdf">공고문.pdf</a>
    <a href="#" onclick="f_down('./down.do?file_seq=1');">(공고문) 모집.pdf</a>
    <a href="javascript:;" onclick="fn_fileDownload('710471','3'); return false;">신청서.hwp</a>
    <a href="javascript:void(0)" onclick="qrDownload(this);">QR코드저장</a>
    <a href="#" onclick="fnPdfView('x')">바로보기</a>
    <li><a class="file_bg" title="계획서.pdf">계획서.pdf</a>
        <div><ul><li><a href="/afile/fileDownload/XYZ"><span>다운로드</span></a></li></ul></div></li>
    <a href="/files/a.pdf">중복</a>
    <a href="/profile?ProfileId=3">프로필</a>
    </div>""" + "<p>" + "긴 본문 " * 60 + "</p>"
    got = {(c["method"], c["url"], c["ext_hint"]) for c in extract(html, base)}
    want = {("href", "https://ex.go.kr/files/a.pdf", "pdf"),
            ("js_url", "https://ex.go.kr/board/down.do?file_seq=1", "pdf"),
            ("js_func", "", "hwp"),
            ("href", "https://ex.go.kr/afile/fileDownload/XYZ", "pdf")}
    ok = got == want
    print("selftest", "통과" if ok else "실패")
    if not ok:
        print("  빠짐:", want - got, "\n  초과:", got - want)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
