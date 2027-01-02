"""LlamaParse 전체 실행 전 10쪽 시험. 설정이 맞는지 보려는 것이며 로더 성능 비교가 아니다.

사용: python scripts/try_llamaparse.py --max-credits 30
결과: data/parsed/_trial_llamaparse/*.md (LlamaParse 결과와 pymupdf 결과를 나란히 저장)
같은 쪽은 다시 실행해도 과금되지 않는다.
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

# 문서 번호, 쪽, 확인할 점
SAMPLE = [
    ("P23-1", 1, "머리말의 공고 번호가 남는가"),
    ("P36-1", 5, "띄어쓰기가 살아 있는가"),
    ("P10-1", 4, "한 면에 두 쪽: 좌우 글이 섞이지 않는가"),
    ("P09-1", 2, "일정 그림 안의 날짜가 남는가"),
    ("P09-2", 3, "글자가 없는 이미지 쪽을 읽는가"),
    ("P01-2", 21, "옆면 탭(수급자격)이 본문에 섞이는가"),
    ("P20-1", 1, "겹친 제목 글자를 어떻게 처리하는가"),
    ("P08-1", 6, "개조식 기호(ㅇ, *)가 남는가"),
    ("P24-2", 1, "병합된 표의 금액이 맞는가"),
    ("P25·26-1", 210, "복잡한 표의 칸이 맞는가"),
]

ap = argparse.ArgumentParser()
ap.add_argument("--config", default="configs/experiments/loader_llamaparse.yaml")
ap.add_argument("--max-credits", type=float, default=0)
args = ap.parse_args()

cfg = load_config(args.config)
registry.load_builtins()
loader = registry.build("loader", cfg.loader.name, cfg.loader.params)
credits = len(SAMPLE) * loader.price_per_page
print(f"[예상 비용] 최대 {credits}크레딧 ({len(SAMPLE)}쪽, {loader.request['tier']})")
if credits > args.max_credits:
    sys.exit(f"한도를 넘어 실행하지 않음. 실행하려면 --max-credits {credits}")

_, rows = load_tables(cfg.data.resolve("metadata"))
files = {r["doc_id"]: cfg.data.resolve("raw_pdf") / r["file"] for r in rows}
out = cfg.data.resolve("parsed") / "_trial_llamaparse"
out.mkdir(parents=True, exist_ok=True)


def letters(text: str) -> Counter:
    return Counter(re.findall(r"[가-힣0-9]", text))


for doc_id, page, question in SAMPLE:
    text = loader.load_pages(files[doc_id], [page])[0].text  # 오류가 나면 여기서 멈춘다
    with pymupdf.open(files[doc_id]) as pdf:
        base = pdf[page - 1].get_text()
    missing = sum((letters(base) - letters(text)).values())
    (out / f"{doc_id}_p{page}.md").write_text(
        f"확인할 점: {question}\n\n===== LlamaParse =====\n\n{text}\n\n===== pymupdf =====\n\n{base}",
        encoding="utf-8",
    )
    print(
        f"{doc_id:<9} {page:>3}쪽  글자 {len(text):>5}  pymupdf 대비 빠진 글자 {missing:>4}  {question}",
        flush=True,
    )
print(f"[저장] {out}")
