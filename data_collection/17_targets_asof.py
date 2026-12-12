"""검색 기준일(as-of) 기준 대상 정책 목록 만들기 (오프라인, API·네트워크 호출 없음).

배경 (HANDOFF_12, 2026-12-12 사용자 결정)
- 작업 중 시간이 흘러 마감되는 정책이 생겨, 검색 기준일을 2026-06-30으로 고정했다.
- 기준일은 '신청 가능 여부(T4)' 판정에만 쓴다. 문서는 해당 회차 최신본을 허용한다.
- 6/30 기준 대상 = 11/30 기준 대상(132개) 중 기준일에 시행 중인 정책 + 6/30 신규 대상(T3 포함 18개)
  ※ 10번을 --date로 다시 돌리지 않는 이유: 10번은 active_targets.csv를 덮어쓰고,
     6/30 신규 26개의 T3 판정(new630_t3.csv)을 모른다.

시행 중 판정 규칙은 10_active_targets.py의 status()와 같다.
- 상시(0057002): 시행 중. 단 사업 종료일(bizPrdEndYmd)이 기준일보다 앞이면 제외
- 특정기간(0057001): 신청 기간(aplyYmd) 안에 기준일이 있으면 시행 중
- 마감(0057003)·그 밖: 제외

입력: data/collection/01_api/policies_scoped.jsonl
      data/collection/02_targets/active_targets.csv   (11/30 기준 대상 132)
      data/collection/02_targets/targets_630new.csv   (6/30 신규 중 T3 포함 18, 열 구성 같음)
출력: data/collection/02_targets/active_targets_<기준일>.csv
      열 = active_targets.csv 열 + source(1130대상 / 630신규) + status_1130(11/30 파일의 status)
      status 열은 기준일로 다시 계산한 값이다.

실행 (프로젝트 루트, venv 켠 상태):
  python data_collection/17_targets_asof.py              # 기준일 20260630
  python data_collection/17_targets_asof.py --as-of 20260531
"""
import argparse
import csv
import json
import re
from collections import Counter

from common import API, TARGETS

ap = argparse.ArgumentParser()
ap.add_argument("--as-of", default="20260630", help="검색 기준일 YYYYMMDD")
args = ap.parse_args()
T = args.as_of


def dates(s):
    return re.findall(r"\d{8}", s or "")


def status(r):   # 10_active_targets.py와 같은 규칙
    code = r.get("aplyPrdSeCd")
    end = (r.get("bizPrdEndYmd") or "").strip()
    if code == "0057002":
        return "상시" if not end or end >= T else "상시_종료일지남"
    if code == "0057001":
        d = dates(r.get("aplyYmd"))
        if len(d) < 2:
            return "기간_날짜없음"
        return "신청중" if d[0] <= T <= d[-1] else "기간_지남"
    if code == "0057003":
        return "마감"
    return f"기타_{code}"


ACTIVE = {"상시", "신청중"}
pol = {}
for line in (API / "policies_scoped.jsonl").read_text(encoding="utf-8").splitlines():
    if line.strip():
        r = json.loads(line)
        pol[r["plcyNo"]] = r


def read(path):
    with open(path, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


base, new = read(TARGETS / "active_targets.csv"), read(TARGETS / "targets_630new.csv")
cols = list(base[0].keys())
if list(new[0].keys()) != cols:
    raise SystemExit("targets_630new.csv 열 구성이 active_targets.csv와 다릅니다")

out, dropped, seen = [], [], set()
for src, rows in (("1130대상", base), ("630신규", new)):
    for r in rows:
        p = r["plcyNo"]
        if p in seen:
            print(f"[중복 건너뜀] {p} {r['plcyNm']}")
            continue
        seen.add(p)
        if p not in pol:
            raise SystemExit(f"policies_scoped.jsonl에 없는 정책번호: {p}")
        s = status(pol[p])
        row = dict(r, status=s, source=src, status_1130=r["status"] if src == "1130대상" else "")
        (out if s in ACTIVE else dropped).append(row)

path = TARGETS / f"active_targets_{T}.csv"
with open(path, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=cols + ["source", "status_1130"])
    w.writeheader()
    w.writerows(out)

print(f"기준일 {T}")
print(f"  11/30 대상 {len(base)} → 기준일에 시행 중 {sum(r['source'] == '1130대상' for r in out)}")
print(f"  6/30 신규 {len(new)} → 기준일에 시행 중 {sum(r['source'] == '630신규' for r in out)}")
print(f"  합계 {len(out)}  status: {dict(Counter(r['status'] for r in out))}")
print(f"  분야(대분류 첫 값): {dict(Counter(r['lclsfNm'].split(',')[0] for r in out))}")
if dropped:
    print(f"\n기준일에 시행 중이 아니라 빠진 정책 {len(dropped)}")
    for r in dropped:
        print(f"  [{r['source']}] {r['plcyNo']} {r['plcyNm']} — {r['status']} ({r['aplyYmd']})")
print(f"\n저장: {path.relative_to(TARGETS.parent.parent)}")
