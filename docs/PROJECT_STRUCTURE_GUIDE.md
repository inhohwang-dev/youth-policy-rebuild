# 프로젝트 구조 안내 (youth_policy_rebuild)

- 작성일: 2026-12-13
- 기준: 커밋 `10c59ad`(RAG 모듈 구조 재설계) 시점의 실제 폴더·파일을 읽고 정리
- 1부: 전체 폴더 구조와 RAG 본체(`src/youth_rag/`) / 2부: 수집 단계(`data_collection/` 01~18)와 `data/collection/`

---

# 1부. 전체 폴더 구조

한 줄 요약: **"데이터 → 부품 → 파이프라인 → 실행 창구"** 4층 구조. 2026-12-13 기준 뼈대만 완성됐고, 실제로 PDF를 읽거나 검색하는 부품 구현체는 아직 없다.

## 1. 전체 지도

```
youth_policy_rebuild/
├─ PROJECT_CONTEXT.md   프로젝트 목표 + 면접관 평가 기준 8가지 (사용자 작성 기준 문서)
├─ README.md            저장소 소개·구조 설명
├─ pyproject.toml       패키지 정의 + 의존성 목록
├─ requirements.txt     "-e .[dev]" 한 줄 (pyproject를 설치하라는 뜻)
├─ .env / .env.example  API 키 (.env는 git 제외, example은 양식만)
├─ .gitignore           .env, .venv, data/, artifacts/ 제외
│
├─ data/                ① 데이터 (git 제외)
├─ data_collection/     ② 수집 단계 스크립트 01~18 (끝난 작업)
├─ docs/                ③ 결정·기준 문서
├─ configs/             ④ 실험 설정 YAML
├─ prompts/             ⑤ LLM 프롬프트
├─ src/youth_rag/       ⑥ RAG 본체 (부품 + 파이프라인)
├─ scripts/             ⑦ 명령줄 실행 창구
├─ app/                 ⑧ Streamlit 화면 실행 창구
├─ tests/               ⑨ 테스트
└─ experiments/         ⑩ 실험 결과·노트북 (현재 비어 있음)
```

## 2. 폴더별 설명

### ① `data/`: "RAG가 읽는 것"과 "수집 기록"으로 나뉜다
| 폴더 | 내용 | 현재 |
|---|---|---|
| `raw/pdf/` | **RAG 입력 PDF 53개** (`P01-1_국민취업지원제도_지침·매뉴얼_2026.pdf` 형식) | 53개 |
| `raw/metadata/policies.csv` | 정책 표 36행. 온통청년 API 필드(분류, 나이, 신청기간 등) + 계산 필드(`age_min`, `apply_status_asof`, `meta_conflict` 등) | 있음 |
| `raw/metadata/documents.csv` | 문서 표 54행. PDF 한 개당 한 행: `doc_id`, 어느 정책인지, `version`(연도), `version_status`(latest/past), `doc_role`(핵심/보조), 출처 URL, 사본 여부 | 있음 |
| `parsed/{로더이름}/` | 로더가 PDF에서 뽑은 텍스트 캐시 | 비어 있음 |
| `chunks/{chunk_id}/` | 청킹 결과 | 비어 있음 |
| `evaluation/` | 평가셋 자리 | 비어 있음 |
| `collection/` | 수집 단계 산출물(01_api, 02_targets, 03_corpus_review, archive, cache). **RAG는 읽지 않음**. 자세한 내용은 2부 | 있음 |

PDF는 53개인데 문서 표가 54행인 이유: 일상돌봄 문서 1개를 두 정책(P25·P26)이 같이 쓰기 때문.

### ② `data_collection/`: 수집 단계 스크립트 01~18
API 조회 → 서울 범위 필터 → 링크·첨부 조사 → 네이버 검색 → 개인 대상 판정 → 코퍼스 생성 순서로 이미 끝난 작업. 지금도 의미 있는 것은 **`18_build_corpus.py`** 하나(검토표 `03_corpus_review/review_list.csv`를 읽어 `raw/pdf`와 `raw/metadata`를 다시 만든다). `common.py`는 공통 경로. 자세한 내용은 2부.

