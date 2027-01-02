# 청년정책 RAG (리빌딩)

서울에 사는 청년이 **지금 신청할 수 있는 청년정책**을 정책 원문(PDF) 기준으로 찾고 답을 받을 수 있게 하는 RAG 시스템.
AI 엔지니어 취업 포트폴리오용 리빌딩 프로젝트이며, 목표와 평가 기준은 [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md)에 있다.

## 현재 상태 (2026-12-31)

| 단계 | 상태 |
|---|---|
| 데이터 수집·코퍼스 확정 | 완료 — 정책 36개 / PDF 53개 (`data_collection/`, [수집 기준](docs/COLLECTION_CRITERIA.md)) |
| 메타데이터 스키마 | 확정 — hard/soft filter, 버전, 답변은 PDF 기준 ([METADATA_SCHEMA.md](docs/METADATA_SCHEMA.md)) |
| RAG 폴더 구조·모듈 뼈대 | 완료 — 인터페이스, 레지스트리, 설정 검증, Streamlit 화면 뼈대 |
| Git 자동화 | 완료 — 커밋 전 검사, CI 4종, main 보호, AI 리뷰 ([작업 흐름](CONTRIBUTING.md)) |
| 베이스라인 부품 구현·평가셋 | 다음 작업 |

## 구조

```
configs/            실험 설정 (baseline.yaml + experiments/*.yaml이 baseline을 상속)
data/               데이터 (git 제외) — raw/(RAG 입력), parsed/, chunks/, evaluation/, collection/(수집 단계)
data_collection/    데이터 수집 스크립트 01~18 (완료된 단계)
src/youth_rag/      RAG 핵심 패키지
  schema.py           부품끼리 주고받는 자료형 (Document, Chunk, ScoredChunk, Answer)
  registry.py         부품 등록·이름으로 생성
  config.py           YAML 상속 + pydantic 검증
  metadata/           API 코드표, 벡터 DB에 상관없는 공통 필터(hard/soft), 청크 메타데이터
  query/              질문 → 검색 조건 추출
  loaders/ preprocessing/ chunking/ embeddings/ vectorstores/ retrievers/ rerankers/ generation/
  pipelines/          색인(indexing) · 질의응답(rag) 흐름
  evaluation/         평가 지표 (예정)
prompts/            LLM 프롬프트 (generation/, query_extraction/)
scripts/            실행 진입점 (build_index, run_rag, run_evaluation, run_experiment)
app/                Streamlit 테스트 화면
experiments/        실험 결과(results/{날짜}_{설정}/)와 분석 노트북
artifacts/          벡터 인덱스 (git 제외)
tests/              단위 테스트, 계약 테스트(contracts/, 구현체가 생기면 추가)
docs/               인수인계(handoff/), 스키마, 수집 기준, 코드표
```

## 부품 교체 방식

1. **인터페이스** — 부품 종류마다 `base.py`의 추상 클래스가 입력·출력을 정한다. 예: `BaseLoader.load(path) → list[Document]`
2. **레지스트리** — 구현체에 `@register("loader", "pymupdf")`를 붙이면 설정의 `loader: {name: pymupdf}`로 생성된다
3. **공통 필터** — hard/soft 필터는 `metadata/filters.py`의 `FilterSpec`으로 표현하고, 각 벡터 DB 구현체가 자기 문법으로 바꾼다(`translate_filter`)

부품 교체 = 설정 파일의 `name` 한 줄 변경. 실험 설정은 바꿀 값만 적는다.

```yaml
# configs/experiments/loader_docling.yaml
base: ../baseline.yaml
name: loader_docling
loader: {name: docling}
```

중간 결과는 설정에서 계산한 id 폴더에 저장되어 덮어쓰지 않는다:
`data/parsed/{parsed_id}/`, `data/chunks/{chunk_id}/`, `artifacts/indexes/{index_id}/`.

## 실행

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt          # = pip install -e .[dev]

pytest                                   # 테스트
python scripts/run_experiment.py --check # 설정 파일 전부 병합·검증
streamlit run app/streamlit_app.py       # 테스트 화면
```

`.env.example`을 `.env`로 복사해 API 키를 채운다. `data/`는 git에 없으므로 따로 옮겨야 한다.

## 개발 규칙 (커밋 전 자동 검사)

```powershell
pre-commit install --hook-type pre-commit --hook-type commit-msg   # 처음 한 번
git config commit.template .gitmessage                             # 커밋 입력 틀
pre-commit run --all-files                                         # 전체 검사 (선택)
```

커밋할 때 비밀값·금지 경로(`data/` 등)·큰 파일·줄 끝·ruff·커밋 메시지 형식을 자동으로 검사한다.
이슈부터 병합까지의 작업 흐름은 [CONTRIBUTING.md](CONTRIBUTING.md), 메시지 규칙은 [COMMIT_CONVENTION.md](docs/COMMIT_CONVENTION.md), 전체 계획은 [GIT_AUTOMATION_PLAN.md](docs/GIT_AUTOMATION_PLAN.md)에 있다.
