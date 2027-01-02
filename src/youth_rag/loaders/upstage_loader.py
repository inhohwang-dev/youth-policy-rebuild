"""Upstage Document Parse(유료 API) 로더. 중복 과금 방지는 paid.py를 따른다.

비동기 API를 쓴다: 요청 번호를 먼저 받고 결과가 30일 보관되어, 끊겨도 다시 과금되지 않는다.
문서는 10쪽씩 나뉘어 처리되고 묶음마다 결과 파일이 따로 온다.
"""

from __future__ import annotations

import time
from datetime import date
from pathlib import Path

import requests

from youth_rag.loaders.paid import PaidLoader, RequestRejected, api_key
from youth_rag.registry import register

BASE = "https://api.upstage.ai/v1/document-digitization"
# Standard 쪽당 달러, 부가세 별도 (2027-01-02 확인: https://www.upstage.ai/pricing/api)
PRICE, DISCOUNT_PRICE, DISCOUNT_UNTIL = 0.01, 0.005, date(2027, 2, 15)


@register("loader", "upstage")
class UpstageLoader(PaidLoader):
    version = 1
    packages = ()  # HTTP로 직접 부른다. 결과를 정하는 것은 model 버전이다
    unit = "달러"

    def __init__(
        self,
        model: str = "document-parse-260930",
        raw_dir: str = "data/raw/upstage",
        timeout: float = 3600,
        poll_seconds: float = 5,
        http=None,
    ) -> None:
        """model: 결과를 재현하도록 별칭(document-parse) 대신 날짜가 붙은 이름으로 고정."""
        if not model.rsplit("-", 1)[-1].isdigit():
            raise ValueError("model은 날짜로 고정해야 함 (예: document-parse-260930)")
        request = {
            "model": model,
            "mode": "standard",
            "ocr": "auto",
            "merge_multipage_tables": "false",  # 표를 합치면 쪽 번호가 틀어진다
            # 형식을 바꿀 때 다시 요청하지 않도록 모두 받아 둔다
            "output_formats": "['markdown', 'html', 'text']",
        }
        price = DISCOUNT_PRICE if date.today() <= DISCOUNT_UNTIL else PRICE
        super().__init__(request, price, raw_dir)
        self.timeout = timeout
        self.poll_seconds = poll_seconds
        self.http = http or requests

    def _submit(self, path: Path, pages: list[int] | None) -> str:
        headers = self._headers()
        with open(path, "rb") as f:
            # 파일 이름의 한글이 전송 중 깨질 수 있어 고정된 이름으로 보낸다
            response = self.http.post(
                f"{BASE}/async",
                headers=headers,
                files={"document": ("document.pdf", f, "application/pdf")},
                data=self.request,
                timeout=300,
            )
        if 400 <= response.status_code < 500:
            raise RequestRejected(
                f"Upstage가 요청을 거절함({response.status_code}): {response.text[:300]}"
            )
        response.raise_for_status()
        return response.json()["request_id"]

    def _collect(self, job_id: str) -> dict:
        deadline = time.monotonic() + self.timeout
        while True:
            response = self.http.get(
                f"{BASE}/requests/{job_id}", headers=self._headers(), timeout=60
            )
            response.raise_for_status()
            status = response.json()
            if status["status"] == "completed":
                break
            if status["status"] == "failed":
                raise RuntimeError(f"Upstage 작업 실패({job_id}): {status.get('failure_message')}")
            if time.monotonic() > deadline:
                raise TimeoutError(
                    f"Upstage 작업이 아직 끝나지 않음: {job_id}. 다시 실행하면 이어서 기다림"
                )
            time.sleep(self.poll_seconds)
        batches = []
        for b in status["batches"]:
            # 주소에 권한이 들어 있어 인증 머리글을 보내지 않는다
            result = self.http.get(b["download_url"], timeout=300)
            result.raise_for_status()
            batches.append(
                {**{k: b[k] for k in ("id", "start_page", "end_page")}, "result": result.json()}
            )
        return {"request_id": job_id, "model": status.get("model"), "batches": batches}

    def _page_texts(self, response: dict, pages: list[int]) -> list[str]:
        texts: dict[int, list[str]] = {}
        for b in response["batches"]:
            start, end = b["start_page"], b["end_page"]
            texts.update({n: [] for n in range(start, end + 1)})
            elements = b["result"]["elements"]
            # 묶음 안의 쪽 번호가 1부터 다시 시작하는지, 문서 전체 번호인지 값으로 판단한다
            relative = start > 1 and all(e["page"] <= end - start + 1 for e in elements)
            for e in elements:
                page = e["page"] + (start - 1 if relative else 0)
                if not start <= page <= end:
                    raise RuntimeError(f"Upstage 쪽 번호가 묶음({start}~{end})을 벗어남: {page}")
                texts[page].append(e["content"]["markdown"] or e["content"]["text"])
        bad = [n for n in pages if n not in texts]
        if bad:
            raise RuntimeError(f"Upstage가 처리하지 못한 쪽: {bad} (원본 응답은 저장됨)")
        return ["\n\n".join(t for t in texts[n] if t) for n in pages]

    @staticmethod
    def _headers() -> dict:
        return {"Authorization": f"Bearer {api_key('UPSTAGE_API_KEY')}"}
