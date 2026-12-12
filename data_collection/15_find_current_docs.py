"""현행(2026) 문서가 없는 시행 중 정책을 대상으로 최신 공고·안내 PDF를 다시 찾는다.

배경 (2026-11-30 새 수집 기준): 정책마다 현행 문서가 반드시 있어야 하고, 없으면 그 정책은 제외한다.
11번은 '정책명 pdf' 위주로 찾아서 지난 연도 문서가 많이 걸렸다. 15번은 검색어를 올해 공고·안내에 맞춘다.

대상: data/collection/02_targets/active_targets.csv(시행 중 144건) 중 data/collection/archive/s6_old_corpus/accepted_docs.csv에 doc_period='현행' 문서가 없는 정책
      - 신청기간(aplyYmd)의 끝이 오늘보다 앞이면 마감으로 보고 건너뜀(skip_closed)
      - review_overrides.csv에서 '정책 자체가 …아님'으로 뺀 정책은 건너뜀(skip_policy_excluded)
      - 링크·라벨에 pdf가 아닌 확장자(hwp 등)가 보이면 받지 않음(skip_not_pdf)
      - 처리 순서: 교육·직업훈련 → 주거 → 금융·복지·문화 → 일자리 → 그 밖 (부족한 카테고리 먼저)
검색어 3개: '2026 {정책명} 공고' / '2026 {정책명} 모집 안내' / '{정책명} {운영기관} 2026'
      (서울시·자치구 정책인데 정책명에 '서울'이 없으면 '서울'을 붙임 — 11번과 같음)
흐름·규칙: 11번과 같다 (공공 도메인만, 페이지는 첨부 링크 추출, 받기 전 관련도 0이면 안 받음,
      robots.txt 준수, 같은 도메인 1.5초, 로그인 미진입, LLM 호출 없음)
      - 11번과 다른 점: 받기 전 정렬에서 제목·URL에 '2026'이 있으면 앞으로 / 문서 연도(doc_year) 기록
      - 이미 받은 적 있는 URL(같은 att_id 파일이 full·pilot·current에 있음)은 다시 받지 않고 seen_before로 기록
판정: 이 스크립트는 후보를 모으기만 한다. 채택 여부(현행·내용 2개 이상·정책당 3개)는 결과를 보고 클로드가 판정

입력: data/collection/02_targets/active_targets.csv, data/collection/archive/s6_old_corpus/accepted_docs.csv, data/collection/archive/s1_link_survey/link_classified.csv, .env(NAVER_CLIENT_ID, NAVER_CLIENT_SECRET)
출력: data/collection/archive/s5_search_current/naver/   검색 응답 캐시
      data/collection/archive/s5_search_current/files/   받은 파일
      data/collection/archive/s5_search_current/candidates.csv  후보 1행 (중단 후 다시 실행하면 끝난 정책은 건너뜀)

실행 (프로젝트 루트, venv 켠 상태):
  python data_collection/15_find_current_docs.py --limit 3   # 먼저 3건
  python data_collection/15_find_current_docs.py             # 전체 (이어서 가능)
※ 2026-12-12 정리 때 archive 안의 naver/ 캐시 폴더를 지웠다. 다시 실행하면 검색 API를 다시 호출한다(16번만 data/collection/cache/naver/ 사용).
"""
import argparse
import csv
import hashlib
import importlib
import re
from collections import Counter
from datetime import date
from pathlib import Path
from urllib.parse import unquote, urlparse

import common

m11 = importlib.import_module("11_find_pdf_pilot")
_s, _d, _c = m11._s, m11._d, m11._c

CAT_ORDER = ["교육･직업훈련", "주거", "금융･복지･문화", "일자리"]
FIELDS = ["plcyNo", "plcyNm", "category", "route", "query", "rank", "result_title", "page_url", "url", "att_id",
          "pre_rel", "status", "real_type", "pdf_state", "pages", "chars", "rel", "doc_type", "doc_year",
          "filename", "saved", "error"]


def queries(row, oper):
    name = re.sub(r"\s+", " ", row["plcyNm"]).strip()
    if row.get("scope", "").startswith("seoul") and "서울" not in name:
        name = f"서울 {name}"
    name_wo_year = re.sub(r"^2026\s*", "", name)   # 정책명이 '2026 …'으로 시작하면 중복을 피함
    inst = m11.org_name(row, oper)
    return [f"2026 {name_wo_year} 공고", f"2026 {name_wo_year} 모집 안내",
            f"{name_wo_year} {inst} 2026" if inst and inst not in name else f"{name_wo_year} 2026 안내"]


