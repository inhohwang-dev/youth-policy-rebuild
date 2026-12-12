"""data/collection/01_api/policies.jsonl 요약 (파일만 읽음). 화면 출력 + data/collection/01_api/summary.md 저장"""
import json, re
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse
from common import DATA

rows = [json.loads(l) for l in (DATA / "01_api" / "policies.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
out = []
def p(s=""): out.append(s); print(s)
def top(counter, n=10):
    for k, v in counter.most_common(n): p(f"  {v:4d}  {k}")

N = len(rows); p(f"# 수집 요약 — 총 {N}건\n")

p("## 필드 채움률 (빈 값·0 제외, 100% 필드는 생략)")
keys = rows[0].keys()
for k in keys:
    filled = sum(1 for r in rows if str(r.get(k, "")).strip() not in ("", "0"))
    if filled < N: p(f"  {k:22s} {filled/N:5.0%}")

LINKS = ["aplyUrlAddr", "refUrlAddr1", "refUrlAddr2"]
urls = [(k, str(r.get(k) or "").strip()) for r in rows for k in LINKS]
urls = [(k, u) for k, u in urls if u]
p(f"\n## 링크 — 정책당 링크 1개 이상: {sum(1 for r in rows if any(str(r.get(k) or '').strip() for k in LINKS))}/{N}")
p("도메인 상위 10")
top(Counter(urlparse(u if "://" in u else "http://" + u).netloc.lower() for _, u in urls))
p("확장자 분포 (경로 끝 기준)")
top(Counter((re.search(r"\.([a-z0-9]{2,5})$", urlparse(u).path.lower()) or [None, "(없음)"])[1] for _, u in urls))

p("\n## 주관기관")
def kind(r):
    top_inst = r.get("rgtrHghrkInstCdNm", "")
    name = r.get("sprvsnInstCdNm", "")
    if "서울" in top_inst:
        return "자치구" if name.endswith("구") else "서울시"
    return "중앙·기타"
p("분류 (등록 최상위기관 기준)"); top(Counter(kind(r) for r in rows))
p("최상위기관 상위 10"); top(Counter(r.get("rgtrHghrkInstCdNm", "") for r in rows))
zc = Counter("전국급(200개 이상)" if len(str(r.get("zipCd", "")).split(",")) >= 200 else "일부 지역" for r in rows)
p("zipCd 범위"); top(zc)

p("\n## 연도 (최초등록일 기준)"); top(Counter(str(r.get("frstRegDt", ""))[:4] for r in rows))

p("\n## 표본 2건 (100자 절단)")
for r in rows[:2]:
    for k in ["plcyNo", "plcyNm", "sprvsnInstCdNm", "plcyExplnCn", "aplyUrlAddr", "refUrlAddr1", "refUrlAddr2"]:
        p(f"  {k}: {str(r.get(k, ''))[:100]}")
    p()
(DATA / "01_api" / "summary.md").write_text("\n".join(out), encoding="utf-8")
