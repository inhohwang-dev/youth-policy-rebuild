"""B안 범위 확정: 서울 주관 + 중앙 정책만 남기고 타 시도 정책 제외. API 호출 없음.
입력: data/collection/01_api/policies.jsonl
출력: data/collection/01_api/policies_scoped.jsonl (scope 필드 추가, 제외분 빠짐)
      data/collection/01_api/scope_review.csv (분류 불확실 건 — 직접 검수용)
"""
import csv, json, re
from collections import Counter
from pathlib import Path
from common import DATA

rows = [json.loads(l) for l in (DATA / "01_api" / "policies.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
REGION = re.compile(r"(특별시|광역시|특별자치시|특별자치도|통합특별시|도)$")
GU = re.compile(r"서울특별시\s*\S+구")

def insts(r):
    return [str(r.get(k) or "").strip() for k in
            ("rgtrHghrkInstCdNm", "rgtrUpInstCdNm", "rgtrInstCdNm", "sprvsnInstCdNm")]

def classify(r):
    """(scope, 근거) 반환. scope: seoul_city / seoul_gu / central / other_region / unknown"""
    names = insts(r)
    joined = " ".join(names)
    if "서울" in joined:
        return ("seoul_gu" if GU.search(joined) else "seoul_city"), "기관명에 서울"
    top = next((n for n in names if n), "")
    if not top:
        return "unknown", "기관명 전부 공란"
    first = re.sub(r"(시|도|군|구)청$", r"\1", top.split()[0])  # 광주시청 → 광주시
    if REGION.search(first) or re.search(r"(시|군)$", first) and first not in ("정부산하기관및위원회",):
        return "other_region", f"지자체명 '{first}'"
    return "central", f"'{first}'"

res = [(r, *classify(r)) for r in rows]
cnt = Counter(s for _, s, _ in res)
print(f"전체 {len(rows)}건")
for s in ("seoul_city", "seoul_gu", "central", "other_region", "unknown"):
    print(f"  {s:13s} {cnt[s]:4d}")

def top_names(scope, n=8):
    c = Counter(next((x for x in insts(r) if x), "(공란)").split()[0] for r, s, _ in res if s == scope)
    return ", ".join(f"{k}({v})" for k, v in c.most_common(n))
print("\n기관 상위")
for s in ("central", "other_region"):
    print(f"  {s}: {top_names(s)}")

# 검수 대상: unknown 전부 + 판정이 애매한 central(이름이 '시'·'군'·'구'로 끝나는 기관 포함)
review = [(r, s, why) for r, s, why in res
          if s == "unknown" or (s == "central" and re.search(r"(시|군|구)\b", " ".join(insts(r))))]
with open(DATA / "01_api" / "scope_review.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["plcyNo", "scope", "근거", "plcyNm", "최상위기관", "상위기관", "등록기관", "주관기관", "keep(Y/N)"])
    for r, s, why in review:
        w.writerow([r["plcyNo"], s, why, r.get("plcyNm", "")] + insts(r) + [""])

keep = [dict(r, scope=s) for r, s, _ in res if s != "other_region"]
with open(DATA / "01_api" / "policies_scoped.jsonl", "w", encoding="utf-8") as f:
    for r in keep: f.write(json.dumps(r, ensure_ascii=False) + "\n")
print(f"\n남긴 건수 {len(keep)} (other_region {cnt['other_region']}건 제외)")
print(f"검수 대상 {len(review)}건 → data/scope_review.csv")
print("unknown 표본:")
for r, s, _ in [x for x in res if x[1] == "unknown"][:5]:
    print(f"  {r.get('plcyNm','')[:40]}")
