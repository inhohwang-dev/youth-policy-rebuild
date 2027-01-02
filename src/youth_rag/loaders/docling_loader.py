from pathlib import Path

from youth_rag.loaders.base import BaseLoader
from youth_rag.registry import register
from youth_rag.schema import Document


@register("loader", "docling")
class DoclingLoader(BaseLoader):
    """docling 기본 출력을 쪽별 마크다운으로 저장한다.

    설치가 크고(약 2GB) 느려서 기본 의존성에 넣지 않았다: pip install -e .[docling]
    처음 실행할 때 모델을 내려받는다.

    docling은 머리말로 판단한 글과 그림 안의 글을 기본 출력에서 뺀다. 공고 번호, 붙임 제목,
    일정 그림의 날짜가 빠진 것을 확인해 모두 포함한다. 쪽 번호는 공통 정리에서 지운다.
    """

    version = 1
    packages = ("docling", "docling-core", "docling-parse", "docling-ibm-models")

    def __init__(self, ocr: bool = False) -> None:
        """ocr: 그림 속 글자 인식. 글자가 없는 쪽은 따로 보충하므로(R12) 끈다."""
        try:
            from docling.datamodel.base_models import InputFormat
            from docling.datamodel.pipeline_options import PdfPipelineOptions
            from docling.document_converter import DocumentConverter, PdfFormatOption
            from docling_core.types.doc import ContentLayer
        except ImportError as e:
            raise ImportError("docling이 설치되지 않음: pip install -e .[docling]") from e
        self.layers = {ContentLayer.BODY, ContentLayer.FURNITURE}  # 본문 + 머리말·꼬리말
        options = PdfPipelineOptions(do_ocr=ocr)
        self.converter = DocumentConverter(
            allowed_formats=[InputFormat.PDF],
            format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options)},
        )

    def load(self, path: Path) -> list[Document]:
        result = self.converter.convert(path)
        # 일부 쪽만 실패하면 docling은 오류 없이 넘어간다. 빠진 쪽을 모르고 저장하지 않게 멈춘다
        if result.status.value != "success":
            reasons = "; ".join(e.error_message for e in result.errors)
            raise RuntimeError(f"docling 변환이 완전하지 않음({result.status.value}): {reasons}")
        return [
            Document(path.stem, i, self._page_markdown(result.document, i))
            for i in range(1, result.input.page_count + 1)
        ]

    def _page_markdown(self, document, page_no: int) -> str:
        # 원문에 없는 글자(&lt; \_ <!-- image -->)가 섞이지 않게 한다
        return document.export_to_markdown(
            page_no=page_no,
            escape_html=False,
            escape_underscores=False,
            image_placeholder="",
            included_content_layers=self.layers,
            traverse_pictures=True,
        )