### ③ `docs/`: 결정 근거 문서
- `METADATA_SCHEMA.md`: 메타데이터 필드, hard/soft 구분, 결정 1~10 (예: 결정 10 "답변은 PDF 기준")
- `COLLECTION_CRITERIA.md`: 수집 기준
- `API_CODE_TABLE.md`: 온통청년 코드표
- `DATA_CLEANUP_20261212.md`: 지운 파일과 그 이유
- `analysis/latest_notice_survey.csv`: 최신 공고 조사표
- `handoff/`: 인수인계 01~15
- `PROJECT_STRUCTURE_GUIDE.md`: 이 문서

### ④ `configs/`: 실험 하나 = YAML 파일 하나
`baseline.yaml`이 기본 설정. 부품마다 `name`을 적게 되어 있고, 현재 대부분 `null`(아직 안 정함).
```yaml
loader:      {name: null}                       # 예: pymupdf로 바꾸면 그 로더를 씀
chunker:     {name: null, size: 500, overlap: 50}
embedder:    {name: null}
vectorstore: {name: null}
retriever:   {name: null, top_k: 5}
reranker:    {name: none}                       # none = 아무것도 안 함 (구현돼 있음)
generator:   {name: null, prompt: generation/baseline.txt}
filters:     {as_of: "20260630", version_status: latest, use_hard: true, use_soft: true}
```
`experiments/example_chunk800.yaml`은 **상속** 예시. `base: ../baseline.yaml`로 기본 설정을 가져온 뒤 `chunker: {size: 800, overlap: 100}`만 덮어쓴다. 실험을 만들 때는 바꿀 부분만 적으면 된다.

### ⑤ `prompts/`: 프롬프트를 코드 밖에 둔 이유
프롬프트를 바꾸는 것도 실험이기 때문에 파일로 분리. 두 개 모두 초안.
- `generation/baseline.txt`: 답변용. 근거 문서로만 답하고, 없으면 "문서에서 확인되지 않음", 출처 표시, meta_conflict 안내, 최신 문서 기준
- `query_extraction/baseline.txt`: 질문에서 필터 조건을 JSON으로 뽑는 용도. 애매하면 null, 근거 문구를 함께 적음

### ⑥ `src/youth_rag/`: 본체 (가장 중요)

**(a) 약속: 부품끼리 주고받는 자료형** (`schema.py`)
- `Document`: 로더가 만든 PDF 한 쪽(doc_id, page, text, metadata)
- `Chunk`: 청커가 만든 검색 단위
- `ScoredChunk`: 검색 점수가 붙은 청크
- `Answer`: 최종 결과(답변, 근거 청크, 추출 조건, 적용 필터, 단계별 시간). Streamlit과 평가 스크립트가 같은 형태를 쓴다.

**(b) 부품 폴더 9개.** 현재 각 폴더에 `base.py`(인터페이스)만 있다.
| 폴더 | 부품 | 해야 할 일 (인터페이스) |
|---|---|---|
| `loaders/` | 로더 | `load(pdf경로) → list[Document]` |
| `preprocessing/` | 전처리 | 텍스트 정리 (`none`만 구현됨) |
| `chunking/` | 청커 | Document → Chunk |
| `embeddings/` | 임베더 | 텍스트 → 벡터 |
| `vectorstores/` | 벡터 DB | `add`, `search(벡터, top_k, 필터)`, `translate_filter`, `save/load` |
| `retrievers/` | 리트리버 | 질문 + 필터 → ScoredChunk 목록 |
| `rerankers/` | 리랭커 | 재정렬 (`none`만 구현됨) |
| `generation/` | 생성기 | 질문 + 청크 → 답변 텍스트 |
| `query/` | 조건 추출기 | 질문 → `QueryConditions`(값, 근거 문구, 사용자가 직접 말한 필드) → `FilterSpec` |

