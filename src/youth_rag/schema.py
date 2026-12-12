"""부품끼리 주고받는 공통 자료형.

모든 부품은 이 자료형만 주고받는다. 구현체(pymupdf·docling, chroma·faiss 등)를 바꿔도
앞뒤 부품이 영향을 받지 않게 하는 약속이다.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class Document:
    """로더가 만든 문서 한 쪽(page). metadata에는 documents.csv의 문서 정보를 붙인다."""
    doc_id: str
    page: int
    text: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class Chunk:
    """청커가 만든 검색 단위. metadata는 docs/METADATA_SCHEMA.md 4장의 청크 메타데이터를 따른다."""
    chunk_id: str
    doc_id: str
    text: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class ScoredChunk:
    """검색·재정렬 결과. stage는 점수를 매긴 단계(retriever, reranker 등)."""
    chunk: Chunk
    score: float
    stage: str = ""


@dataclass
class Answer:
    """질의응답 결과. Streamlit 화면과 평가 스크립트가 같은 형태를 쓴다."""
    question: str
    text: str
    contexts: list[ScoredChunk] = field(default_factory=list)
    conditions: dict[str, Any] = field(default_factory=dict)   # 질문에서 추출한 조건
    filters: dict[str, Any] = field(default_factory=dict)      # 실제 적용한 hard/soft 필터
    timings: dict[str, float] = field(default_factory=dict)    # 단계별 소요 시간(초)
