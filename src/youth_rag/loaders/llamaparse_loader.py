"""LlamaParse(유료 API) 로더. 중복 과금 방지는 paid.py를 따른다."""

from __future__ import annotations

from pathlib import Path

from youth_rag.loaders.paid import PaidLoader, RequestRejected, api_key
from youth_rag.registry import register
from youth_rag.schema import Document

# 쪽당 크레딧 (2027-01-02 확인: https://developers.llamaindex.ai/llamaparse/general/pricing/)
CREDITS = {"fast": 1, "cost_effective": 3, "agentic": 10, "agentic_plus": 25}
# 표는 items에 HTML·마크다운·CSV로 모두 들어 있어, 표 형식을 바꿀 때 다시 요청하지 않아도 된다
EXPAND = ["markdown", "text", "items", "metadata", "job_metadata", "usage"]


@register("loader", "llamaparse")
class LlamaParseLoader(PaidLoader):
    version = 1
    packages = ("llama-cloud",)
    unit = "크레딧"

    def __init__(
        self,
        tier: str = "cost_effective",
        tier_version: str = "2026-12-01",
        raw_dir: str = "data/raw/llamaparse",
        timeout: float = 3600,
        client=None,
    ) -> None:
        """tier_version: 결과를 재현하도록 latest 대신 날짜로 고정. timeout: 문서 1개를 기다리는 시간(초)."""
        if tier not in CREDITS:
            raise ValueError(f"알 수 없는 tier: {tier!r} (가능: {', '.join(CREDITS)})")
        if tier_version == "latest":
            raise ValueError("tier_version은 날짜로 고정해야 함 (latest는 결과를 재현할 수 없음)")
        request = {
            "tier": tier,
            "version": tier_version,
            "processing_options": {"ocr_parameters": {"languages": ["ko", "en"]}},
            "output_options": {
                "images_to_save": [],
                # 표를 합치면 뒤쪽 표가 앞쪽으로 옮겨져 쪽 번호가 틀어진다
                "markdown": {"tables": {"merge_continued_tables": False}},
            },
            # 일부 쪽이 실패해도 나머지 결과는 받는다. 실패한 쪽은 _page_texts에서 찾는다
            "processing_control": {"job_failure_conditions": {"allowed_page_failure_ratio": 1.0}},
        }
        super().__init__(request, CREDITS[tier], raw_dir)
        self.timeout = timeout
        self._client = client

    def load_pages(self, path: Path, pages: list[int]) -> list[Document]:
        """일부 쪽만 읽는다 (전체 실행 전 시험용)."""
        return self._documents(path, self.fetch(path, pages), pages)

    def _submit(self, path: Path, pages: list[int] | None) -> str:
        client = self.client
        from llama_cloud import APIStatusError

        request = dict(self.request)
        if pages:
            request["page_ranges"] = {"target_pages": ",".join(map(str, pages))}
        try:
            file_id = client.files.create(file=path, purpose="parse").id
            # 라이브러리는 기본으로 5번까지 다시 보낸다. 중복 과금을 막으려고 끈다
            job = client.with_options(max_retries=0).parsing.create(file_id=file_id, **request)
        except APIStatusError as e:
            if e.status_code < 500:
                raise RequestRejected(f"LlamaParse가 요청을 거절함({e.status_code}): {e}") from e
            raise
        return job.id

    def _collect(self, job_id: str) -> dict:
        self.client.parsing.wait_for_completion(job_id, timeout=self.timeout)
        return self.client.parsing.get(job_id, expand=EXPAND).model_dump(mode="json")

    def _page_texts(self, response: dict, pages: list[int]) -> list[str]:
        results = {p["page_number"]: p for p in response["markdown"]["pages"]}
        bad = [n for n in pages if not results.get(n, {}).get("success")]
        if bad:
            raise RuntimeError(f"LlamaParse가 처리하지 못한 쪽: {bad} (원본 응답은 저장됨)")
        return [_page_text(results[n]) for n in pages]

    @property
    def client(self):
        if self._client is None:
            try:
                from llama_cloud import LlamaCloud
            except ImportError as e:
                raise RequestRejected(
                    "llama-cloud가 설치되지 않음: pip install -e .[llamaparse]"
                ) from e
            self._client = LlamaCloud(api_key=api_key("LLAMA_CLOUD_API_KEY"))
        return self._client


def _page_text(page: dict) -> str:
    """머리말·꼬리말은 본문과 따로 온다. 공고 번호 등이 빠지지 않게 합친다."""
    body = page["markdown"]
    header, footer = (page.get("header") or "").strip(), (page.get("footer") or "").strip()
    parts = [header if header not in body else "", body, footer if footer not in body else ""]
    return "\n\n".join(p for p in parts if p)