def closed(row, today):
    m = re.search(r"~\s*(\d{8})", row.get("aplyYmd", ""))
    return bool(m) and m.group(1) < today


def main():
    ap = argparse.ArgumentParser(description="현행(2026) 문서가 없는 정책의 최신 공고·안내 PDF 찾기")
    ap.add_argument("--limit", type=int, default=0, help="이번에 처리할 정책 수 (0=전체)")
    a = ap.parse_args()
    D = common.DATA
    P = D / "archive" / "s5_search_current"
    _d.OUT_DIR = P / "files"
    _d.OUT_DIR.mkdir(parents=True, exist_ok=True)
    today = date.today().strftime("%Y%m%d")

    with open(D / "02_targets" / "active_targets.csv", encoding="utf-8-sig") as f:
        targets = list(csv.DictReader(f))
    with open(D / "archive" / "s6_old_corpus" / "accepted_docs.csv", encoding="utf-8-sig") as f:
        has_current = {r["plcyNo"] for r in csv.DictReader(f) if r["doc_period"] == "현행"}
    with open(D / "archive" / "s6_old_corpus" / "review_overrides.csv", encoding="utf-8-sig") as f:
        policy_out = {r["plcyNm"] for r in csv.DictReader(f) if r["사유"].startswith("정책 자체가")}
    cat = lambda t: t.get("lclsfNm", "").split(",")[0]
    todo_all = [t for t in targets if t["plcyNo"] not in has_current]
    todo_all.sort(key=lambda t: CAT_ORDER.index(cat(t)) if cat(t) in CAT_ORDER else len(CAT_ORDER))

    with open(D / "archive" / "s1_link_survey" / "link_classified.csv", encoding="utf-8-sig") as f:
        known = {r["domain"].lower() for r in csv.DictReader(f) if r["domain"]}
    known = {d for d in known if not m11.DENY.search(d)}

    def public(u):
        dom = urlparse(u).netloc.lower().split(":")[0]
        return not m11.DENY.search(dom) and (dom.endswith(m11.PUBLIC_SUFFIX) or dom in known)

    seen_dirs = [D / "archive" / "s4_search_full" / "files", D / "archive" / "s3_search_pilot" / "files", D / "archive" / "s2_attachments" / "docs" / "files", _d.OUT_DIR]

    def seen_before(att_id):
        for d in seen_dirs:
            hit = next(iter(d.glob(f"{att_id}.*")), None) if d.exists() else None
            if hit:
                return hit
        return None

    cand_csv = P / "candidates.csv"
    done = set()
    if cand_csv.exists():
        with open(cand_csv, encoding="utf-8-sig") as f:
            done = {r["plcyNo"] for r in csv.DictReader(f)}
    todo = [t for t in todo_all if t["plcyNo"] not in done]
    if a.limit:
        todo = todo[: a.limit]
    print(f"시행 중 {len(targets)}건 중 현행 문서 없음 {len(todo_all)}건 "
          f"({dict(Counter(cat(t) for t in todo_all))}) / 끝난 정책 {len(done)} / 이번 {len(todo)}건")

    oper = m11.load_oper(D)
    naver, sv, dl = m11.Naver(P / "naver", m11.API_URL), _s.Surveyor(), _d.Downloader()
    new = not cand_csv.exists()
    summary = Counter()
    with open(cand_csv, "a", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            w.writeheader()
        for i, t in enumerate(todo, 1):
            base = {"plcyNo": t["plcyNo"], "plcyNm": t["plcyNm"], "category": cat(t)}
            if t["plcyNm"] in policy_out:
                w.writerow({**base, "route": "-", "status": "skip_policy_excluded"})
                summary["정책 제외(건너뜀)"] += 1
                continue
            if closed(t, today):
                w.writerow({**base, "route": "-", "status": "skip_closed"})
                summary["마감(건너뜀)"] += 1
                print(f"  {i}/{len(todo)} {t['plcyNm'][:30]:30s} 신청 마감({t['aplyYmd']}) → 건너뜀")
                continue
            names = [t["plcyNm"]]
            hits, seen = [], set()
            for q in queries(t, oper):
                for rank, it in enumerate(naver.search(q), 1):
                    link = it.get("link", "")
                    if link and link not in seen:
                        seen.add(link)
                        hits.append((q, rank, m11.clean(it.get("title")), link))
            cands, pages, opened = [], 0, set()
            for q, rank, title, link in hits:
                if not public(link):
                    continue
                row = {**base, "query": q, "rank": rank, "result_title": title[:80]}
                if re.search(r"\.pdf$", urlparse(link).path, re.I):
                    cands.append({**row, "route": "direct", "page_url": "", "url": link, "_label": title})
                    continue
                if m11.INSTALL.search(link) or m11.INSTALL.search(title):
                    continue
                if _s.FILE_HINT.search(link):
                    cands.append({**row, "route": "file", "page_url": "", "url": link, "_label": title})
                    continue
                if pages >= m11.PAGES_PER_POLICY or m11.rel(names, title) < m11.REL:
                    continue
                pkey = m11.page_key(link)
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
                                "error": type(e).__name__[:60]})
                    continue
                atts = m11.page_attachments(html, r.url)
                if not atts:
                    w.writerow({**row, "route": "page", "page_url": link, "status": "no_attachment"})
                for u, label in atts:
                    cands.append({**row, "route": "page", "page_url": link, "url": u,
                                  "_label": f"{label} {title}"})
            for c in cands:
                c["pre_rel"] = m11.pre_rel(names, c)
            # 관련도 높은 순, 같으면 '2026'이 제목·라벨·URL에 있는 것 먼저
            cands.sort(key=lambda c: (-c["pre_rel"], "2026" not in f"{c.get('_label', '')} {unquote(c['url'])}"))
            got = Counter()
            for c in [c for c in cands if c["pre_rel"] == 0]:
                w.writerow({**{k: c.get(k, "") for k in FIELDS}, "status": "skip_rel0"})
            cands = [c for c in cands if c["pre_rel"] > 0]
            for c in cands[: m11.FILES_PER_POLICY]:
                att_id = hashlib.sha1(c["url"].encode()).hexdigest()[:12]
                label = c.pop("_label", "")
                ext = _s.EXT_RE.search(unquote(c["url"])) or _s.EXT_RE.search(label)
                if ext and ext.group(1).lower() != "pdf":
                    w.writerow({**{k: c.get(k, "") for k in FIELDS}, "att_id": att_id, "status": "skip_not_pdf"})
                    continue
                prev = seen_before(att_id)
                if prev:
                    w.writerow({**{k: c.get(k, "") for k in FIELDS}, "att_id": att_id, "status": "seen_before",
                                "saved": str(prev.relative_to(D)).replace("\\", "/")})
                    got["seen_before"] += 1
                    continue
                res = dl.get({"url": c["url"], "page_url": c["page_url"] or c["url"],
                              "name_hint": label or Path(urlparse(c["url"]).path).name, "att_id": att_id})
                out = {**c, "att_id": att_id, **{k: res.get(k, "") for k in ("status", "real_type", "filename", "saved", "error")}}
                out["filename"] = m11.fix_mojibake(out["filename"])
                if res.get("real_type") == "pdf" and res.get("saved"):
                    st, n, chars, head = _c.pdf_check(_d.OUT_DIR / f"{att_id}.pdf")
                    fn = out["filename"]
                    out.update(pdf_state=st, pages=n, chars=chars, rel=m11.rel(names, f"{fn} {head}"),
                               doc_type=m11.doc_type(fn, head, n), doc_year=m11.doc_year(fn, head))
                    if out["rel"] >= m11.REL and st == "text":
                        got[f"관련PDF_{out['doc_year'] or '연도?'}"] += 1
                    else:
                        got["관련낮음·이미지"] += 1
                else:
                    got[res.get("status", "") or "기타"] += 1
                w.writerow({k: out.get(k, "") for k in FIELDS})
            if not cands and not got:
                w.writerow({**base, "route": "-", "status": "no_candidate"})
            summary["2026 관련 PDF 있음" if got.get("관련PDF_2026") else "2026 관련 PDF 없음"] += 1
            f.flush()
            print(f"  {i}/{len(todo)} [{cat(t)[:4]}] {t['plcyNm'][:28]:28s} 검색 {len(hits)} → 후보 {len(cands)}  "
                  + ", ".join(f"{k} {v}" for k, v in got.most_common()))
    print(f"검색 API 호출 {naver.calls}회 (캐시 제외)")
    print("이번 실행 정책 요약:", dict(summary))
    print("※ 채택 판정은 아직 아님 — candidates.csv를 클로드가 새 기준으로 판정")


if __name__ == "__main__":
    main()