`base.py`는 "로더라면 반드시 `load()`가 있어야 한다" 같은 규칙만 정해 둔 추상 클래스. 나중에 `loaders/pymupdf.py`, `loaders/docling.py`를 만들면 둘 다 이 규칙을 지키므로 서로 바꿔 끼울 수 있다.

**(c) 교체를 가능하게 하는 장치 3개**
1. **`registry.py` (등록부):** 구현체에 `@register("loader", "pymupdf")`를 붙여 두면, 설정 파일에 `loader: {name: pymupdf}`라고만 적어도 그 구현체를 찾아 만든다. 파이프라인 코드는 구현체 이름을 모르기 때문에 **부품을 바꿀 때 YAML 한 줄만 고치면 된다**.
2. **`config.py` (설정):** YAML을 읽어 상속을 합치고 pydantic으로 검사한다. 예: `overlap`이 `size`보다 크거나 같으면, 최상위 키에 오타가 있으면, 프롬프트 파일이 없으면 오류. 같은 파일에 **중간 결과 id**도 있다.
   - `chunk_id`: 로더, 전처리, 청킹 설정으로 계산. 이 셋이 같으면 임베더만 바꿔도 청킹을 다시 하지 않는다.
   - `index_id`: `chunk_id`에 임베더와 벡터 DB 설정을 더해 계산. 결과는 `artifacts/indexes/{id}/`에 저장.
3. **`metadata/filters.py` (공통 필터):** `FilterSpec(hard=[...], soft=[...])` 형태.
   - **hard 필드 5개** (`plcyNo`, `lclsfNm`(대분류), `scope`, `version`, `version_status`): 조건에 맞지 않으면 검색 전에 뺀다.
   - **soft 필드 7개** (중분류, 문서 역할, 신청 상태, 신청기간 구분, 나이 min/max, meta_conflict): 빼지 않고 순위만 내린다.
   - 값이 비어 있으면(None, "", -1) "제한 없음"으로 보고 통과. `meta_conflict=Y`인 문서는 soft 감점을 받지 않는다.
   - 벡터 DB마다 필터 문법이 다르기 때문에(Chroma는 `$and`, FAISS는 필터 기능 없음) 각 DB의 `translate_filter`가 자기 문법으로 바꾼다.

**(d) 나머지 모듈**
- `metadata/corpus.py`: 두 CSV를 합쳐 청크 하나에 붙일 메타데이터를 만든다.
- `metadata/code_table.py`: 온통청년 코드 → 이름 변환. 수집 폴더에서 옮겨 옴.
- `pipelines/`: 부품을 순서대로 엮는 곳.
  - `readiness.py`: 실행 전에 "name이 정해졌는지, 등록돼 있는지" 검사. 부족하면 목록을 보여 주고 멈춘다.
  - `indexing.py`: 색인 흐름. `documents.csv` 행마다 PDF 로드(캐시 사용) → 메타데이터 부착 → 전처리 → 청킹 → 임베딩 → 저장
  - `rag.py`: 질의 흐름. 아래 3장 참고
- `utils/`: 해시(id 계산), 경로(프로젝트 루트), 타이머(단계별 시간)
- `evaluation/`: 비어 있음. 다음 작업에서 채운다.

### ⑦ `scripts/`: 명령줄 실행 창구
| 파일 | 하는 일 | 현재 |
|---|---|---|
| `build_index.py --config X` | 색인 만들기 | 부품이 없어 "준비 안 됨"으로 멈춤 |
| `run_rag.py --q "질문"` | 질문 하나에 답하기 | 같음 |
| `run_evaluation.py` | 평가셋 전체 실행 | 미구현 |
| `run_experiment.py --check` | 설정 파일들의 상속·검증·id 확인 | **동작함** |
| `_bootstrap.py` | 패키지를 설치하지 않아도 `src/`를 import할 수 있게 해 줌 | |

### ⑧ `app/streamlit_app.py`
사이드바에서 설정 파일을 고르면 부품 준비 상태와 병합된 설정이 보인다. 본문에서는 질문을 넣으면 답변, 근거 청크, 추출 조건, 적용 필터, 단계별 시간이 나오도록 만들어 둠. scripts와 **같은 파이프라인**을 부르기 때문에 화면과 명령줄 결과가 같다. 현재는 "미정 부품 목록"만 표시.

