"""2단계 링크 조사 요약 (파일만 읽음, 네트워크 요청 없음).
페이지 유형과 정책별 관련도는 05가 저장한 HTML로 여기서 다시 계산한다.
기준(REL, SHARED_MIN, MAIN_PATH)을 바꿔도 사이트에 다시 요청할 필요가 없다.

입력: data/collection/archive/s1_link_survey/link_survey.csv, data/collection/archive/s1_link_survey/html/, data/collection/01_api/policies_scoped.jsonl
출력: 화면 + data/collection/archive/s1_link_survey/survey_summary.md
      data/collection/archive/s1_link_survey/link_classified.csv  URL별 페이지 유형, 관련도가 맞은 정책 목록 (다음 단계 입력)
      data/collection/archive/s1_link_survey/survey_sample.csv    분류기 검증용 표본. 브라우저로 열어 '사람_' 열을 채운다. 다시 실행해도 채운 값은 보존.

페이지 유형 (status가 ok인 URL만 매긴다)
  공용     사이트 첫 화면(경로가 / · main · index · home 등, 리다이렉트로 도착한 곳 포함)
           또는 정책 SHARED_MIN개 이상이 함께 쓰는 링크
  정책전용 공용이 아니고, 연결된 정책 중 하나 이상의 핵심 단어가 본문에 REL 이상 나온다
  무관     그 밖 (본문은 있으나 연결된 정책의 이름이 안 나옴)
정책 단위 집계는 '그 정책 자신의' 이름이 맞은 정책전용 페이지만 인정한다.
"""
import csv
import importlib.util
import json
import random
import re
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlparse

from common import DATA

# 05의 텍스트 추출·관련도 함수를 그대로 쓴다 (판정 방식을 한 곳에서 관리)
_spec = importlib.util.spec_from_file_location("survey05", Path(__file__).with_name("05_survey_links.py"))
sv = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sv)

# ── 판정 기준 (휴리스틱 → 표본으로 검증) ──────────────────
REL = 0.5          # 정책명 핵심 단어 일치 비율 기준
SHARED_MIN = 3     # 이 수 이상의 정책이 함께 쓰는 링크는 공용
MAIN_PATH = re.compile(r"(^/?$|/(main|index|home)(\.\w+)?$|/(ko|kor|eng|m)/?$)", re.I)
ID_QUERY = re.compile(r"(seq|id|no|idx|sn|key|cd)=", re.I)   # 게시글 번호 등이 붙으면 첫 화면이 아니다

SURVEY = DATA / "archive" / "s1_link_survey" / "link_survey.csv"
SAMPLE = DATA / "archive" / "s1_link_survey" / "survey_sample.csv"
CLASSIFIED = DATA / "archive" / "s1_link_survey" / "link_classified.csv"

if not SURVEY.exists():
    raise SystemExit("data/link_survey.csv가 없습니다. 먼저 05_survey_links.py를 실행하세요")
rows = list(csv.DictReader(open(SURVEY, encoding="utf-8")))
policies = {}
for line in open(DATA / "01_api" / "policies_scoped.jsonl", encoding="utf-8"):
    r = json.loads(line)
    policies[r["plcyNo"]] = {"scope": r["scope"], "name": r.get("plcyNm", "")}


def is_main(u):
    if not u:
        return False
    p = urlparse(u.removeprefix("INVALID:"))
    return bool(MAIN_PATH.search(p.path)) and not ID_QUERY.search(p.query)


def classify(r):
    """ok인 URL의 (페이지 유형, 이름이 맞은 정책 집합, 최고 일치율)."""
    if r["status"] != "ok":
        return "", set(), ""
    if is_main(r["url"]) or is_main(r["final_url"]) or int(r["policy_count"] or 0) >= SHARED_MIN:
        return "공용", set(), ""
    f = DATA / "archive" / "s1_link_survey" / "html" / f"{r['html_id']}.html"
    if not r["html_id"] or not f.exists():
        return "판정불가", set(), ""
    text, _ = sv.analyze(f.read_text(encoding="utf-8", errors="replace"))
    scores = {pid: sv.name_match([policies[pid]["name"]], text)
              for pid in r["plcyNos"].split("|") if pid in policies}
    matched = {pid for pid, s in scores.items() if s >= REL}
    return ("정책전용" if matched else "무관"), matched, max(scores.values(), default=0)


for r in rows:
    r["page_type"], r["matched"], r["max_match"] = classify(r)

