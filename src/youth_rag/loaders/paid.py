"""유료 API 로더의 공통 부분. 같은 문서를 두 번 과금하지 않는 것을 가장 먼저 지킨다.

raw_dir에 문서마다 두 파일을 남긴다.
- {이름}_{key}.job.json : 작업 번호. 중간에 끊기면 새로 요청하지 않고 이 작업의 결과를 받는다
- {이름}_{key}.json     : 서버가 준 응답 원본. 있으면 API를 부르지 않는다
key는 PDF 내용과 요청 설정으로 만든다. 글을 조립하는 방법은 key에 없으므로 나중에 바꿔도 다시 과금되지 않는다.
"""

from __future__ import annotations

import hashlib
import json
import os
from abc import abstractmethod
from pathlib import Path

import pymupdf

from youth_rag.loaders.base import BaseLoader
from youth_rag.schema import Document
from youth_rag.utils.hashing import stable_hash
from youth_rag.utils.paths import ROOT


class RequestRejected(RuntimeError):
    """서버가 요청을 거절함. 작업이 만들어지지 않아 과금되지 않는다."""


class PaidLoader(BaseLoader):
    unit: str  # 비용 단위 (크레딧, 달러)

    def __init__(self, request: dict, price_per_page: float, raw_dir: str) -> None:
        self.request = request
        self.price_per_page = price_per_page
        self.raw_dir = ROOT / raw_dir

    # ---------- 구현체가 채울 부분 ----------

    @abstractmethod
    def _submit(self, path: Path, pages: list[int] | None) -> str:
        """요청을 한 번만 보내고 작업 번호를 돌려준다. 거절되면 RequestRejected."""

    @abstractmethod
    def _collect(self, job_id: str) -> dict:
        """작업이 끝날 때까지 기다려 응답 원본을 돌려준다."""

    @abstractmethod
    def _page_texts(self, response: dict, pages: list[int]) -> list[str]:
        """응답 원본 → 쪽별 글. 처리하지 못한 쪽이 있으면 RuntimeError."""

    # ---------- 공통 ----------

    def load(self, path: Path) -> list[Document]:
        with pymupdf.open(path) as pdf:
            pages = list(range(1, pdf.page_count + 1))
        return self._documents(path, self.fetch(path), pages)

    def cost(self, path: Path, n_pages: int) -> float:
        raw, job = self._files(path)
        return 0 if raw.exists() or job.exists() else n_pages * self.price_per_page

    def fetch(self, path: Path, pages: list[int] | None = None) -> dict:
        """저장된 원본 → 진행 중이던 작업 → 새 요청 순서로 결과를 얻는다."""
        raw, job = self._files(path, pages)
        if raw.exists():
            return json.loads(raw.read_text(encoding="utf-8"))
        if job.exists():
            job_id = json.loads(job.read_text(encoding="utf-8"))["job_id"]
            if job_id is None:
                raise RuntimeError(
                    "요청을 보낸 뒤 응답을 받지 못했습니다. 이미 과금됐을 수 있으니 서비스의 "
                    f"작업 기록을 확인하고, 작업이 없으면 이 파일을 지운 뒤 다시 실행하세요: {job}"
                )
        else:
            _write_json(job, {"job_id": None})  # 요청 전에 남긴다. 응답이 끊겨도 다시 보내지 않는다
            try:
                job_id = self._submit(path, pages)
            except RequestRejected:
                job.unlink()
                raise
            _write_json(job, {"job_id": job_id})
        response = self._collect(job_id)
        _write_json(raw, response)
        return response

    def _documents(self, path: Path, response: dict, pages: list[int]) -> list[Document]:
        texts = self._page_texts(response, pages)
        return [Document(path.stem, n, t) for n, t in zip(pages, texts, strict=True)]

    def _files(self, path: Path, pages: list[int] | None = None) -> tuple[Path, Path]:
        pdf_hash = hashlib.sha256(path.read_bytes()).hexdigest()
        key = stable_hash({"pdf": pdf_hash, "request": self.request, "pages": pages})
        return (
            self.raw_dir / f"{path.stem}_{key}.json",
            self.raw_dir / f"{path.stem}_{key}.job.json",
        )


def api_key(name: str) -> str:
    """.env에서 키를 읽는다."""
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")
    if not (key := os.environ.get(name, "").strip()):
        raise RequestRejected(f".env에 {name}가 없음")
    return key


def _write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)