### ⑨ `tests/`: 27개
설정(상속, 검증 오류), 레지스트리, 필터 판정, 실제 CSV 54행 → 메타데이터 변환을 검사. `contracts/`는 계약 테스트 자리: 구현체가 생기면 "모든 로더는 쪽 번호가 1부터 시작해야 한다" 같은 공통 시험을 모든 구현체에 똑같이 돌리는 용도.

## 3. 질문 하나가 처리되는 흐름 (`pipelines/rag.py`)

```
질문 "서울 사는 25살인데 월세 지원 받을 수 있어?"
 ① query_extractor  → 조건 추출 {나이: 25, 분류: 주거 …} + 근거 문구
 ② 필터 조립        → hard 조건 + 기본으로 version_status=latest 추가 / soft 조건
 ③ retriever        → 벡터 DB에서 hard 필터를 통과한 것 중 top_k 검색
 ④ soft 재정렬      → soft 조건을 덜 어긴 청크를 위로 (빼지는 않음)
 ⑤ reranker         → (현재 none)
 ⑥ generator        → PDF 청크만 근거로 답변 (결정 10)
 → Answer {답변, 근거 청크, 조건, 필터, 단계별 시간}
```
색인 쪽 흐름: `raw/pdf` → `parsed/` → `chunks/{chunk_id}` → `artifacts/indexes/{index_id}`

## 4. 동작하는 것과 아직 없는 것 (2026-12-13 기준)
- **동작함:** 설정 읽기와 검증, 상속, id 계산, 필터 판정 로직, 메타데이터 변환, 준비 상태 검사, 테스트 27개
- **없음:** 실제 부품(로더, 청커, 임베더, 벡터 DB, 리트리버, 생성기, 조건 추출기), 평가셋과 평가 코드. 파이프라인 전체를 실제로 돌려 본 적은 아직 없다. 다음 작업(베이스라인 설계)에서 채울 부분.

## 5. 확인된 불일치 (2026-12-13)
- ~~`data/README.md`에는 빈 폴더 `data/04_corpus/`가 남아 있다고 적혀 있지만 실제로는 이미 없다.~~ → 해결(2026-12-13): 해당 줄 삭제
- `artifacts/` 폴더는 아직 없다. 첫 색인을 만들 때 생긴다.

---

# 2부. 수집 단계 (`data_collection/`)와 `data/collection/`

한 줄 요약: 수집 단계는 **"정책을 좁히는 과정"과 "PDF를 찾는 과정"이 번갈아 진행된 5단계**. 스크립트 번호가 그 순서와 같고, `archive/s1~s7`이 단계별 기록이다.

## 0. 전체 흐름 (숫자로 보기)

```
[1단계 API 수집]   온통청년 서울 정책 837건 ──B안 범위──▶ 669건          (01~04)
[2단계 링크 조사]  정책 링크 680개 조사 → 정책전용 페이지 254개         (05~06)  → archive/s1
[3단계 첨부 수집]  첨부 243개 → 문서 303개 → 관련 텍스트 PDF 29개       (07~09)  → archive/s2
                   ↳ 결론: 정책 페이지 첨부만으로는 PDF가 너무 적음
[4단계 대상 고정 + 검색]
   시행 중 + 개인 대상 판정 → 대상 132~144개                          (10, 12) → 02_targets
   네이버 검색 시범(18) → 전체(126) → 2026 재검색                     (11, 15) → archive/s3·s4·s5
   채택 문서 합치기 → 옛 코퍼스 정책 41 / PDF 68                      (13, 14) → archive/s6
                   ↳ 결론: 기준이 바뀌어(현행 공고 필수 등) 처음부터 다시
[5단계 재수집]     기준일 6/30 대상 146개 → 최신 핵심 문서 재검색         (16, 17) → archive/s7
                   → 사람 검토 77건 → 최종 정책 36 / PDF 53               (03_corpus_review)
                   → RAG 입력 생성                                        (18)     → data/raw
```

