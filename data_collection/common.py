"""수집 스크립트 공용 경로·설정.
어느 위치에서 실행해도 프로젝트 루트(youth_policy_rebuild/) 기준으로 data/와 .env를 찾는다."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "collection"       # 수집 단계 데이터 (2026-12-13 구조 재설계로 이동)
RAW = ROOT / "data" / "raw"               # RAG 입력: pdf/, metadata/ (18번 출력)
SRC = ROOT / "src"                        # youth_rag 패키지 (code_table 등 공용 모듈)

# data/collection 구조 (2026-12-12 정리, 2026-12-13 collection/ 아래로 이동. 자세한 내용은 data/README.md)
API = DATA / "01_api"                     # 온통청년 API 원본·범위
TARGETS = DATA / "02_targets"             # 대상 정책 판정
CORPUS_REVIEW = DATA / "03_corpus_review" # 확정 PDF + review_list.csv
CACHE = DATA / "cache"                    # 검색 API 캐시
ARCHIVE = DATA / "archive"                # 단계별 기록 (s1~s7)


def api_key():
    """.env의 YOUTH_API_KEY를 읽는다. API를 부르는 스크립트(01, 02)만 사용한다."""
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
    return os.getenv("YOUTH_API_KEY") or sys.exit(".env에 YOUTH_API_KEY가 없습니다")
