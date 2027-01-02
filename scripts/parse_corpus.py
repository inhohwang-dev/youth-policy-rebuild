"""PDF 추출만 실행. 사용: python scripts/parse_corpus.py --config configs/baseline.yaml [--force]

문서별 쪽수를 documents.csv와 비교하고, 하나라도 다르면 종료 코드 1로 끝난다.
"""

import argparse
import sys

import _bootstrap  # noqa: F401

from youth_rag.config import load_config
from youth_rag.metadata.corpus import load_tables
from youth_rag.pipelines import check_ready
from youth_rag.pipelines.parsing import ParsedStore, StaleParsedError

ap = argparse.ArgumentParser()
ap.add_argument("--config", default="configs/baseline.yaml")
ap.add_argument("--force", action="store_true", help="저장된 결과를 지우고 다시 추출")
args = ap.parse_args()

cfg = load_config(args.config)
if problems := check_ready(cfg, ("loader",)):
    sys.exit("\n".join(problems))
try:
    store = ParsedStore.from_config(cfg, force=args.force)
except StaleParsedError as e:
    sys.exit(str(e))
print(f"[설정] {cfg.name}  parsed_id={cfg.parsed_id()}  {store.loader.fingerprint()}")

_, rows = load_tables(cfg.data.resolve("metadata"))
docs = {r["doc_id"]: r for r in rows}  # 공유 문서(정책 2개)는 한 번만 추출
n_pages = n_empty = 0
mismatched = []
for doc_id, row in docs.items():
    pages = store.get(doc_id, cfg.data.resolve("raw_pdf") / row["file"])
    empty = sum(not p.text.strip() for p in pages)
    n_pages += len(pages)
    n_empty += empty
    if len(pages) != int(row["pages"]):
        mismatched.append(f"{doc_id}: 추출 {len(pages)}쪽 / documents.csv {row['pages']}쪽")
    print(
        f"{doc_id:<12} {len(pages):>4}쪽  빈 쪽 {empty:>2}  {store.meta['docs'][doc_id]['seconds']:>7.2f}초"
    )

seconds = sum(store.meta["docs"][d]["seconds"] for d in docs)
print(f"[합계] 문서 {len(docs)}개  {n_pages}쪽  빈 쪽 {n_empty}  추출 시간 {seconds:.1f}초")
print(f"[저장] {store.dir}")
if mismatched:
    sys.exit("[쪽수 불일치]\n" + "\n".join(mismatched))
