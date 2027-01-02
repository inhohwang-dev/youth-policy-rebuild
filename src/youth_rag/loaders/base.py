from abc import ABC, abstractmethod
from importlib.metadata import version as package_version
from pathlib import Path

from youth_rag.schema import Document


class BaseLoader(ABC):
    """PDF 한 개를 쪽 단위 Document 목록으로 읽는다. 쪽 번호(page)는 1부터이고 빈 쪽도 남긴다."""

    # 추출 결과가 달라지는 코드 수정을 하면 구현체의 version을 올린다.
    # 저장된 결과와 번호가 다르면 파이프라인이 멈춰, 예전 결과를 모르고 쓰는 일을 막는다.
    version: int = 1
    unit: str = ""  # 비용 단위 (유료 로더만)
    packages: tuple[str, ...] = ()  # 결과에 영향을 주는 라이브러리 (설치된 버전을 함께 기록)

    @abstractmethod
    def load(self, path: Path) -> list[Document]: ...

    def cost(self, path: Path, n_pages: int) -> float:
        """이 문서를 읽는 데 새로 들 비용. 무료 로더는 0."""
        return 0

    def fingerprint(self) -> dict:
        """추출 결과를 만든 코드와 라이브러리의 버전."""
        return {
            "version": self.version,
            "packages": {p: package_version(p) for p in self.packages},
        }
