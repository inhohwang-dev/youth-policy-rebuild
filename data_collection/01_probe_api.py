"""온통청년 API 구조 확인용 탐침. 호출 최대 6회, 출력은 구조와 건수만.
결과 원본은 data/collection/01_api/probe/ 에 저장한다."""
import json, os, time
from pathlib import Path
import requests
from common import DATA, api_key

KEY = api_key()
OUT = DATA / "01_api" / "probe"; OUT.mkdir(parents=True, exist_ok=True)

NEW = "https://www.youthcenter.go.kr/go/ythip/getPlcy"
OLD = "https://www.youthcenter.go.kr/opi/youthPlcyList.do"

def call(name, url, params):
    try:
        r = requests.get(url, params=params, timeout=20)
    except Exception as e:
        print(f"[{name}] 요청 실패: {e}"); return None
    (OUT / f"{name}.txt").write_text(r.text, encoding="utf-8")
    print(f"[{name}] HTTP {r.status_code}, {len(r.text)}자")
    try:
        return r.json()
    except ValueError:
        print("  JSON 아님. 앞 200자:", r.text[:200].replace("\n", " ")); return None

def find_list(obj, path=""):
    """응답 안에서 dict 리스트(정책 목록)를 찾아 (경로, 리스트) 반환"""
    if isinstance(obj, list) and obj and isinstance(obj[0], dict):
        return path, obj
    if isinstance(obj, dict):
        for k, v in obj.items():
            hit = find_list(v, f"{path}.{k}")
            if hit: return hit
    return None

def show(name, data, detail=False):
    if data is None: return
    def scalars(o, p=""):
        if isinstance(o, dict):
            for k, v in o.items():
                if isinstance(v, (dict,)): scalars(v, f"{p}.{k}")
                elif not isinstance(v, list): print(f"  {p}.{k} = {str(v)[:60]}")
    scalars(data)                      # 페이징·결과코드 등 스칼라 값
    hit = find_list(data)
    if not hit: print("  목록 없음"); return
    path, items = hit
    print(f"  목록 경로 {path}, 이번 응답 {len(items)}건")
    if detail:
        print("  필드:")
        for k, v in items[0].items():
            print(f"    {k}: {str(v)[:50].replace(chr(10),' ')}")

base = {"apiKeyNm": KEY, "pageNum": 1, "pageSize": 3, "rtnType": "json"}
d = call("new_all", NEW, base); show("new_all", d, detail=True); time.sleep(1)

if d is None:  # 신규가 실패하면 구형 예시 방식 시도
    d = call("old_all", OLD, {"openApiVlak": KEY, "pageIndex": 1, "display": 3})
    show("old_all", d, detail=True)
else:
    # 서울 지정 방식 후보: 시도 2자리 / 구 5자리 (종로구 11110)
    for name, z in [("new_zip11", "11"), ("new_zip11110", "11110"), ("new_zip11000", "11000")]:
        show(name, call(name, NEW, {**base, "zipCd": z})); time.sleep(1)
    # pageSize 상한 확인
    show("new_size500", call("new_size500", NEW, {**base, "pageSize": 500}))
