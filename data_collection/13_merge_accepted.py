"""전체 실행분(11번 --all)과 시범분의 채택 문서를 하나의 목록으로 합친다.

배경 (HANDOFF_08): 전체분은 data/collection/archive/s4_search_full/accepted_candidates.csv에서 doc_kind·doc_period까지 판정했고,
시범분은 같은 규칙으로 다시 판정해 data/collection/archive/s3_search_pilot/accepted_docs_v2.csv에 저장했다(보도자료 재검토 포함).
두 파일은 열 구성이 달라 공통 열로 맞춘 뒤 합친다.

처리
  1. 두 파일의 채택 행만 공통 열로 변환 (origin = full / pilot)
  2. data/collection/archive/s6_old_corpus/review_overrides.csv의 판정 변경 반영 (원본 판정 파일은 건드리지 않음)
     새_판정 = 제외(재점검) / 경계(보류) → 목록에서 뺌 (경계는 나중에 되살릴 수 있게 따로 셈)
     새_doc_period 가 있으면 doc_period를 바꾸고 사유를 period_basis에 남김
  3. 중복 제거: 같은 경로 또는 같은 파일 내용(md5)이면 먼저 나온 행만 남김
  4. 정책 단위 policy_status 재계산 (두 파일의 모든 판정을 합쳐서, 정책 이름 기준)
     채택 문서 있음 → 채택 / 이미지 보류만 있음 → 이미지만(OCR)
     / 전체분에서 수동다운로드 후보 → 수동다운로드 후보 / 그 밖 → 확보실패
  5. 정책 수와 문서 수를 따로 집계해 목표(정책 50 / PDF 100)와 비교 출력

입력: data/collection/archive/s4_search_full/accepted_candidates.csv, data/collection/archive/s3_search_pilot/accepted_docs_v2.csv, data/collection/archive/s5_search_current/accepted_current.csv(15번 결과 판정),
      data/collection/archive/s6_old_corpus/manual/accepted_manual.csv(사람이 브라우저로 받은 문서 판정, origin=manual),
      data/collection/archive/s6_old_corpus/review_overrides.csv
중복 기준: (정책번호, 파일 md5). 같은 파일이 서로 다른 정책에 붙는 경우(JSON 항목이 둘인 같은 사업)는 각각 남김
출력: data/collection/archive/s6_old_corpus/accepted_docs.csv  (채택 문서 1행)

실행 (프로젝트 루트, venv 켠 상태):
  python data_collection/13_merge_accepted.py
"""
import csv
import hashlib
from collections import Counter, defaultdict

from common import DATA

FULL = DATA / "archive" / "s4_search_full" / "accepted_candidates.csv"
PILOT = DATA / "archive" / "s3_search_pilot" / "accepted_docs_v2.csv"
OVERRIDES = DATA / "archive" / "s6_old_corpus" / "review_overrides.csv"
CURRENT = DATA / "archive" / "s5_search_current" / "accepted_current.csv"
MANUAL = DATA / "archive" / "s6_old_corpus" / "manual" / "accepted_manual.csv"
OUT = DATA / "archive" / "s6_old_corpus" / "accepted_docs.csv"
TARGET_POLICIES, TARGET_DOCS = 50, 100

COLS = ["plcyNo", "plcyNm", "origin", "file", "original_filename", "doc_kind", "doc_form",
        "doc_year", "doc_date", "doc_period", "period_basis", "pages", "url", "AI_사유", "note", "md5"]