with open(CLASSIFIED, "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f)
    w.writerow(["url_id", "source", "url", "domain", "status", "page_type", "max_match",
                "matched_plcyNos", "attach_n", "attach_ext", "html_id"])
    for r in rows:
        w.writerow([r["url_id"], r["source"], r["url"], r["domain"], r["status"], r["page_type"],
                    r["max_match"], "|".join(sorted(r["matched"])), r["attach_n"], r["attach_ext"], r["html_id"]])

out = []


def p(s=""):
    out.append(s)
    print(s)


def pct(a, b):
    return f"{a / b:5.0%}" if b else "    -"


def n_att(r):
    return int(r["attach_n"] or 0)


def ext_count(rs):
    c = Counter()
    for r in rs:
        for kv in filter(None, r["attach_ext"].split("|")):
            k, _, v = kv.partition(":")
            c[k] += int(v or 1)
    return c


def section(src, title):
    n = len(src)
    p(f"## {title} — URL {n}개")
    p("상태별")
    for k, v in Counter(r["status"] for r in src).most_common():
        p(f"  {k:15s} {v:4d} {pct(v, n)}")
    js = Counter(r["js_hint"] for r in src if r["status"] == "js_needed")
    if js:
        p("js_needed 원인: " + ", ".join(f"{k} {v}" for k, v in js.most_common()))
    red = Counter(r["redirect"] for r in src if r["redirect"])
    if red:
        p("리다이렉트: " + ", ".join(f"{k} {v}" for k, v in red.most_common()))
    ok = [r for r in src if r["status"] == "ok"]
    pt = Counter(r["page_type"] for r in ok)
    p(f"정상 {len(ok)}개의 페이지 유형: " + ", ".join(f"{k} {v}({pct(v, len(ok)).strip()})" for k, v in pt.most_common()))
    own = [r for r in ok if r["page_type"] == "정책전용"]
    hit = [r for r in own if n_att(r) > 0]
    noise = sum(n_att(r) for r in ok if r["page_type"] != "정책전용")
    fd = [r for r in src if r["status"] == "file_direct"]
    p(f"정책전용 {len(own)}개 중 첨부 후보 있음 {len(hit)} {pct(len(hit), len(own))} / 파일 직접 응답 {len(fd)}"
      f" / 공용·무관 페이지에서 제외한 첨부 후보 {noise}개")
    ext = ext_count(hit + fd)
    if ext:
        tot = sum(ext.values())
        p("첨부 확장자 (정책전용·파일 직접, 후보 개수 기준): "
          + ", ".join(f"{k} {v}({pct(v, tot).strip()})" for k, v in ext.most_common()))
    p()


def by_domain(src):
    p("## 도메인 상위 15 (URL 수 기준)")
    p(f"  {'도메인':30s} {'URL':>4s} {'정상':>5s} {'JS':>5s} {'공용':>5s} {'전용':>5s} {'첨부':>5s}  확장자")
    p("  (공용·전용은 정상 중 비율, 첨부는 전용 중 비율)")
    g = defaultdict(list)
    for r in src:
        g[r["domain"]].append(r)
    top = sorted(g.items(), key=lambda x: -len(x[1]))[:15]
    for d, rs in top:
        ok = [r for r in rs if r["status"] == "ok"]
        own = [r for r in ok if r["page_type"] == "정책전용"]
        hit = [r for r in own if n_att(r) > 0]
        p(f"  {d[:30]:30s} {len(rs):4d} {pct(len(ok), len(rs))} {pct(sum(r['status'] == 'js_needed' for r in rs), len(rs))}"
          f" {pct(sum(r['page_type'] == '공용' for r in ok), len(ok))} {pct(len(own), len(ok))} {pct(len(hit), len(own))}  "
          + ",".join(f"{k}{v}" for k, v in ext_count(hit).most_common(3)))
    covered = sum(len(rs) for _, rs in top)
    p(f"  → 상위 15개 도메인이 URL {covered}/{len(src)} {pct(covered, len(src)).strip()} 차지, 전체 도메인 {len(g)}개")
    p("\n## 정책전용인데 첨부 후보 0인 도메인 상위 5 (본문형 원문이거나 셀렉터 확인 대상)")
    for d, v in Counter(r["domain"] for r in src if r["page_type"] == "정책전용" and n_att(r) == 0).most_common(5):
        p(f"  {v:4d}  {d}")
    p()


def by_scope(src):
    """정책 단위. 정책전용 페이지는 그 정책 자신의 이름이 맞은 경우만 인정."""
    pol = {pid: {"scope": v["scope"], "link": False, "ok": False, "page": False, "attach": False}
           for pid, v in policies.items()}
    for r in src:
        pids = [x for x in r["plcyNos"].split("|") if x in pol]
        for pid in pids:
            pol[pid]["link"] = True
            pol[pid]["ok"] |= r["status"] in ("ok", "file_direct")
            if r["status"] == "file_direct":
                pol[pid]["attach"] = True
        for pid in r["matched"]:
            pol[pid]["page"] = True
            pol[pid]["attach"] |= n_att(r) > 0
    p("## scope별 정책 기준")
    p(f"  {'scope':11s} {'정책':>4s} {'링크조사됨':>9s} {'정상링크':>9s} {'정책페이지':>9s} {'첨부후보':>9s} {'페이지or첨부':>9s}")
    for s in ("seoul_city", "seoul_gu", "central"):
        v = [x for x in pol.values() if x["scope"] == s]
        n = len(v)
        cols = [sum(x[k] for x in v) for k in ("link", "ok", "page", "attach")] + [sum(x["page"] or x["attach"] for x in v)]
        p(f"  {s:11s} {n:4d} " + " ".join(f"{c:4d}{pct(c, n)}" for c in cols))
    p("  (링크가 아예 없는 정책은 '링크조사됨'부터 빠진다. '페이지or첨부'가 원문 확보 가능 상한의 추정치)\n")


def make_sample(src):
    """상태별 최대 3개. ok는 페이지 유형별, js_needed는 원인별로 나눠 뽑는다. 채운 사람 판정은 보존."""
    cols = ["source", "status", "page_type", "js_hint", "max_match", "url", "domain", "attach_n", "attach_sample",
            "사람_상태(정상/JS필요/로그인/없음/오류/기타)", "사람_첨부(Y/N)", "사람_정책페이지(Y/N)", "메모"]
    H = cols.index("사람_상태(정상/JS필요/로그인/없음/오류/기타)")
    kept = {}
    if SAMPLE.exists():
        for r in csv.DictReader(open(SAMPLE, encoding="utf-8-sig")):
            kept[r["url"]] = r
    g = defaultdict(list)
    for r in src:
        k = r["status"]
        if k == "ok":
            k += ":" + r["page_type"]
        elif k == "js_needed":
            k += ":" + (r["js_hint"] or "unknown")
        g[k].append(r)
    rnd, pick = random.Random(42), []
    for k in sorted(g):
        pick += rnd.sample(sorted(g[k], key=lambda r: r["url"]), min(3, len(g[k])))
    with open(SAMPLE, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in pick:
            old = kept.get(r["url"], {})
            w.writerow({**r, **{c: old.get(c, "") for c in cols[H:]}})
    p(f"## 분류기 표본: {len(pick)}개 → data/survey_sample.csv")
    filled = [r for r in pick if kept.get(r["url"], {}).get(cols[H], "").strip()]
    if filled:
        m = {"ok": "정상", "file_direct": "정상", "js_needed": "JS필요", "login_redirect": "로그인",
             "forbidden": "로그인", "not_found": "없음", "http_error": "오류", "timeout": "오류",
             "ssl_error": "오류", "conn_error": "오류", "error": "오류"}
        a = sum(m.get(r["status"], "기타") == kept[r["url"]][cols[H]].strip() for r in filled)
        p(f"  상태 판정 일치: {a}/{len(filled)} {pct(a, len(filled)).strip()}")
    pf = [r for r in pick if r["status"] == "ok" and kept.get(r["url"], {}).get(cols[H + 2], "").strip()]
    if pf:
        a = sum(("Y" if r["page_type"] == "정책전용" else "N") == kept[r["url"]][cols[H + 2]].strip().upper() for r in pf)
        p(f"  정책페이지 판정 일치: {a}/{len(pf)} {pct(a, len(pf)).strip()}")
    if not filled and not pf:
        p("  (사람 판정을 채운 뒤 다시 실행하면 일치율이 나온다)")


p(f"# 링크 조사 요약 — 조사된 URL {len(rows)}개")
p(f"기준: 정책명 일치 {REL} 이상 / 정책 {SHARED_MIN}개 이상 공유 링크와 첫 화면은 공용\n")
links = [r for r in rows if r["source"] == "policy_link"]
if links:
    section(links, "정책 링크")
    by_domain(links)
    by_scope(links)
probes = [r for r in rows if r["source"] == "detail_probe"]
if probes:
    section(probes, "온통청년 상세 페이지 탐침")
make_sample(rows)
(DATA / "archive" / "s1_link_survey" / "survey_summary.md").write_text("\n".join(out), encoding="utf-8")
