"""Upstage 전체 실행 전 12쪽 시험. 설정이 맞는지 보려는 것이며 로더 성능 비교가 아니다.

사용: python scripts/try_upstage.py --max-cost 0.06
문제가 있던 쪽을 모아 12쪽짜리 PDF 하나로 만들어 보낸다. 10쪽을 넘겨야 묶음이 나뉘었을 때
쪽 번호가 맞는지 확인할 수 있다. 다시 실행하면 저장된 결과를 보여 주고 과금하지 않는다.
결과: data/parsed/_trial_upstage/*.md (Upstage 결과와 pymupdf 결과를 나란히 저장)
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
    ("P08-1", 54, "긴 상환표의 뒷부분이 남는가 (LlamaParse가 빠뜨림)"),
    ("P22-1", 84, "동의서 내용이 남는가 (LlamaParse가 빠뜨림)"),
]

ap = argparse.ArgumentParser()
ap.add_argument("--config", default="configs/experiments/loader_upstage.yaml")
ap.add_argument("--max-cost", type=float, default=0)
args = ap.parse_args()

cfg = load_config(args.config)
registry.load_builtins()
loader = registry.build("loader", cfg.loader.name, cfg.loader.params)
_, rows = load_tables(cfg.data.resolve("metadata"))
files = {r["doc_id"]: cfg.data.resolve("raw_pdf") / r["file"] for r in rows}
out = cfg.data.resolve("parsed") / "_trial_upstage"
out.mkdir(parents=True, exist_ok=True)

sample = out / "trial_sample.pdf"
if not sample.exists():  # 다시 만들면 파일 내용이 달라져 새 요청이 된다
    with pymupdf.open() as merged:
        for doc_id, page, _ in SAMPLE:
            with pymupdf.open(files[doc_id]) as pdf:
                merged.insert_pdf(pdf, from_page=page - 1, to_page=page - 1)
        merged.save(sample)

cost = round(loader.cost(sample, len(SAMPLE)), 3)
print(f"[예상 비용] {cost:g}{loader.unit} ({len(SAMPLE)}쪽, 부가세 별도)")
if cost > args.max_cost:
    sys.exit(f"한도를 넘어 실행하지 않음. 실행하려면 --max-cost {cost:g}")


def letters(text: str) -> Counter:
    return Counter(re.findall(r"[가-힣0-9]", text))


pages = loader.load(sample)
with pymupdf.open(sample) as pdf:
    bases = [p.get_text() for p in pdf]
for (doc_id, page, question), result, base in zip(SAMPLE, pages, bases, strict=True):
    lost = sum((letters(base) - letters(result.text)).values())
    (out / f"{doc_id}_p{page}.md").write_text(
        f"확인할 점: {question}\n\n===== Upstage =====\n\n{result.text}\n\n===== pymupdf =====\n\n{base}",
        encoding="utf-8",
    )
    print(
        f"{doc_id:<9} {page:>3}쪽  글자 {len(result.text):>5}  pymupdf 대비 빠진 글자 {lost:>4}  {question}"
    )
print(f"[저장] {out}")
