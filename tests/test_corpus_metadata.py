"""청크 메타데이터 변환 (빈 값 처리). 실제 data/raw/metadata가 있으면 54행 전부 변환되는지도 확인."""

import pytest

from youth_rag.metadata.corpus import HARD, SOFT, chunk_metadata, load_tables
from youth_rag.utils.paths import ROOT


def test_empty_values():
    m = chunk_metadata(
        {"doc_id": "P01-1", "version": "2026", "version_status": "latest"},
        {"plcyNo": "1", "age_min": "", "age_max": "34", "meta_conflict": "N"},
    )
    assert m["age_min"] == -1 and m["age_max"] == 34 and m["version"] == 2026
    assert m["scope"] == "" and None not in m.values()


META = ROOT / "data" / "raw" / "metadata"


@pytest.mark.skipif(not (META / "documents.csv").exists(), reason="data/ 없음 (git 제외)")
def test_real_corpus_rows():
    policies, docs = load_tables(META)
    assert (len(policies), len(docs)) == (36, 54)
    metas = [chunk_metadata(d, policies[d["plcyNo"]]) for d in docs]
    assert all(set(HARD) | set(SOFT) <= m.keys() for m in metas)
    assert sum(m["version_status"] == "past" for m in metas) == 8
    assert sum(m["meta_conflict"] == "Y" for m in metas) == 1