## 1. 수집 스크립트 하나씩

공통 사항: 네트워크 요청을 하는 스크립트는 **01·02·05·08·11·15·16**뿐이고, 나머지는 파일만 읽는다. LLM 호출은 없다. 모든 스크립트가 robots.txt를 지키고, 같은 도메인에는 1.5초 간격으로 요청하며, 끊기면 이어받을 수 있게 되어 있다.

### 공용 파일
| 파일 | 설명 |
|---|---|
| `common.py` | 경로 상수 모음. `DATA`(=data/collection), `RAW`(=data/raw), `API`, `TARGETS`, `CORPUS_REVIEW`, `CACHE`, `ARCHIVE`와 `.env`에서 API 키를 읽는 `api_key()`. 어느 위치에서 실행해도 루트 기준으로 경로를 찾는다. |
| `export_readable_json.py` | API JSON을 **사람이 읽기 쉬운 형태**로 변환. 필드명을 한글로 바꾸고 묶음(기본/신청기간/대상·자격…)으로 정리. 결과물은 `01_api/policies_scoped_readable.json`(전체)과 `policies_corpus_readable.json`(옛 코퍼스용). 번호 없는 보조 도구. |

### 1단계: API 수집 (01~04)
| # | 하는 일 | 결과 |
|---|---|---|
| **01** `probe_api` | 온통청년 API 구조 **탐침**(새 API/구 API 비교, 최대 6회 호출). 다시 돌릴 필요 없음. | `01_api/probe/` (현재 폴더 없음) |
| **02** `fetch_policies` | 서울 지역코드 `zipCd=11000`으로 **전수 수집**. 페이지마다 원본 저장, 같은 정책번호는 중복 제거. 검증: ① 종로구(11110) 정책이 전부 포함되는지 ② 25개 구별 건수가 서울 전체를 넘지 않는지. | `raw/page_001~.json`, `policies.jsonl`(**837건**), `fetch_check.json` |
| **03** `summarize_policies` | 837건 요약. 필드별 채움률, 분류별 건수, 링크 도메인 등. | `summary.md` |
| **04** `filter_scope` | **B안 범위** 적용. 서울 주관 정책과 중앙정부 정책은 남기고 타 시도 정책은 뺀다. `scope`(seoul/central) 필드 추가, 애매한 건은 검수표로 따로. | `policies_scoped.jsonl`(**669건**), `scope_review.csv` |

### 2단계: 링크 조사 (05~06)
"API에 적힌 링크를 열면 정말 정책 문서가 나오는가?"를 확인한 단계.

| # | 하는 일 | 결과 |
|---|---|---|
| **05** `survey_links` | 정책 링크 680개를 실제로 열어 **상태 분류**(ok, js_needed, login_redirect, not_found 등 13가지). 첨부 후보(.pdf, .hwp, download 패턴)는 세기만 하고 받지 않음. JS 때문에 본문이 비면 원인(meta_refresh, iframe, spa…) 기록. | `link_survey.csv`, `html/`(원문, 현재 삭제됨) |
| **06** `summarize_survey` | 저장한 HTML로 **페이지 유형 판정**. 사이트 첫 화면이나 정책 3개 이상이 함께 쓰는 링크는 **공용**, 정책명 핵심어가 본문에 50% 이상 나오면 **정책전용**, 나머지는 **무관**. 사람 판정과 맞춰 볼 표본도 생성. | `link_classified.csv`, `survey_summary.md`, `survey_sample.csv` |

결과: 정상 응답 501개 중 **정책전용 254(51%)**, 공용 203(41%), 무관 44(9%). API 링크의 절반 가까이가 정책과 직접 상관없는 페이지였다.

