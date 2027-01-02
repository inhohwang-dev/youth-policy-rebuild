from pathlib import Path

import pypdf

from youth_rag.loaders.base import BaseLoader
from youth_rag.registry import register
from youth_rag.schema import Document


@register("loader", "pypdf")
class PypdfLoader(BaseLoader):
    """pypdf 기본 출력. 글자를 고치지 않는다."""

    version = 1
    packages = ("pypdf",)

    def load(self, path: Path) -> list[Document]:
        with pypdf.PdfReader(path) as pdf:
            return [
                Document(path.stem, i, page.extract_text())
                for i, page in enumerate(pdf.pages, start=1)
            ]
