"""PDF 추출만 실행. 사용: python scripts/parse_corpus.py --config configs/baseline.yaml [--force]

끝난 문서는 건너뛰므로, 중간에 멈춰도 다시 실행하면 이어서 한다.
문서별 쪽수를 documents.csv와 비교한다. 쪽수가 다르거나 읽지 못한 문서가 있으면 종료 코드 1로 끝난다.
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
ap.add_argument(
    "--max-cost", type=float, default=0, help="유료 로더가 새로 써도 되는 최대 비용 (크레딧·달러)"
)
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
raw_pdf = cfg.data.resolve("raw_pdf")

# 유료 로더는 예상 비용을 먼저 보여 주고, 허락한 한도를 넘으면 아무것도 보내지 않는다
cost = round(
    sum(
        store.loader.cost(raw_pdf / r["file"], int(r["pages"]))
        for d, r in docs.items()
        if d not in store.meta["docs"]
    ),
    3,
)
if cost:
    unit = store.loader.unit
    print(f"[예상 비용] 새로 들 비용 {cost:,g}{unit} / 허락한 한도 {args.max_cost:,g}{unit}")
if cost > args.max_cost:
    sys.exit(f"한도를 넘어 실행하지 않음. 실행하려면 --max-cost {cost:g}")

n_pages = n_empty = 0
problems = []
for doc_id, row in docs.items():
    try:
        pages = store.get(doc_id, raw_pdf / row["file"])
    except Exception as e:  # 한 문서를 못 읽어도 나머지는 계속한다 (이유는 _meta.json에 남는다)
        problems.append(f"{doc_id}: 읽지 못함 - {type(e).__name__}: {e}")
        print(f"{doc_id:<12} 읽지 못함", flush=True)
        if cost:  # 유료 로더는 같은 오류로 비용을 더 쓰지 않게 바로 멈춘다
            break
        continue
    empty = sum(not p.text.strip() for p in pages)
    n_pages += len(pages)
    n_empty += empty
    if len(pages) != int(row["pages"]):
        problems.append(f"{doc_id}: 추출 {len(pages)}쪽 / documents.csv {row['pages']}쪽")
    print(
        f"{doc_id:<12} {len(pages):>4}쪽  빈 쪽 {empty:>2}  {store.meta['docs'][doc_id]['seconds']:>7.2f}초",
        flush=True,
    )

seconds = sum(r["seconds"] for r in store.meta["docs"].values())
print(
    f"[합계] 문서 {len(store.meta['docs'])}/{len(docs)}개  {n_pages}쪽  빈 쪽 {n_empty}  추출 시간 {seconds:.1f}초"
)
print(f"[저장] {store.dir}")
if problems:
    sys.exit("[확인 필요]\n" + "\n".join(problems))
