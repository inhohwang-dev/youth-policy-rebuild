"""docling 로더의 쪽 처리와 실패 판정. docling을 설치하지 않고 가짜 변환 결과로 확인한다."""

from types import SimpleNamespace as NS

import pytest

from youth_rag.loaders.docling_loader import DoclingLoader


def make_loader(status, n_pages=3):
    document = NS(
        export_to_markdown=lambda page_no, **_: {1: "## 공고", 3: "- 신청"}.get(page_no, "")
    )
    result = NS(
        status=NS(value=status),
        errors=[NS(error_message="2쪽 실패")],
        document=document,
        input=NS(page_count=n_pages),
    )
    loader = object.__new__(DoclingLoader)  # __init__은 docling이 있어야 한다
    loader.converter = NS(convert=lambda path: result)
    loader.layers = set()
    return loader


def test_keeps_every_page_of_input(tmp_path):
    pages = make_loader("success").load(tmp_path / "T01-1.pdf")
    assert [(p.page, p.text) for p in pages] == [(1, "## 공고"), (2, ""), (3, "- 신청")]


def test_partial_success_is_an_error(tmp_path):
    with pytest.raises(RuntimeError, match="partial_success.*2쪽 실패"):
        make_loader("partial_success").load(tmp_path / "T01-1.pdf")