### 3단계: 정책 페이지 첨부 수집 (07~09)
| # | 하는 일 | 결과 |
|---|---|---|
| **07** `extract_attach_links` | 정책전용 페이지 HTML에서 **첨부 URL을 뽑아 대기열** 생성. 방식: 일반 href, onclick 안의 주소(js_url), 사이트 고유 JS 함수(js_func, 주소를 만들 수 없어 기록만). 한 페이지에 후보가 너무 많으면 게시판 목록을 잡았을 가능성이 있어 `review=1` 표시. | `attach_queue.csv` (243행) |
| **08** `download_attachments` | 대기열의 파일 **다운로드**. 확장자를 믿지 않고 **파일 앞부분(매직 바이트)으로 실제 형식 판정**. 문서가 아니면 저장하지 않고, 로그인 페이지로 가면 중단, 파일당 50MB 상한. | `docs/files/`(현재 삭제됨), `attach_log.csv` |
| **09** `summarize_docs` | zip 풀기, PDF **텍스트 층 검사**(쪽당 글자 수가 적으면 스캔본), 정책명 관련도 계산, 정책별 **A~E 등급**(A 텍스트+관련 PDF, B 관련 낮음, C 스캔본만, D HWP만, E 문서 없음). | `doc_inventory.csv`, `doc_policies.csv`, `docs_summary.md` |

결과: 문서 303개를 받았지만 **정책 관련 텍스트 PDF는 29개, A등급 정책은 24개**뿐. 그래서 4단계에서 외부 검색으로 방향을 바꿨다.

### 4단계: 대상 고정 + 외부 검색 + 옛 코퍼스 (10~15)
| # | 하는 일 | 결과 |
|---|---|---|
| **10** `active_targets` | **시행 중 정책 목록 고정**. 상시(0057002)는 사업 종료일 전이면 시행 중, 특정기간(0057001)은 기준일이 신청기간 안이면 시행 중, 마감은 제외. **내부 과제형**(중분류 '정책인프라구축' 등)과 **기관 대상** 정책도 제외. 기준일은 `--date`로 변경 가능. | `02_targets/active_targets.csv`(11/30 기준 **132**), `excluded_targets.csv`(85) |
| **11** `find_pdf_pilot` | **네이버 웹문서 검색**으로 정책 PDF 탐색. 정책마다 검색어 3개, 공공 도메인(go.kr·or.kr·re.kr)만 남김. 링크가 .pdf면 바로 후보, 다운로드 주소면 받아 판정, 일반 페이지면 열어서 첨부 추출. 서울 정책인데 정책명에 '서울'이 없으면 '서울'을 붙여 다른 지역 문서 방지. 시범 18건 → `--all`로 126건. | `archive/s3`(시범), `archive/s4`(전체, 후보 1,539) |
| **12** `classify_personal` | **'청년 개인 대상' 1차 분류 규칙**. 개인 신호(청년, 만 N세, 구직자…)와 기관 신호(대학·기업·사업주 + 지원·선정…)로 '개인추정'과 '검토'를 나눔. 규칙은 시범 26건으로 설계, 이후 클로드 판정으로 확정(사람 검토는 생략하기로 결정). 순서: 10 → 12 → 10 재실행. | `02_targets/personal_review.csv` (175행) |
| **13** `merge_accepted` | 시범·전체·현행 재검색·수동 수집의 채택 문서를 **하나의 목록으로 합침**. 판정 변경표(`review_overrides`) 반영, 같은 파일(md5) 중복 제거, 정책 50 / PDF 100 목표와 비교. | `archive/s6/accepted_docs.csv` (68) |
| **14** `build_corpus` | (옛 코퍼스) 해시 이름 파일을 **`01-1_정책명_종류_연도.pdf`** 이름으로 복사하고 manifest 생성. 이 이름 형식(B안)이 지금까지 이어짐. | `archive/s6/corpus/manifest.csv` (PDF는 삭제됨) |
| **15** `find_current_docs` | **2026년 현행 문서가 없는 정책**만 재검색. 검색어를 '2026 {정책명} 공고' 식으로 바꾸고, 제목에 '2026'이 있으면 앞으로 정렬. 마감 정책과 HWP는 건너뜀. | `archive/s5` (후보 1,129, 채택 66) |

