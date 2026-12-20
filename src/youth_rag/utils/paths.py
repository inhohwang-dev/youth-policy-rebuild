"""프로젝트 루트 경로. src/youth_rag/utils/paths.py → 세 단계 위가 루트."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
