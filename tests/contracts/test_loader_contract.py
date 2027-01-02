"""등록된 로더가 지켜야 하는 약속. 새 로더를 등록하면 자동으로 같은 시험을 받는다.

llamaparse·upstage는 실행하면 과금되므로 제외하고, 각자의 테스트에서 가짜 응답으로 확인한다.
"""

import pymupdf
import pytest

from youth_rag import registry

registry.load_builtins()


@pytest.fixture(scope="module")
def pdf(tmp_path_factory):
    """글 → 빈 쪽 → 글 3쪽짜리 가짜 공고."""
    path = tmp_path_factory.mktemp("pdf") / "T01-1_시험공고.pdf"
    doc = pymupdf.open()
    for text in ("청년 시험수당 공고", "", "신청기간 2026년 6월"):
        page = doc.new_page()
        if text:
            page.insert_text((72, 72), text, fontname="korea")
    doc.save(path)
    return path


def _params():
    # docling은 모델을 내려받아 PR CI에서 제외한다 (PC에서만 실행)
    return [
        pytest.param(name, marks=pytest.mark.slow) if name == "docling" else name
        for name in registry.available("loader")
        if name not in ("llamaparse", "upstage")
    ]


@pytest.fixture(params=_params(), scope="module")
def loader(request):
    if request.param == "docling":
        pytest.importorskip("docling")
    return registry.build("loader", request.param)


def test_pages_numbered_from_one_and_empty_page_kept(loader, pdf):
    pages = loader.load(pdf)
    assert [p.page for p in pages] == [1, 2, 3]
    assert not pages[1].text.strip()


def test_text_belongs_to_its_page(loader, pdf):
    pages = loader.load(pdf)
    assert "청년" in pages[0].text and "2026" not in pages[0].text
    assert "2026" in pages[2].text


def test_same_input_same_output(loader, pdf):
    assert loader.load(pdf) == loader.load(pdf)


def test_fingerprint_records_library_version(loader):
    fp = loader.fingerprint()
    assert fp["version"] >= 1
    assert fp["packages"] and all(fp["packages"].values())
