"""PDF → Document(쪽 단위). 구현체를 추가하면 여기서 import해 등록한다."""

from . import (  # noqa: F401
    docling_loader,
    llamaparse_loader,
    pdfplumber_loader,
    pymupdf_loader,
    pypdf_loader,
    upstage_loader,
)
from .base import BaseLoader  # noqa: F401