def read(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def md5(rel):
    p = DATA / rel
    if not p.exists():
        return ""
    return hashlib.md5(p.read_bytes()).hexdigest()


def from_full(x):
    return {"plcyNo": x["plcyNo"], "plcyNm": x["plcyNm"], "origin": "full", "file": x["saved"],
            "original_filename": x["filename"], "doc_kind": x["doc_kind"], "doc_form": x["doc_form"],
            "doc_year": x["doc_year"], "doc_date": x["doc_date"], "doc_period": x["doc_period"],
            "period_basis": x["period_basis"], "pages": x["pages"], "url": x["url"],
            "AI_사유": x["AI_사유"], "note": ""}


def from_pilot(x):
    return {"plcyNo": x["plcyNo"], "plcyNm": x["plcyNm"], "origin": "pilot", "file": x["file"],
            "original_filename": x["original_filename"], "doc_kind": x["doc_kind"], "doc_form": x["doc_form"],
            "doc_year": x["doc_year"], "doc_date": x["doc_date"], "doc_period": x["doc_period"],
            "period_basis": x["period_basis"], "pages": x["pages"], "url": x["url"],
            "AI_사유": x["AI_사유"], "note": x["note"]}


def main():
    full, pilot = read(FULL), read(PILOT)
    ov = {x["file"]: x for x in read(OVERRIDES)} if OVERRIDES.exists() else {}
    removed = Counter()

    # 1~3. 채택 문서 합치기 + 판정 변경 + 중복 제거
    rows = [from_full(x) for x in full if x["AI_판정"] == "채택"]
    rows += [from_pilot(x) for x in pilot if x["AI_판정"] == "채택"]
    current = []
    for path, origin in ((CURRENT, "current"), (MANUAL, "manual")):
        for x in (read(path) if path.exists() else []):
            current.append(x)
            if x["AI_판정"] == "채택":
                r = from_pilot(x)
                r["origin"] = origin
                rows.append(r)
    out, seen_path, seen_md5, dropped, missing = [], set(), {}, [], []
    for r in rows:
        o = ov.get(r["file"])
        if o and o["새_판정"]:
            removed[o["새_판정"]] += 1
            continue
        if o and o["새_doc_period"]:
            r["doc_period"] = o["새_doc_period"]
            r["period_basis"] = o["사유"] + " (review_overrides)"
        r["md5"] = md5(r["file"])
        if not r["md5"]:
            missing.append(r["file"])
        key = (r["plcyNo"], r["md5"] or r["file"])
        if key in seen_md5:
            dropped.append((r["file"], seen_md5[key]))
            continue
        seen_path.add(r["file"])
        seen_md5[key] = r["file"]
        out.append(r)

    with open(OUT, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(out)

    # 4. 정책 단위 상태 재계산 (이름 기준 — 같은 이름 중복 등록 4쌍은 하나로 셈)
    verdicts = defaultdict(set)
    manual = set()
    new_v = {f: o["새_판정"] for f, o in ov.items() if o["새_판정"]}
    for x in full:
        verdicts[x["plcyNm"]].add(new_v.get(x["saved"], x["AI_판정"]))
        if x["policy_status"] == "수동다운로드 후보":
            manual.add(x["plcyNm"])
    for x in pilot + current:
        if x["AI_사유"].startswith("정책이 대상 범위 밖"):
            continue  # 활성 대상이 아닌 정책은 세지 않음
        verdicts[x["plcyNm"]].add(new_v.get(x["file"], x["AI_판정"]))

    def status(nm):
        v = verdicts[nm]
        if "채택" in v:
            return "채택"
        if "보류(이미지)" in v:
            return "이미지만(OCR)"
        if nm in manual:
            return "수동다운로드 후보"
        return "확보실패"
    st = Counter(status(nm) for nm in verdicts)

    # 5. 집계 (정책 수와 문서 수를 섞지 않는다)
    names = {r["plcyNm"] for r in out}
    cur_names = {r["plcyNm"] for r in out if r["doc_period"].startswith("현행")}
    print(f"[출력] {OUT.relative_to(DATA.parent)}  ({len(out)}행)")
    print("\n== 문서 (PDF 단위) ==")
    print(f"채택 문서 {len(out)}개 / 목표 {TARGET_DOCS}  (전체분 {sum(r['origin']=='full' for r in out)}"
          f" + 시범분 {sum(r['origin']=='pilot' for r in out)} + 15번 {sum(r['origin']=='current' for r in out)}"
          f" + 수동 {sum(r['origin']=='manual' for r in out)},"
          f" 중복 제거 {len(dropped)})")
    print("재점검으로 뺀 문서:", dict(removed) or "없음")
    print("doc_kind  :", dict(Counter(r["doc_kind"] for r in out).most_common()))
    print("doc_period:", dict(Counter(r["doc_period"] for r in out).most_common()))
    print("doc_form  :", dict(Counter(r["doc_form"] for r in out)))
    print("\n== 정책 (이름 단위) ==")
    print(f"채택 문서가 있는 정책 {len(names)}개 / 목표 {TARGET_POLICIES}"
          f"  (plcyNo 기준 {len({r['plcyNo'] for r in out})}개)")
    print(f"현행 문서가 있는 정책 {len(cur_names)}개 / {len(names)}")
    print("policy_status (전체 대상 정책):", dict(st.most_common()))
    print("\n== 점검 ==")
    print("중복 제거:", dropped or "없음")
    print("파일 없음:", missing or "없음")
    print("빈 doc_kind/doc_period:", sum(1 for r in out if not r["doc_kind"] or not r["doc_period"]))
    print("doc_period 변경 적용:", [f for f, o in ov.items() if o["새_doc_period"] and f in seen_path])


if __name__ == "__main__":
    main()