4단계 결과: 옛 코퍼스 **정책 41 / PDF 68**. 11/30에 "정책마다 최신 공고가 반드시 있어야 한다"는 기준으로 바뀌면서 처음부터 재수집.

### 5단계: 재수집 + 최종 코퍼스 (16~18)
| # | 하는 일 | 결과 |
|---|---|---|
| **16** `find_core_docs` | 대상 정책마다 **최신 핵심 문서**(공고·정정공고·안내문·지침·매뉴얼) 재검색, 찾은 것의 **형식(PDF/HWP/HWPX/HTML) 기록**. 대학 사본을 잡기 위해 ac.kr 추가, 온통청년 첨부는 별도 조회. 후보만 모으고 채택은 사람·클로드가 판정. | `archive/s7`(후보 1,963), `cache/naver/` |
| **17** `targets_asof` | 검색 **기준일 2026-06-30** 기준 대상 목록. 11/30 대상 132개 중 6/30에 시행 중인 것 + 6/30 신규 18개. 10번을 다시 돌리지 않은 이유: 10번은 `active_targets.csv`를 덮어쓰고, 신규 정책의 T3 판정을 모르기 때문. | `02_targets/active_targets_20260630.csv` (**146**) |
| **18** `build_corpus` | **최종 RAG 입력 생성**. 검토표에서 `최종확정=Y`만 골라 PDF를 `P01-1_…` 새 번호로 복사. 정책 표(API 필드 40개 + 계산 필드 8개)와 문서 표 생성, 코드를 한글로 변환, 검증 10개. 몇 번 돌려도 같은 결과. | `data/raw/pdf`(53), `raw/metadata/`, `01_api/policies_final_corpus*` |

## 2. `data/collection/` 폴더 하나씩

### `01_api/`: 온통청년 API 데이터 (지금도 사용)
| 파일 | 내용 |
|---|---|
| `raw/page_001~.json` | 02번이 받은 API 응답 원본 |
| `policies.jsonl` | 서울 전체 837건(중복 제거) |
| `fetch_check.json` | 02번 검증 결과(종로구 포함 여부, 구별 건수) |
| `summary.md` | 03번 요약 |
| `policies_scoped.jsonl` | **B안 범위 669건. 18번의 입력**이라 가장 중요한 원본 |
| `scope_review.csv` | 04번에서 범위 판정이 애매했던 건 |
| `policies_scoped_readable.json` | 669건 읽기용(한글 필드명) |
| `policies_corpus_readable.json` | **옛 코퍼스(41개) 기준 읽기용**. 2026-12-13 삭제 결정 |
| `policies_final_corpus.jsonl` / `_readable.json` | **최종 36개 정책** API 원본과 읽기용(18번 출력) |

### `02_targets/`: 어떤 정책을 대상으로 할지 판정
| 파일 | 행 | 내용 |
|---|---|---|
| `active_targets.csv` | 132 | 11/30 기준 시행 중 + 개인 대상 (10번) |
| `excluded_targets.csv` | 85 | 제외된 정책과 사유(내부과제, 기관 대상 등) |
| `personal_review.csv` | 175 | 개인 대상 판정표: 규칙 신호, AI 판정·사유·확신도, 사람 판정 칸 (12번) |
| `new630_t3.csv` | 26 | 6/30 기준으로 새로 들어온 정책의 T3(개인 대상) 판정 |
| `targets_630new.csv` | 18 | 그중 T3를 통과해 대상에 추가된 정책 |
| `active_targets_20260630.csv` | **146** | **최종 대상 목록**(17번) |

### `03_corpus_review/`: 최종 확정 (18번의 입력, 원본)
- **PDF 53개**: 확정 PDF. 이름은 검토 번호 형식(`01-1_A_청년월세지원_공고_2026.pdf`). `data/raw/pdf`는 이것을 `P..` 번호로 바꾼 복사본.
- **`review_list.csv`** (77행): **사용자가 직접 인간 검토한 표**. AI 판정·사유 옆에 사람 판정(채택 47 / 제외 22 / 보조 6), 사람_종류, 최신 여부, 메모, **`최종확정`(Y 53 / N 24)** 열. **확정 목록의 단일 출처**.
- **`review_to_plcyno.csv`** (54행): 검토 번호 → 정책번호·사본 여부. 일상돌봄 공유 문서 때문에 PDF 53개인데 54행.

