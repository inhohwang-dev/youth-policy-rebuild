"""온통청년 API 서울 정책 전수 수집 (API 호출은 이 파일에서만).
- zipCd=11000 으로 전체 수집 → data/collection/01_api/raw/page_NNN.json (이어받기 지원)
- 검증: 종로구(11110) 전체가 포함되는지, 25개 구별 건수가 11000 건수를 넘지 않는지
- 결과: data/collection/01_api/policies.jsonl (plcyNo 기준 중복 제거), data/collection/01_api/fetch_check.json
"""
import json, os, sys, time
from pathlib import Path
import requests
from common import DATA, api_key

KEY = api_key()
URL = "https://www.youthcenter.go.kr/go/ythip/getPlcy"
SEOUL = "11000"
GU = ["11110","11140","11170","11200","11215","11230","11260","11290","11305","11320",
      "11350","11380","11410","11440","11470","11500","11530","11545","11560","11590",
      "11620","11650","11680","11710","11740"]  # 서울 25개 자치구 법정시군구코드
RAW = DATA / "01_api" / "raw"; RAW.mkdir(parents=True, exist_ok=True)

def get(zip_cd, page, size, retries=3):
    """한 페이지 호출. (총건수, 목록) 반환. 실패 시 재시도, 끝내 실패하면 None"""
    params = {"apiKeyNm": KEY, "pageNum": page, "pageSize": size, "rtnType": "json", "zipCd": zip_cd}
    for i in range(retries):
        try:
            r = requests.get(URL, params=params, timeout=30)
            if r.status_code == 200:
                res = r.json()["result"]
                return res["pagging"]["totCount"], res.get("youthPolicyList") or []
            print(f"  HTTP {r.status_code} (zip={zip_cd} p={page} size={size}) 재시도 {i+1}/{retries}")
        except Exception as e:
            print(f"  오류 {type(e).__name__} (zip={zip_cd} p={page}) 재시도 {i+1}/{retries}")
        time.sleep(2 * (i + 1))
    return None

def pick_size():
    for size in (100, 50):
        if get(SEOUL, 1, size, retries=1) is not None:
            return size
        time.sleep(1)
    sys.exit("pageSize 100/50 모두 실패")

def fetch_all(zip_cd, size, save_raw):
    """zip_cd 전체 페이지를 받아 정책 리스트 반환"""
    first = get(zip_cd, 1, size)
    if first is None: sys.exit(f"첫 페이지 실패 (zip={zip_cd})")
    total, _ = first
    pages = -(-total // size)
    items = []
    for p in range(1, pages + 1):
        f = RAW / f"page_{p:03d}.json"
        if save_raw and f.exists():               # 이어받기
            items += json.loads(f.read_text(encoding="utf-8")); continue
        res = first if p == 1 else get(zip_cd, p, size)
        if res is None: sys.exit(f"{p}페이지 실패. 다시 실행하면 이어받습니다")
        _, lst = res
        if save_raw: f.write_text(json.dumps(lst, ensure_ascii=False), encoding="utf-8")
        items += lst
        print(f"  zip={zip_cd} {p}/{pages}페이지 {len(lst)}건")
        time.sleep(1)
    return total, items

size = pick_size(); print(f"pageSize={size}")
total, items = fetch_all(SEOUL, size, save_raw=True)
uniq = {it["plcyNo"]: it for it in items}
with open(DATA / "01_api" / "policies.jsonl", "w", encoding="utf-8") as f:
    for it in uniq.values(): f.write(json.dumps(it, ensure_ascii=False) + "\n")

# 검증 1: 종로구 전체가 11000 결과에 포함되는가
_, jongno = fetch_all("11110", size, save_raw=False)
missing = sorted({it["plcyNo"] for it in jongno} - set(uniq))
# 검증 2: 구별 건수 (pageSize=1, 건수만)
gu_counts = {}
for g in GU:
    r = get(g, 1, 1); gu_counts[g] = r[0] if r else None; time.sleep(1)

check = {"zip_11000_totCount": total, "fetched": len(items), "unique": len(uniq),
         "jongno_total": len(jongno), "jongno_missing_in_11000": len(missing),
         "jongno_missing_sample": missing[:5], "gu_counts": gu_counts,
         "gu_max": max(v for v in gu_counts.values() if v is not None)}
(DATA / "01_api" / "fetch_check.json").write_text(json.dumps(check, ensure_ascii=False, indent=1), encoding="utf-8")

print("\n== 수집 결과")
print(f"11000 totCount {total} / 받은 건수 {len(items)} / 중복 제거 후 {len(uniq)}")
print(f"종로구 {len(jongno)}건 중 11000에 없는 것 {len(missing)}건")
print(f"구별 건수 최대 {check['gu_max']} (11000 건수 {total}보다 크면 11000은 서울 전체가 아님)")
print("저장: data/policies.jsonl, data/fetch_check.json")
