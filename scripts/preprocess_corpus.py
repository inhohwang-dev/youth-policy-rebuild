"""저장된 로더 결과에 공통 정리를 적용하고, 내용이 보존됐는지 검사한다.

사용: python scripts/preprocess_corpus.py --config configs/experiments/loader_docling.yaml
      python scripts/preprocess_corpus.py --all     (data/parsed에 결과가 있는 로더 설정 전부)
로더를 다시 실행하지 않는다. 결과는 data/preprocessed/{id}/에 저장하고 매번 새로 만든다.

보존 검사: 정리 전 글자 = 정리 후 글자 + 지운 줄의 글자. 한글과 숫자를 모두 센다.
한 글자라도 맞지 않으면 그 쪽을 보여 주고 종료 코드 1로 끝난다.
"""

import argparse
import json
import re
import sys
from collections import Counter

import _bootstrap  # noqa: F401

from youth_rag import registry
from youth_rag.config import list_configs, load_config
from youth_rag.pipelines.parsing import META, read_pages, write_pages
from youth_rag.preprocessing.common import SYMBOLS


def letters(text: str) -> Counter:
    """태그를 뺀 한글·숫자. 태그 속성(rowspan="2")의 숫자는 내용이 아니다."""
    return Counter(re.findall(r"[가-힣0-9]", re.sub(r"</?[a-zA-Z][^<>]*>", " ", text)))


def run(cfg) -> list[str]:
    source = cfg.data.resolve("parsed") / cfg.parsed_id()
    target = cfg.data.resolve("preprocessed") / cfg.preprocessed_id()
    target.mkdir(parents=True, exist_ok=True)
    pre = registry.build("preprocessor", cfg.preprocessor.name, cfg.preprocessor.params)
    problems, rules = [], Counter()
    n_docs = n_pages = before = after = 0
    removed_lines = []
    for path in sorted(source.glob("*.jsonl")):
        pages = read_pages(path)
        cleaned = pre.process(pages)
        write_pages(target / path.name, cleaned)
        removed = getattr(pre, "removed", [])
        rules.update(r.rule for r in removed)
        removed_lines += [vars(r) for r in removed]
        for old, new in zip(pages, cleaned, strict=True):
            gone = sum((letters(r.text) for r in removed if r.page == old.page), Counter())
            if letters(old.text.translate(SYMBOLS)) != letters(new.text) + gone:
                problems.append(f"{old.doc_id} {old.page}쪽")
            before += len(old.text)
            after += len(new.text)
        n_docs += 1
        n_pages += len(pages)
    report = {"pages": n_pages, "chars_before": before, "chars_after": after, "removed": rules}
    (target / META).write_text(
        json.dumps({**report, "mismatched": problems}, ensure_ascii=False, indent=2), "utf-8"
    )
    with open(target / "_removed.jsonl", "w", encoding="utf-8", newline="\n") as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in removed_lines)
    print(
        f"{cfg.loader.name:<11} 문서 {n_docs}  {n_pages}쪽  글자 {before:,} → {after:,}  "
        f"지운 줄 {dict(rules)}  보존 검사 {'통과' if not problems else f'실패 {len(problems)}쪽'}",
        flush=True,
    )
    return [f"{cfg.loader.name}: {p}" for p in problems]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="configs/baseline.yaml")
    ap.add_argument("--all", action="store_true")
    args = ap.parse_args()
    registry.load_builtins()
    configs = [load_config(p) for p in list_configs()] if args.all else [load_config(args.config)]
    ready = {
        c.preprocessed_id(): c
        for c in configs
        if (c.data.resolve("parsed") / c.parsed_id() / META).exists()
    }
    if not ready:
        sys.exit("로더 결과가 없음. 먼저 scripts/parse_corpus.py를 실행하세요.")
    problems = [p for c in ready.values() for p in run(c)]
    if problems:
        sys.exit("[보존 검사 실패]\n" + "\n".join(problems[:30]))


if __name__ == "__main__":
    main()
