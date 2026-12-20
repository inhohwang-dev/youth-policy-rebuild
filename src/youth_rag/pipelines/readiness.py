"""설정에 적힌 부품이 실제로 준비됐는지(이름이 정해졌고 등록돼 있는지) 확인한다."""

from __future__ import annotations

from youth_rag import registry
from youth_rag.config import RAGConfig

INDEX_PARTS = ("loader", "preprocessor", "chunker", "embedder", "vectorstore")
QUERY_PARTS = ("embedder", "vectorstore", "retriever", "reranker", "generator", "query_extractor")


class PipelineNotReady(RuntimeError):
    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("파이프라인 준비 안 됨:\n- " + "\n- ".join(problems))


def check_ready(cfg: RAGConfig, parts: tuple[str, ...]) -> list[str]:
    """문제 목록을 돌려준다(빈 목록 = 준비 완료)."""
    registry.load_builtins()
    problems = []
    for part in parts:
        name = getattr(cfg, part).name
        if name is None:
            problems.append(f"{part}: 설정에서 아직 정하지 않음 (name: null)")
        elif name not in registry.available(part):
            problems.append(
                f"{part}: '{name}' 구현체가 등록되지 않음 (등록된 것: {registry.available(part) or '없음'})"
            )
    return problems
