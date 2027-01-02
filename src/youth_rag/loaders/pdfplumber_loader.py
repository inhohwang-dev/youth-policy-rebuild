from pathlib import Path

import pdfplumber

from youth_rag.loaders.base import BaseLoader
from youth_rag.registry import register
from youth_rag.schema import Document


@register("loader", "pdfplumber")
class PdfplumberLoader(BaseLoader):
    """pdfplumber 기본 출력. 글자를 고치지 않는다."""

    version = 1
    packages = ("pdfplumber", "pdfminer.six")  # 글자 추출은 pdfminer.six가 한다

    def load(self, path: Path) -> list[Document]:
        docs = []
        with pdfplumber.open(path) as pdf:
            for i, page in enumerate(pdf.pages, start=1):
                docs.append(Document(path.stem, i, page.extract_text()))
                page.close()  # 쪽마다 쌓이는 글자 정보를 비운다 (큰 문서의 메모리 절약)
        return docs
