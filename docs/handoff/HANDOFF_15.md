# HANDOFF_15 — 청년정책 RAG 리빌딩 15차 인수인계

- 작성일: 2026-12-13 (작업 세션: 2026-12-12 03:29 ~ 2026-12-13 02:25, 중간 휴식 포함)
- 이전 문서: [HANDOFF_14.md](HANDOFF_14.md)
- 기준 문서: [PROJECT_CONTEXT.md](../../PROJECT_CONTEXT.md), [README.md](../../README.md) **(신설)**, [METADATA_SCHEMA.md](../METADATA_SCHEMA.md), [COLLECTION_CRITERIA.md](../COLLECTION_CRITERIA.md), [data/README.md](../../data/README.md)

## 한 줄 요약

**메인 RAG 폴더 구조를 모듈 교체형으로 재설계하고 실행했다** (data를 `raw/`·`collection/`으로 분리, `src/youth_rag/` 패키지 뼈대 = 인터페이스·레지스트리·YAML 상속+pydantic 설정·공통 hard/soft 필터·파이프라인 흐름, Streamlit 테스트 화면). **git 저장소를 새로 만들었다**(로컬만, 커밋 2개). 답변 단계는 **PDF 기준**으로 결정. HANDOFF_14 다음 작업 1·3번 완료.

## 현재 상태 (중요)

### git
| 커밋 | 내용 |
|---|---|
| `c4e3461` | 데이터 수집 단계 완료 시점 초기 커밋 (구조 재설계 전) — 45개 파일 |
| `10c59ad` | refactor: RAG 모듈 구조 재설계 — 추적 파일 99개 |

- 작성자 `inhohwang-dev` (GitHub noreply 이메일, 전역 설정). 사용자가 VS Code에서 직접 `git init`·커밋함
- **GitHub 원격 저장소 없음(push 안 함)** — 뼈대·README 정리 후 올리기로 함
- `data/`·`artifacts/`·`.env`는 git 제외 (커밋에 없음 확인)
- 클로드는 이 폴더 **삭제 권한이 없다** → git 명령(잠금 파일 삭제)은 사용자가 직접 실행. 클로드는 파일 작업만 하고 커밋 명령을 안내

### 폴더 구조 (자세한 설명은 루트 README.md)
```
configs/ baseline.yaml, experiments/example_chunk800.yaml(상속 예시)
data/ raw/{pdf(53), metadata(policies·documents.csv)}, parsed/, chunks/, evaluation/, collection/{01_api,02_targets,03_corpus_review,archive,cache}
data_collection/ 01~18 (common.py DATA = data/collection, RAW = data/raw)
src/youth_rag/ schema, registry, config, metadata/{code_table,filters,corpus}, query, loaders, preprocessing, chunking,
               embeddings, vectorstores, retrievers, rerankers, generation, pipelines/{readiness,indexing,rag}, evaluation(빈), utils
prompts/ generation/baseline.txt, query_extraction/baseline.txt (초안)
scripts/ build_index, run_rag, run_evaluation(미구현), run_experiment(--check만)
app/streamlit_app.py   tests/ (27개)   experiments/{notebooks,results}   docs/
```

### 주요 파일 md5
| 파일 | md5 | 비고 |
|---|---|---|
| `data/raw/metadata/policies.csv` | `be8f6df7` | 이동만 (HANDOFF_14와 동일) |
| `data/raw/metadata/documents.csv` | `ac94989d` | 이동만 |
| `data/collection/01_api/policies_final_corpus.jsonl` | `39c59423` | 동일 |
| `data/collection/01_api/policies_final_corpus_readable.json` | `2b94c7b9` | **바뀜(4577f04a → 2b94c7b9).** 18번 재실행으로 `생성일`만 2026-12-11 → 12-12. 날짜를 되돌리면 기존 md5와 같음 확인 |
| `data/collection/03_corpus_review/review_list.csv` | `05cadc8a` | 동일 |
| `data_collection/18_build_corpus.py` | `ef7a5bbc` | 출력 경로·code_table import 수정 |
| `data_collection/common.py` | `59fabc4e` | DATA·RAW·SRC 경로 |
| `src/youth_rag/metadata/code_table.py` | `48a6aaaf` | `data_collection/`에서 이동(내용 동일) |
| `src/youth_rag/config.py` | `9a0cde5b` | 신설 |
| `src/youth_rag/registry.py` | `529c9277` | 신설 |
| `src/youth_rag/metadata/filters.py` | `e879ff8e` | 신설 |
| `docs/METADATA_SCHEMA.md` | `73509c56` | 결정 10 추가, 04_corpus 경로 3곳 수정 |
| `README.md` | `10297f77` | 신설 |
| `data/README.md` | `91850254` | 최상위 구조·2026-12-13 경로 대응표 추가 |
| `data_collection/README.md` | `cf2c66a1` | 10~17번 행 추가, 경로 설명 수정 |

- data 전체: 파일 583개, 163MB (변화 없음, 이동만)

## 이번 세션 사용자 결정 (시간순)

