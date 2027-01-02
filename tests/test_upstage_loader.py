"""Upstage 로더: 중복 과금 방지, 10쪽 묶음 합치기. 가짜 HTTP를 써서 API를 부르지 않는다."""

from types import SimpleNamespace as NS

import pymupdf
import pytest
import requests

from youth_rag.loaders.paid import RequestRejected
from youth_rag.loaders.upstage_loader import UpstageLoader


class FakeHttp:
    """posts = 과금되는 요청 수. relative: 묶음 안의 쪽 번호가 1부터 다시 시작하는지."""

    def __init__(
        self, n_pages=12, relative=True, post_status=202, post_error=None, final="completed"
    ):
        self.posts, self.n_pages, self.relative = 0, n_pages, relative
        self.post_status, self.post_error, self.final = post_status, post_error, final
        self.polls, self.data = 0, None

    def post(self, url, headers, files, data, timeout):
        self.posts += 1
        self.data = data
        if self.post_error:
            raise self.post_error
        return self._response({"request_id": "r1"}, self.post_status)

    def get(self, url, headers=None, timeout=None):
        if "/requests/" in url:
            self.polls += 1
            status = self.final if self.polls > 1 else "started"
            starts = range(1, self.n_pages + 1, 10)
            return self._response(
                {
                    "status": status,
                    "failure_message": "깨진 파일",
                    "batches": [
                        {
                            "id": i,
                            "start_page": s,
                            "end_page": min(s + 9, self.n_pages),
                            "download_url": f"http://x/{s}",
                        }
                        for i, s in enumerate(starts)
                    ],
                }
            )
        assert headers is None  # 내려받기 주소에는 API 키를 보내지 않는다
        start = int(url.rsplit("/", 1)[1])
        pages = range(start, min(start + 9, self.n_pages) + 1)
        elements = [
            {
                "page": p - (start - 1 if self.relative else 0),
                "category": c,
                "content": {"markdown": f"{c} {p}", "text": "", "html": ""},
            }
            for p in pages
            if p != 3  # 3쪽은 빈 쪽
            for c in ("header", "paragraph")
        ]
        return self._response({"elements": elements})

    @staticmethod
    def _response(body, status=200):
        def raise_for_status():
            if status >= 400:
                raise requests.HTTPError(str(status))

        return NS(
            status_code=status, text="사유", json=lambda: body, raise_for_status=raise_for_status
        )


@pytest.fixture
def pdf(tmp_path):
    path = tmp_path / "T01-1_시험공고.pdf"
    doc = pymupdf.open()
    for _ in range(12):
        doc.new_page()
    doc.save(path)
    return path


@pytest.fixture
def make(tmp_path, monkeypatch):
    monkeypatch.setenv("UPSTAGE_API_KEY", "test")
    return lambda http: UpstageLoader(raw_dir=tmp_path / "raw", http=http, poll_seconds=0)


@pytest.mark.parametrize("relative", [True, False])
def test_batches_are_joined_by_document_page(make, pdf, relative):
    pages = make(FakeHttp(relative=relative)).load(pdf)
    assert [p.page for p in pages] == list(range(1, 13))
    assert pages[0].text == "header 1\n\nparagraph 1"
    assert pages[2].text == ""
    assert pages[11].text == "header 12\n\nparagraph 12"


def test_second_load_does_not_call_api(make, pdf):
    http = FakeHttp()
    assert make(http).load(pdf) == make(http).load(pdf)
    assert http.posts == 1


def test_lost_response_is_not_sent_again(make, pdf):
    with pytest.raises(requests.ConnectionError):
        make(FakeHttp(post_error=requests.ConnectionError())).load(pdf)
    later = FakeHttp()
    with pytest.raises(RuntimeError, match="이미 과금됐을 수 있으니"):
        make(later).load(pdf)
    assert later.posts == 0


@pytest.mark.parametrize(("status", "error"), [(401, RequestRejected), (500, requests.HTTPError)])
def test_only_rejected_request_can_be_sent_again(make, pdf, status, error):
    with pytest.raises(error):
        make(FakeHttp(post_status=status)).load(pdf)
    assert (make(FakeHttp()).cost(pdf, 12) > 0) is (status == 401)


def test_failed_job_is_reported_without_new_request(make, pdf):
    for _ in range(2):
        http = FakeHttp(final="failed")
        with pytest.raises(RuntimeError, match="깨진 파일"):
            make(http).load(pdf)
    assert http.posts == 0


def test_model_must_be_pinned():
    with pytest.raises(ValueError, match="고정"):
        UpstageLoader(model="document-parse")