### `cache/naver/`: 검색 캐시 (420개)
네이버 검색 응답 저장본. 11·15·16번을 다시 돌려도 API를 다시 부르지 않게 해 준다. 결과 재현에 필요해서 남겨 둠.

### `archive/`: 단계별 기록 (RAG는 사용하지 않음, 숫자의 근거)
PDF는 2026-12-12에 모두 삭제, CSV만 남아 있음.

| 폴더 | 단계 | 파일 (행 수) |
|---|---|---|
| **s1_link_survey** | 링크 조사 (05·06) | `link_survey.csv`(701, URL별 상태), `link_classified.csv`(700, 페이지 유형), `survey_summary.md` |
| **s2_attachments** | 첨부 수집 (07·08·09) | `attach_queue.csv`(243, 받을 목록), `attach_log.csv`(166, 다운로드 결과), `doc_inventory.csv`(353, 문서별 텍스트 층·관련도), `doc_policies.csv`(87, 정책별 A~E), `docs_summary.md` |
| **s3_search_pilot** | 검색 시범 (11) | `pilot_policies.csv`(18 정책), `candidates.csv`(401 후보), `accepted_docs_v2.csv`(18 채택) |
| **s4_search_full** | 검색 전체 (11 --all) | `pilot_policies.csv`(126 정책), `candidates.csv`(1,539), `accepted_candidates.csv`(386 판정) |
| **s5_search_current** | 2026 재검색 (15) | `candidates.csv`(1,129), `accepted_current.csv`(66) |
| **s6_old_corpus** | 옛 코퍼스 (13·14) | `accepted_docs.csv`(68, 옛 채택 목록), `review_overrides.csv`(60, 판정 변경 기록), `manual/accepted_manual.csv`(5, 브라우저로 직접 받은 문서), `corpus/manifest.csv`(68) |
| **s7_recollect** | 재수집 (16) | `search_candidates.csv`(1,963, 검색 후보), `youthcenter_attach_144.csv`(147, 온통청년 상세 첨부 조회), `core_survey.csv`(33, 이미 조사한 정책), `s16_policy_summary.csv`(135)·`_targets_630new.csv`(157, 정책별 확보 상태·형식), `s16_core_review_ai.csv`(51, AI 핵심 문서 판정), `old_corpus_check.csv`(71, 옛 코퍼스 대조), `review/review_index.csv`(25, 예전 검토표) |

## 3. 확인된 불일치 (2026-12-13)
- ~~**스크립트 상단 설명(docstring)의 경로가 옛날 그대로.**~~ → 해결(2026-12-13): 18개 스크립트 docstring을 실제 코드 경로에 맞춤(코드 줄은 변경 없음). `data_collection/README.md`의 실행 순서 표는 여전히 정리 전 경로 기준(안내 문구로 표시).
- `01_api/probe/`와 `archive/s1/html/`은 설명에는 나오지만 실제로는 없다(정리 때 삭제).
- ~~`policies_corpus_readable.json`은 옛 코퍼스(41개) 기준이라 현재는 쓰지 않는 파일. 남길지 지울지 미정.~~ → 삭제 결정(2026-12-13, 사용자가 직접 삭제). `export_readable_json.py`를 다시 돌리면 옛 manifest 기준으로 다시 생긴다(docstring에 표시).
- 11·15번은 검색 캐시를 `archive/s3·s4·s5/naver/`에 두는데 이 폴더는 2026-12-12 정리 때 지워졌다. 다시 실행하면 검색 API를 다시 호출한다(16번만 `cache/naver/` 사용). 다시 돌릴 일이 없는 옛 단계라 코드는 그대로 두고 docstring에 표시.
