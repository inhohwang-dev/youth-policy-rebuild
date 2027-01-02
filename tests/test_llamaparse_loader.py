"""LlamaParse 로더: 중복 과금 방지와 쪽 조립. 가짜 클라이언트를 써서 API를 부르지 않는다."""

import json
from types import SimpleNamespace as NS

import pymupdf
import pytest

from youth_rag.loaders.llamaparse_loader import LlamaParseLoader
from youth_rag.loaders.paid import RequestRejected


class FakeClient:
    """실제 클라이언트에서 로더가 쓰는 부분만 흉내 낸다. created = 과금되는 요청 수."""

    def __init__(self, n_pages=2, create_error=None, wait_error=None, failed_page=None):
        self.created, self.retries, self.requests = 0, None, []
        self.create_error, self.wait_error = create_error, wait_error
        self.n_pages, self.failed_page = n_pages, failed_page
        self.files = NS(create=lambda file, purpose: NS(id="file-1"))
        self.parsing = self

    def with_options(self, max_retries):
        self.retries = max_retries
        return self

    def create(self, **request):
        self.created += 1
        self.requests.append(request)
        if self.create_error:
            raise self.create_error
        return NS(id="job-1")

    def wait_for_completion(self, job_id, timeout):
        if self.wait_error:
            raise self.wait_error

    def get(self, job_id, expand):
        pages = [
            {
                "page_number": n,
                "success": n != self.failed_page,
                "markdown": f"본문 {n}",
                "header": "서울특별시 공고 제1호" if n == 1 else None,
                "footer": f"- {n} -",
            }
            for n in range(1, self.n_pages + 1)
        ]
        return NS(model_dump=lambda mode: {"job": {"id": job_id}, "markdown": {"pages": pages}})


@pytest.fixture
def pdf(tmp_path):
    path = tmp_path / "T01-1_시험공고.pdf"
    doc = pymupdf.open()
    doc.new_page()
    doc.new_page()
    doc.save(path)
    return path


@pytest.fixture
def make(tmp_path):
    return lambda client, **kw: LlamaParseLoader(raw_dir=tmp_path / "raw", client=client, **kw)


def test_header_and_footer_are_kept(make, pdf):
    pages = make(FakeClient()).load(pdf)
    assert [p.page for p in pages] == [1, 2]
    assert pages[0].text == "서울특별시 공고 제1호\n\n본문 1\n\n- 1 -"


def test_second_load_does_not_call_api(make, pdf):
    client = FakeClient()
    assert make(client).load(pdf) == make(client).load(pdf)
    assert client.created == 1
    assert client.retries == 0  # 라이브러리의 자동 재요청을 껐다


def test_interrupted_wait_resumes_same_job(make, pdf):
    with pytest.raises(TimeoutError):
        make(FakeClient(wait_error=TimeoutError())).load(pdf)
    later = FakeClient()
    assert len(make(later).load(pdf)) == 2
    assert later.created == 0


def test_lost_response_is_not_sent_again(make, pdf):
    with pytest.raises(ConnectionError):
        make(FakeClient(create_error=ConnectionError())).load(pdf)
    later = FakeClient()
    with pytest.raises(RuntimeError, match="이미 과금됐을 수 있으니"):
        make(later).load(pdf)
    assert later.created == 0


@pytest.mark.parametrize(("status", "can_retry"), [(402, True), (429, True), (500, False)])
def test_rejected_request_can_be_sent_again(make, pdf, status, can_retry):
    llama_cloud = pytest.importorskip("llama_cloud")
    httpx = pytest.importorskip("httpx")
    response = httpx.Response(status, request=httpx.Request("POST", "http://x"))
    error = llama_cloud.APIStatusError("거절", response=response, body=None)
    with pytest.raises((llama_cloud.APIStatusError, RequestRejected)):
        make(FakeClient(create_error=error)).load(pdf)
    assert (make(FakeClient()).cost(pdf, 2) > 0) is can_retry


def test_failed_page_is_reported_and_response_kept(make, pdf, tmp_path):
    client = FakeClient(failed_page=2)
    for _ in range(2):
        with pytest.raises(RuntimeError, match=r"처리하지 못한 쪽: \[2\]"):
            make(client).load(pdf)
    assert client.created == 1


def test_cost_counts_only_new_requests(make, pdf):
    loader = make(FakeClient())
    assert loader.cost(pdf, 2) == 6  # cost_effective 3크레딧 x 2쪽
    loader.load(pdf)
    assert loader.cost(pdf, 2) == 0


def test_page_selection_is_separate_from_full_run(make, pdf):
    client = FakeClient()
    loader = make(client)
    assert [p.page for p in loader.load_pages(pdf, [2])] == [2]
    assert client.requests[0]["page_ranges"] == {"target_pages": "2"}
    assert loader.cost(pdf, 2) == 6


def test_request_is_pinned_and_valid(make, pdf):
    with pytest.raises(ValueError, match="고정"):
        make(FakeClient(), tier_version="latest")
    client = FakeClient()
    make(client).load(pdf)
    request = client.requests[0]
    assert (request["tier"], request["version"]) == ("cost_effective", "2026-12-01")
    json.dumps(request)
