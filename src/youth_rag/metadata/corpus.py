"""data/raw/metadata의 정책 표·문서 표 → 청크 메타데이터 (docs/METADATA_SCHEMA.md 4장).

벡터 DB에는 필터에 쓰는 값만 넣고, 나머지는 plcyNo·doc_id로 두 표에서 조회한다.
벡터 DB는 None을 받지 않는 경우가 많아 빈 나이는 -1, 빈 문자열은 ""로 넣는다(-1·""는 '제한 없음' = 통과).
"""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

HARD = ("plcyNo", "lclsfNm", "scope", "version", "version_status")
SOFT = (
    "mclsfNm",
    "doc_role",
    "apply_status_asof",
    "aplyPrdSeCd",
    "age_min",
    "age_max",
    "meta_conflict",
)
LINK = ("doc_id", "policy_id")
INT_FIELDS = ("version", "age_min", "age_max")


def read_csv(path: Path) -> list[dict[str, str]]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def load_tables(metadata_dir: Path) -> tuple[dict[str, dict], list[dict]]:
    """(plcyNo → 정책 행, 문서 행 목록). 문서 행은 문서 × 정책이라 공유 문서는 여러 행."""
    policies = {r["plcyNo"]: r for r in read_csv(metadata_dir / "policies.csv")}
    docs = read_csv(metadata_dir / "documents.csv")
    return policies, docs


def chunk_metadata(doc_row: dict[str, str], policy_row: dict[str, str]) -> dict[str, Any]:
    """문서 행 1개 + 정책 행 1개 → 청크에 붙일 메타데이터(page는 청커가 추가)."""
    merged = {**policy_row, **doc_row}
    out: dict[str, Any] = {}
    for k in (*LINK, *HARD, *SOFT):
        v = (merged.get(k) or "").strip()
        out[k] = (int(v) if v else -1) if k in INT_FIELDS else v
    return out