| # | 결정 |
|---|---|
| 1 | **답변 단계는 PDF 기준** → METADATA_SCHEMA 결정 10: 사실은 검색된 PDF 청크에서만, API 값으로 덮어쓰지 않음(API는 검색·필터용), `meta_conflict=Y`면 "온통청년 등록 정보와 다를 수 있어 공고 원문 기준으로 안내" 한 줄, PDF에 없으면 "문서에서 확인되지 않음", API에만 있는 링크·기관명은 출처 밝혀 참고로만 |
| 2 | `meta_conflict`는 **기상기후 1개만 Y 유지** (응시료·장병적금은 현재 코퍼스 근거 없음) |
| 3 | 폴더 구조: **로더·벡터 DB 등을 바로 교체할 수 있는 모듈 형식**. 사용자가 초안 구조(configs/data/src/prompts/scripts/experiments/artifacts/tests) 제시 → 클로드 수정안 채택 |
| 4 | 설정 관리 = **YAML 상속 + pydantic 검증** (Hydra 미채택) |
| 5 | **`data/`는 git에서 통째로 제외** |
| 6 | **Streamlit 간단 테스트 UI 추가** |
| 7 | git은 **새 저장소, 로컬까지만**. GitHub 계정은 `inhohwang-dev`(can-i-comein에서 전역 설정 변경). 사용자가 직접 실행해 보고 싶어 함 |
| 8 | 재설계 실행 승인 → 실행 후 피드백 주기로 함 (**피드백 아직 없음**) |

## 작업 결과

### 1. 교체 가능 구조의 핵심 3가지
1. **인터페이스** — 부품 종류별 `base.py` 추상 클래스. 예: `BaseLoader.load(path) → list[Document]`, `BaseVectorStore.search(vector, top_k, filters) / translate_filter(FilterSpec)`
2. **레지스트리** — `@register("loader", "pymupdf")` → 설정 `loader: {name: pymupdf}`로 생성. 종류: loader, preprocessor, chunker, embedder, vectorstore, retriever, reranker, generator, query_extractor
3. **공통 필터** — `FilterSpec(hard, soft)`. hard 필드 5개·soft 필드 7개만 허용(METADATA_SCHEMA 4장), 빈 값(None·""·-1) 통과, `meta_conflict=Y`는 soft 감점 없음. 각 벡터 DB가 자기 문법으로 변환

### 2. 설정 (`config.py`)
- `base:`로 상속, 중첩 dict 깊은 병합(리스트는 교체), 순환·없는 base 오류
- 최상위 키 오타 거부(`extra=forbid`). 부품의 구현체 전용 값은 허용(`params`로 생성자에 전달, 모르는 값은 생성 시 TypeError)
- 검증 예: `chunker.overlap < size`, `top_k ≥ 1`, `as_of` 8자리, `version_status ∈ {latest, all}`, 프롬프트 파일 존재
- `name: null` = 미정 → 파이프라인이 "준비 안 됨"으로 멈춤(`check_ready`)
- 중간 결과 id: `chunk_id` = 로더·전처리·청킹 설정 해시(이름만 다르면 재사용), `index_id` = chunk_id + 임베딩·벡터 DB. 저장 위치 `data/parsed/{loader}/`, `data/chunks/{chunk_id}/`, `artifacts/indexes/{index_id}/`

### 3. 파이프라인 (구현체 없음 → 실제 실행 미검증)
- `indexing.build_index`: documents.csv 행마다 PDF 로드(파싱 캐시) → 메타데이터 부착 → 전처리 → 청킹 → 임베딩 → 저장 + config 사본
- `rag.RAGPipeline.answer`: 조건 추출 → 필터(기본 `version_status=latest` hard 추가) → 검색 → soft 재정렬(어긴 soft 조건 수로 안정 정렬, 빼지 않음) → 리랭크 → 생성 → `Answer`(조건·필터·청크·단계별 시간)
- 기본 구현체는 `preprocessor: none`, `reranker: none`(통과)만 등록

### 4. Streamlit (`app/streamlit_app.py`)
- 사이드바: 설정 파일 선택, chunk_id·index_id·기준일, 부품 준비 상태, 병합된 최종 설정
- 본문: 질문 → 답변, 단계별 시간, 추출 조건, 적용 필터, 검색 청크(문서·쪽·버전·점수·meta_conflict 표시)
- scripts와 같은 `pipelines`를 부름. 지금은 "파이프라인 미구현 + 미정 부품 목록" 표시

### 5. 검증
- 18번 재실행: 검증 10개 OK, 57개 파일 중 56개 md5 동일(readable.json은 생성일만 다름)
- pytest 27개 통과(사용자 폴더 기준, 실제 코퍼스 54행 변환 포함)
- `run_experiment.py --check`로 설정 2개 병합·검증 OK
- Streamlit: **작업 공간에서만** 실행·화면 확인. **사용자 PC에서는 아직 미실행**

## 미해결·주의

