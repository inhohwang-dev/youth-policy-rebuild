"""색인: data/raw/pdf → data/parsed/{loader}/ → data/chunks/{chunk_id}/ → artifacts/indexes/{index_id}/

구현체가 아직 없어 실제 실행 검증은 4번 작업(베이스라인 구현)에서 한다.
공유 문서(일상돌봄, documents.csv 2행)는 문서 행마다 청크를 따로 만든다(정책별 plcyNo를 붙이기 위함, 잠정).
"""

from __future__ import annotations

import json
from dataclasses import asdict

from youth_rag import registry
from youth_rag.config import RAGConfig, dump_config
from youth_rag.metadata.corpus import chunk_metadata, load_tables
from youth_rag.pipelines.readiness import INDEX_PARTS, PipelineNotReady, check_ready
from youth_rag.schema import Document
from youth_rag.utils.timing import Timer


def build_index(cfg: RAGConfig) -> dict:
    problems = check_ready(cfg, INDEX_PARTS)
    if problems:
        raise PipelineNotReady(problems)

    loader = registry.build("loader", cfg.loader.name, cfg.loader.params)
    pre = registry.build("preprocessor", cfg.preprocessor.name, cfg.preprocessor.params)
    chunker = registry.build("chunker", cfg.chunker.name, cfg.chunker.params)
    embedder = registry.build("embedder", cfg.embedder.name, cfg.embedder.params)
    store = registry.build("vectorstore", cfg.vectorstore.name, cfg.vectorstore.params)

    policies, doc_rows = load_tables(cfg.data.resolve("metadata"))
    parsed_dir = cfg.data.resolve("parsed") / cfg.parsed_id()
    chunk_dir = cfg.data.resolve("chunks") / cfg.chunk_id()
    index_dir = cfg.data.resolve("indexes") / cfg.index_id()
    for d in (parsed_dir, chunk_dir, index_dir):
        d.mkdir(parents=True, exist_ok=True)

    timer, all_chunks = Timer(), []
    with timer.step("parse+chunk"):
        for row in doc_rows:
            pages = _load_cached(
                loader,
                cfg.data.resolve("raw_pdf") / row["file"],
                parsed_dir / f"{row['doc_id']}.jsonl",
            )
            meta = chunk_metadata(row, policies[row["plcyNo"]])
            docs = [
                Document(row["doc_id"], p.page, p.text, {**meta, "page": p.page}) for p in pages
            ]
            all_chunks += chunker.split(pre.process(docs))
    with timer.step("embed"):
        vectors = embedder.embed_documents([c.text for c in all_chunks])
    with timer.step("store"):
        store.add(all_chunks, vectors)
        store.save(index_dir)

    with open(chunk_dir / "chunks.jsonl", "w", encoding="utf-8") as f:
        for c in all_chunks:
            f.write(json.dumps(asdict(c), ensure_ascii=False) + "\n")
    (index_dir / "config.yaml").write_text(dump_config(cfg), encoding="utf-8")
    return {"chunks": len(all_chunks), "index_dir": str(index_dir), "timings": timer.timings}


def _load_cached(loader, pdf_path, cache_path) -> list[Document]:
    """같은 로더로 이미 파싱한 문서는 data/parsed/{loader}/에서 다시 읽는다."""
    if cache_path.exists():
        return [
            Document(**json.loads(line))
            for line in cache_path.read_text(encoding="utf-8").splitlines()
        ]
    pages = loader.load(pdf_path)
    cache_path.write_text(
        "\n".join(json.dumps(asdict(p), ensure_ascii=False) for p in pages), encoding="utf-8"
    )
    return pages
