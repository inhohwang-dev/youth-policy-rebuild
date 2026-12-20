"""부품을 잇는 흐름. scripts/와 app/(Streamlit)이 같은 파이프라인을 쓴다.
- indexing.build_index: PDF → 파싱 → 전처리 → 청킹 → 임베딩 → 인덱스 저장
- rag.RAGPipeline: 질문 → 조건 추출 → 필터 → 검색 → soft 재정렬 → 리랭크 → 답변
"""

from .readiness import PipelineNotReady, check_ready  # noqa: F401
