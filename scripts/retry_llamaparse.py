"""LlamaParse가 빠뜨린 쪽을 캐시 없이 다시 읽어, 같은 내용이 또 빠지는지 확인한다.

사용: python scripts/retry_llamaparse.py --max-credits 15
결과: data/parsed/_retry_llamaparse/*.md (다시 읽은 글과 첫 결과를 나란히 저장)
로더 비교에 쓰는 첫 결과는 바꾸지 않는다. 다시 실행하면 저장된 결과를 보여 주고 과금하지 않는다.
"""

import argparse
import re
import sys
from collections import Counter

import _bootstrap  # noqa: F401
import pymupdf

from youth_rag import registry
from youth_rag.config import load_config
from youth_rag.metadata.corpus import load_tables

# 첫 실행에서 내용이 많이 빠진 쪽 (문서 번호, 쪽, 빠진 내용)
SAMPLE = [
    ("P08-1", 54, "대출 상환표 1·2억원의 뒷부분"),
    ("P08-1", 55, "대출 상환표 3·4억원의 뒷부분"),
    ("P22-1", 84, "개인정보 동의서의 목적과 항목"),
    ("P31-1", 25, "소득 산정표의 자료출처"),
    ("P10-1", 7, "제출 서류의 예외 조건"),
]


def letters(text: str) -> Counter:
    return Counter(re.findall(r"[가-힣0-9]", text))


def missing(base: str, text: str) -> int:
    return sum((letters(base) - letters(text)).values())


def confidence(response: dict, page: int) -> float | None:
    return next(p["confidence"] for p in response["metadata"]["pages"] if p["page_number"] == page)


ap = argparse.ArgumentParser()
ap.add_argument("--config", default="configs/experiments/loader_llamaparse.yaml")
ap.add_argument("--max-credits", type=float, default=0)
args = ap.parse_args()

cfg = load_config(args.config)
registry.load_builtins()
first = registry.build("loader", cfg.loader.name, cfg.loader.params)
retry = registry.build("loader", cfg.loader.name, cfg.loader.params)
retry.request = {**retry.request, "disable_cache": True}  # 요청이 달라 원본도 따로 저장된다

_, rows = load_tables(cfg.data.resolve("metadata"))
files = {r["doc_id"]: cfg.data.resolve("raw_pdf") / r["file"] for r in rows}
for doc_id, _, _ in SAMPLE:
    if first.cost(files[doc_id], 1):  # 첫 결과가 없으면 문서 전체를 새로 요청하게 되므로 막는다
        sys.exit(f"{doc_id}: 전체 실행 결과가 없어 비교할 수 없음")

credits = len(SAMPLE) * retry.price_per_page
print(f"[예상 비용] 최대 {credits}크레딧 ({len(SAMPLE)}쪽, 캐시 끔)")
if credits > args.max_credits:
    sys.exit(f"한도를 넘어 실행하지 않음. 실행하려면 --max-credits {credits}")

out = cfg.data.resolve("parsed") / "_retry_llamaparse"
out.mkdir(parents=True, exist_ok=True)
for doc_id, page, content in SAMPLE:
    path = files[doc_id]
    with pymupdf.open(path) as pdf:
        base = pdf[page - 1].get_text()
    before = first.load(path)[page - 1].text
    after = retry.load_pages(path, [page])[0].text  # 오류가 나면 여기서 멈춘다
    (out / f"{doc_id}_p{page}.md").write_text(
        f"빠졌던 내용: {content}\n\n===== 다시 읽은 결과 =====\n\n{after}"
        f"\n\n===== 첫 결과 =====\n\n{before}\n\n===== pymupdf =====\n\n{base}",
        encoding="utf-8",
    )
    scores = confidence(first.fetch(path), page), confidence(retry.fetch(path, [page]), page)
    print(
        f"{doc_id:<6} {page:>3}쪽  빠진 글자 {missing(base, before):>4} → {missing(base, after):>4}"
        f"  신뢰도 {scores[0]} → {scores[1]}  결과 {'같음' if before == after else '다름'}  {content}",
        flush=True,
    )
print(f"[저장] {out}")
