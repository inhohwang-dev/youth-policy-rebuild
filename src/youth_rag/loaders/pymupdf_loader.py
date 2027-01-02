from pathlib import Path

import pymupdf

from youth_rag.loaders.base import BaseLoader
from youth_rag.registry import register
from youth_rag.schema import Document


@register("loader", "pymupdf")
class PyMuPDFLoader(BaseLoader):
    """pymupdf 기본 출력. 글자를 고치지 않는다 (복원 규칙은 pymupdf_restored에서 다룬다)."""

    version = 1
    packages = ("pymupdf",)

    def load(self, path: Path) -> list[Document]:
        with pymupdf.open(path) as pdf:
            return [Document(path.stem, i, page.get_text()) for i, page in enumerate(pdf, start=1)]