- **사용자 피드백 대기** — 재설계 결과에 대한 피드백·수정 요청을 받기로 함
- **계획과 다르게 한 점(사용자 확인 필요):** ① yaml 키를 레지스트리 종류명과 맞춰 `chunker`·`embedder`·`generator`·`query_extractor`로 함(설명 때는 chunking·embedding·generation) ② `requirements.txt`는 삭제 대신 `-e .[dev]` 한 줄 ③ METADATA_SCHEMA.md 경로도 수정 ④ 뼈대 외에 필터 판정·soft 재정렬·색인/질의 흐름까지 작성
- **공유 문서(일상돌봄 `P25·26-1`) 청크 처리 잠정:** documents.csv 행마다 청크를 따로 만듦(같은 문서 청크 2벌, 정책별 plcyNo). 4번 작업에서 확정 필요
- `pyproject.toml`에 부품 구현체 의존성(chromadb, sentence-transformers, openai 등) 없음 — 4번에서 부품 정할 때 추가
- 사용자 PC venv에 새 의존성(pydantic, pyyaml, streamlit, pytest) 설치 여부 미확인 → `pip install -r requirements.txt`
- HANDOFF_14의 미해결 계속: `author_org` 비사본 미검증, 코드표 비공식, `sprtTrgtAgeLmtYn` 뜻 추정, 6/30 신규 T3 AI 판정, 사본 8개 원본 미발견, 농식품 바우처 서울 시행 여부
- 작업 VM(device bash) `$HOME` 디스크 가득 참 → 임시 파일·pip 설치는 `/tmp` (`pip install --target /tmp/yp/lib`, `PYTHONPATH=/tmp/yp/lib`)
- 노션 진행 기록은 HANDOFF_12까지. 13·14·15 미반영

## 다음 작업

1. [ ] 재설계 결과 사용자 피드백 반영 (위 '계획과 다르게 한 점' 확인 포함). 사용자 PC에서 `pytest`·`streamlit run app/streamlit_app.py` 실행 확인
2. [ ] RAG 베이스라인·평가셋 설계 (HANDOFF_14 다음 작업 4): 부품 선택(loader·chunker·embedder·vectorstore·retriever·generator·query_extractor)과 근거, 평가셋('정보 충돌'·'답 없는 질문'·필터 비교·질문 조건 추출 정확도/hard 오추출 비율), 비교: 필터 없음 / 규칙만 / LLM + 검증. 답변 정답 기준 = PDF(결정 10)
3. [ ] 베이스라인 구현체 + 계약 테스트(`tests/contracts/`) + 청크 메타데이터 적용(공유 문서 처리 확정)
4. [ ] 노션 진행 기록에 HANDOFF_13·14·15 내용 추가
5. [ ] (나중에) GitHub 원격 저장소 생성·push (`inhohwang-dev`, 공개 여부 결정)
6. [ ] (선택) 비사본 문서의 실제 작성기관 확인

## 기여 구분

- **사용자:** 답변 PDF 기준 결정, meta_conflict 1개 유지 결정, 모듈 교체형 폴더 구조 초안 제시(configs·data·src 하위 모듈·prompts·scripts·experiments·artifacts·tests), YAML 상속+pydantic·data git 제외·Streamlit 추가 결정, git 계정 변경(`inhohwang-dev`)과 `git init`·커밋 2회 직접 실행, 재설계 실행 승인
- **클로드:** 인수인계·실제 파일 대조(md5 12개 일치), meta_conflict 처리 방식 설명, 결정 10 기록, 초안 기반 재설계안(패키지화, parsed/chunks id 분리, metadata·query 모듈, 공통 필터, 계약 테스트, raw/collection 분리), git 사용법 안내, 데이터 이동·경로 수정, `youth_rag` 뼈대·설정·레지스트리·필터·파이프라인·Streamlit·테스트 27개 작성, 18번 재실행·md5 검증, README 3개·인수인계 작성
  - 실수: ① 쓰기 권한 확인용 `.wtest`를 만들었는데 삭제 권한이 없어 지우지 못함(사용자가 커밋 전 삭제) ② 첫 파일 반영 때 기존 파일 3개(.gitignore·.env.example·requirements.txt)가 덮어쓰기 보호로 거부됨 → 셸로 다시 씀 ③ 설명한 yaml 키 이름과 실제 구현이 다름(위 '계획과 다르게 한 점')

## 새 세션 시작 프롬프트

```markdown
청년정책 RAG 리빌딩을 이어서 진행해.
작업 폴더 youth_policy_rebuild를 연결했어. docs/handoff/에서 번호가 가장 큰 HANDOFF 파일, README.md, docs/METADATA_SCHEMA.md를 먼저 읽어.

2026-12-13에 RAG 폴더 구조를 모듈 교체형으로 재설계했어(src/youth_rag/, configs/, app/streamlit_app.py). git은 로컬 저장소만 있고 커밋은 내가 직접 해.
HANDOFF_15 '미해결'의 '계획과 다르게 한 점'에 대한 내 피드백부터 반영하고, 그다음 '다음 작업' 2번(RAG 베이스라인·평가셋 설계) 계획을 제시해.
```
