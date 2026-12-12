"""대상 정책이 '청년 개인 대상'인지 규칙으로 1차 분류하고, 사람 검토용 표를 만든다.

배경: 이 RAG는 청년 개인이 신청하는 정책을 안내한다. 기관 대상(대학·기업·사업주 지원)과
신청 절차가 없는 일반 공공서비스는 대상에서 뺀다(HANDOFF_06). 시범 26건은 사람이 분류했고,
나머지 대상(pilot=0)을 이 스크립트로 나눈 뒤 사람이 검토한다.

규칙 (시범 26건으로 설계: 기관 8건 / 개인 18건)
  PER(청년 개인 신호): 청년·만 N세·미취업·대학생·구직자 등
  ORG(기관 신호)     : '대학·기업·사업주·기관…'(을/를/에…) + '지원·선정·대상·육성·공모·운영'
  → ORG가 있거나 PER가 없으면 '검토', 그 밖은 '개인추정'
  시범에서 PER 없음은 기관 6/8을 잡고 개인 1/18만 잘못 걸렸다. ORG는 기관 1/8, 개인 오탐 3/18.
  기관 2/8은 규칙을 통과하므로 '개인추정' 중 무작위 표본(SAMPLE_N)을 사람이 봐서 놓친 비율을 잰다.

입력: data/collection/01_api/policies_scoped.jsonl, data/collection/02_targets/active_targets.csv, data/collection/02_targets/excluded_targets.csv
출력: data/collection/02_targets/personal_review.csv  (pilot=0 대상 1행. 사람_판정 칸은 다시 실행해도 유지)

실행 (프로젝트 루트, venv 켠 상태):
  python data_collection/12_classify_personal.py
판정 값: 개인 / 기관 / 일반서비스 / 내부과제  (사유 칸은 자유 기술, 경계 사례는 사유에 "경계:")
"""
import argparse
import csv
import json
import random
import re
from collections import Counter

from common import DATA

FIELDS = ["plcyNm", "plcyExplnCn", "plcySprtCn", "addAplyQlfcCndCn", "ptcpPrpTrgtCn", "plcyAplyMthdCn"]
PER = re.compile(r"청년|만\s*\d+\s*세|\d+\s*세\s*(이하|이상|~|미만)|미취업|대학생|구직자|재학생|졸업생|본인|1인\s*가구")
ORG = re.compile(r"(대학|전문대학|기업|사업주|사업장|기관|센터|지자체|지방자치단체|협회|법인|단체)"
                 r"(을|를|에|에게|의)?\s*(지원|선정|대상|육성|공모|운영)")
SAMPLE_N = 20
SEED = 42
HUMAN = ["사람_판정(개인/기관/일반서비스)", "사람_사유"]
AI = ["AI_판정", "AI_사유", "AI_확신"]   # 클로드 초안 (사람 판정과 따로 둔다, 일치율 측정용)
KEEP = AI + HUMAN                       # 다시 실행해도 유지하는 칸
OUT_COLS = ["plcyNo", "plcyNm", "group", "sample", "org_hits", "per_hits", "mclsfNm", "기관",
            "지원내용", "신청자격", "참여제한", "신청방법"] + KEEP


def text(p):
    return " ".join(str(p.get(f) or "") for f in FIELDS)


def short(s, n=200):
    return re.sub(r"\s+", " ", str(s or "")).strip()[:n]


def classify(p):
    t = text(p)
    org = sorted({m.group(0) for m in ORG.finditer(t)})
    per = sorted({m.group(0) for m in PER.finditer(t)})
    group = "검토" if org or not per else "개인추정"
    return group, org, per


def main():
    ap = argparse.ArgumentParser(description="개인 대상 1차 분류 + 사람 검토표")
    ap.add_argument("--data", default=DATA)
    a = ap.parse_args()
    from pathlib import Path
    D = Path(a.data)

    P = {}
    with open(D / "01_api" / "policies_scoped.jsonl", encoding="utf-8") as f:
        for line in f:
            p = json.loads(line)
            P[p["plcyNo"]] = p
    with open(D / "02_targets" / "active_targets.csv", encoding="utf-8-sig") as f:
        targets = list(csv.DictReader(f))
    with open(D / "02_targets" / "excluded_targets.csv", encoding="utf-8-sig") as f:
        org_ids = [r["plcyNo"] for r in csv.DictReader(f) if r["사유"].startswith("개인 대상 아님")]

    # 1) 시범 26건으로 규칙 확인 (사람 분류 = 정답)
    print("=== 시범 표본으로 규칙 확인 ===")
    for label, ids in [("개인(사람 분류)", [t["plcyNo"] for t in targets if t["pilot"] == "1"]), ("기관·일반(사람 분류)", org_ids)]:
        c = Counter(classify(P[i])[0] for i in ids if i in P)
        print(f"  {label:14s} {len(ids):3d}건 → 검토 {c['검토']}, 개인추정 {c['개인추정']}")

    # 2) 나머지 대상 분류
    rest = [t for t in targets if t["pilot"] != "1"]
    rows = []
    for t in rest:
        p = P.get(t["plcyNo"], {})
        g, org, per = classify(p)
        rows.append({"plcyNo": t["plcyNo"], "plcyNm": t["plcyNm"], "group": g, "sample": "",
                     "org_hits": "|".join(org), "per_hits": "|".join(per[:5]), "mclsfNm": t.get("mclsfNm", ""),
                     "기관": t.get("기관", ""), "지원내용": short(p.get("plcySprtCn")),
                     "신청자격": short(p.get("addAplyQlfcCndCn")), "참여제한": short(p.get("ptcpPrpTrgtCn"), 120),
                     "신청방법": short(p.get("plcyAplyMthdCn"), 120)})
    guess = [r for r in rows if r["group"] == "개인추정"]
    for r in random.Random(SEED).sample(guess, min(SAMPLE_N, len(guess))):
        r["sample"] = "1"

    # 3) 이전 사람 판정 유지
    out = D / "02_targets" / "personal_review.csv"
    kept = {}
    if out.exists():
        with open(out, encoding="utf-8-sig") as f:
            for old in csv.DictReader(f):
                vals = [old.get(h, "") or "" for h in KEEP]
                if any(v.strip() for v in vals):
                    kept[old["plcyNo"]] = vals
    for r in rows:
        r.update(zip(KEEP, kept.get(r["plcyNo"], [""] * len(KEEP))))
    # 검토 → 표본 → 나머지 순으로 정렬
    rows.sort(key=lambda r: (r["group"] != "검토", r["sample"] != "1"))
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=OUT_COLS)
        w.writeheader()
        w.writerows(rows)

    c = Counter(r["group"] for r in rows)
    print(f"\n=== 나머지 대상 {len(rows)}건 ===")
    print(f"  검토 {c['검토']}건 (기관 신호 {sum(1 for r in rows if r['org_hits'])}, "
          f"개인 신호 없음 {sum(1 for r in rows if not r['per_hits'])})")
    print(f"  개인추정 {c['개인추정']}건 (이 중 무작위 표본 {sum(1 for r in rows if r['sample'])}건 사람 확인)")
    print(f"  이전 사람 판정 유지 {sum(1 for r in rows if r[HUMAN[0]].strip())}건")
    print(f"→ {out}")


if __name__ == "__main__":
    main()
