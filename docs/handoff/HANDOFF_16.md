# HANDOFF_16 — 청년정책 RAG 리빌딩 16차 인수인계

- 작성일: 2026-12-13 (작업 세션: 2026-12-13 02:24 ~ 03:57)
- 이전 문서: [HANDOFF_15.md](HANDOFF_15.md)
- 기준 문서: [PROJECT_CONTEXT.md](../../PROJECT_CONTEXT.md), [README.md](../../README.md), [PROJECT_STRUCTURE_GUIDE.md](../PROJECT_STRUCTURE_GUIDE.md) **(신설)**, [HIGHLIGHTS.md](../HIGHLIGHTS.md) **(신설)**, [METADATA_SCHEMA.md](../METADATA_SCHEMA.md)

## 한 줄 요약

재설계 결과를 사용자 PC에서 검증(pytest 27 통과, Streamlit 실행)하고 HANDOFF_15의 '계획과 다르게 한 점' 4개를 **전부 유지**로 확정했다. 폴더 구조 설명서(`PROJECT_STRUCTURE_GUIDE.md`)와 **README 재료용 강조점 기록(`HIGHLIGHTS.md`)**을 만들고, 수집 단계 강조점 8개를 정리했다(이전 팀 코퍼스 실측 비교 포함). 노션에 '강조점 요약' 페이지를 만들었다. **RAG 베이스라인·평가셋 설계는 계획만 제시, 결정 대기.**

## 현재 상태

### git (로컬만, push 안 함)
| 커밋 | 내용 |
|---|---|
| `df92748` | docs: HIGHLIGHTS (목적 문구 추가분) |
| `d1de509` | docs: HIGHLIGHTS 추가 |
| `d3aacfb` | docs: 수집 스크립트 docstring 경로를 현재 폴더 구조에 맞춤 |
| `367e285` | docs: PROJECT_STRUCTURE_GUIDE, HANDOFF_15 추가 |
| `10c59ad` | refactor: RAG 모듈 구조 재설계 |

- 작업 폴더 깨끗함(이 문서만 미커밋). 커밋은 사용자가 직접(클로드는 삭제 권한이 없어 git 잠금 파일을 못 지움)
- 클로드 권한: `youth_policy_rebuild` 읽기·쓰기, `~/youth_policy`(이전 팀 프로젝트) 읽기 전용

### 주요 파일 md5
| 파일 | md5 | 비고 |
|---|---|---|
| `data/raw/metadata/policies.csv` | `be8f6df7` | 변경 없음 |
| `data/raw/metadata/documents.csv` | `ac94989d` | 변경 없음 |
| `docs/HIGHLIGHTS.md` | `070fedf9` | 신설 |
| `docs/PROJECT_STRUCTURE_GUIDE.md` | `4b339ccb` | 신설 후 '확인된 불일치' 해결 표시 |
| `data/README.md` | `3c3d02e5` | `04_corpus/` 줄 삭제 (git 제외 폴더) |
| `data_collection/README.md` | `d7c5076a` | 경로 안내 문구 수정 |

### 환경
- 사용자 venv는 **uv로 만든 것**이라 pip이 없다 → 설치는 `uv pip install -r requirements.txt` / `uv pip install 패키지`
- 사용자 PC에서 `pytest` 27개 통과, `streamlit run app/streamlit_app.py` 정상 실행 확인 (2026-12-13)
- 작업 VM: `$HOME`(/sessions) 디스크 가득 참. `/tmp/yp`는 다른 사용자 소유라 못 씀 → `mktemp -d /tmp/ypXXXX`로 새 폴더 사용. pymupdf는 `pip install --target <폴더>/lib`

## 이번 세션 사용자 결정 (시간순)

| # | 결정 |
|---|---|
| 1 | 폴더 구조·수집 단계 설명을 `docs/PROJECT_STRUCTURE_GUIDE.md` 한 파일로 저장 |
| 2 | HANDOFF_15 '계획과 다르게 한 점' **4개 전부 유지**: ① yaml 키 `chunker`·`embedder`·`generator`·`query_extractor` ② `requirements.txt` = `-e .[dev]` 한 줄 ③ METADATA_SCHEMA 경로 수정 ④ 필터 판정·soft 재정렬·색인/질의 흐름 코드 유지 |
| 3 | 정리 3건 진행: `data/README.md`의 `04_corpus/` 줄 삭제, 수집 스크립트 18개 docstring 경로 수정(코드 줄 변경 없음), `01_api/policies_corpus_readable.json` 삭제(사용자 직접) |
| 4 | 강조점은 단계별 파일을 따로 만들지 않고 **`docs/HIGHLIGHTS.md` 하나에 통일**. 목적 = **나중에 GitHub README를 만들기 위한 재료**. 노션에는 요약본을 따로 둠 |
| 5 | 수집 단계 강조점 확정(8개): robots.txt 준수 / 공공 출처만 / 양보다 질(이전 팀 코퍼스 대비) / 분야 균형 / API·PDF 불일치 → PDF 기준 답변 / 최종 53개 전부 사람 검토 / 온통청년 API JSON을 메타데이터로 활용 / 수집 깔때기 |
| 6 | 강조점에서 **제외**: 실패 후 방향 전환, 디테일(매직 바이트 등), 정직하게 밝힐 점(규칙 예외 문서·사본 8개·참여기반 0개) |
| 7 | **최종 코퍼스 53개 전부 유지** — 규칙과 어긋나는 4개도 유지: `P10-1`(23쪽 전부 가로형), `P29-1`(4쪽 가로형), `P31-2`·`P31-3`(Microsoft Print To PDF) |
| 8 | 품질 추적(Traceability) 방법도 HIGHLIGHTS·노션에 포함 |

## 작업 결과

### 1. `docs/PROJECT_STRUCTURE_GUIDE.md` (신설)
- 1부: 전체 폴더 구조, `src/youth_rag/`(자료형·부품 9종·레지스트리·설정·공통 필터·파이프라인), 질문 처리 흐름, 동작하는 것/없는 것
- 2부: 수집 5단계 흐름(숫자), 스크립트 01~18·common·export_readable_json 설명, `data/collection/`(01_api·02_targets·03_corpus_review·cache·archive s1~s7) 파일별 행 수

### 2. 수집 스크립트 docstring 정리
- 18개 파일의 맨 위 설명만 실제 코드 경로로 수정(약 70줄). 18번·common은 그대로
- 검증: py_compile 통과, 파일마다 docstring 뒤 코드가 직전 커밋과 md5 동일, 설명문에 옛 경로 0
- 11·15번 docstring에 "archive의 naver 캐시 폴더는 삭제됨 → 재실행 시 API 재호출" 한 줄, export_readable_json에 "corpus_readable은 옛 코퍼스 기준, 사용 안 함" 한 줄
- **남은 것(승인 범위 밖이라 안 고침):** 코드 안 출력·도움말 문구 4곳에 옛 경로 — 02번 완료 메시지, 06번 오류 메시지, 10번 완료 메시지, 11번 `--all` 도움말. 동작 영향 없음

### 3. `docs/HIGHLIGHTS.md` (신설) — README 재료
- 1장 데이터 수집 [완료]: 위 결정 5의 8개 항목, 숫자마다 근거 파일
- 2장 품질 추적 설계: 구현된 것(Answer 객체, 청크→원문, chunk_id/index_id·config 사본, parsed/chunks 보존, 프롬프트·설정 git, Streamlit) / **추가할 것 [계획]**(질의 로그 jsonl, 단계별 순위 보존, 실행 정보, 토큰·비용, 실패 유형 라벨, logging)
- 3~5장(베이스라인·평가셋·실험): 제목만

### 4. 이전 팀 코퍼스 실측 비교 (`~/youth_policy`)
| | 이전 팀: 주택 | 이전 팀: 금융 | 이번 |
|---|---|---|---|
| 문서 | 25 (`data/raw/*.pdf`) | 45 (`finance_documents.json`, 원본 PDF 없음) | 53 |
| 웹 캡처·인쇄 PDF (creator/producer 기준) | 2 | **40 (89%)** | 2 (P31-2·3) |
| 1~2쪽 문서 | 0 | **12 (27%)** | 3 |
- 이전 문제는 금융(주택도시기금 웹페이지 캡처 조각)에 몰림. 이전 주택은 공식 공고문이라 품질 괜찮음. 이전 코퍼스는 사실상 주거 한 분야
- 측정 스크립트는 VM 임시 폴더에만 있었음(보존 안 됨). 재측정 방법: pymupdf로 쪽수·쪽당 글자·가로형·metadata creator/producer

### 5. 노션
- '청년정책 RAG 프로젝트' 아래 **'강조점 요약'** 페이지 신설: https://app.notion.com/p/434072579c5d817f8872e89cc1969556 (HIGHLIGHTS 요약, 숫자 원본은 저장소 문서)
- 연결된 노션 = 본인 워크스페이스 '황인호' 확인함
- 기존 '청년정책 RAG 프로젝트' 본문은 HANDOFF_12까지 내용. 13~16 미반영

## 미해결·주의

- **RAG 베이스라인·평가셋 설계 계획 결정 대기** (아래 '다음 작업' 1)
- 참여·기반 분야: 대상 7개 → 코퍼스 0개, 원인 미정리 (강조점에서는 제외했지만 면접 대비로 필요)
- 코드 안 옛 경로 문구 4곳 (위 2번)
- HANDOFF_15에서 이어진 것: 공유 문서(일상돌봄) 청크 처리 잠정, 부품 의존성 미추가, `author_org` 비사본 미검증, 코드표 비공식, 사본 8개 원본 미발견

## 다음 작업

1. [ ] **RAG 베이스라인·평가셋 설계** — 계획은 이번 세션에 제시함. 사용자 결정 4가지 필요:
   - ① 임베딩·생성 LLM: (a) 전부 API / (b) 임베딩 로컬 bge-m3 + 생성 API / (c) 전부 로컬. 쓸 수 있는 API 키와 GPU 유무
   - ② 평가셋 규모·작성: 추천 약 80문항, AI 초안 + 사용자 검토, dev/test 분리
   - ③ 생성 채점: 추천 LLM 판정 + 사람 일부 재채점(일치율 확인)
   - ④ 평가셋 저장: 추천 `.gitignore`에 `!data/evaluation/` 예외 추가해 git 관리
   - 제시한 베이스라인 추천안: pymupdf / preprocessor none / 재귀 분할 500·50 / 임베더 ① / Chroma / dense top_k 5 / reranker none / 생성기 ① / query_extractor 없음(필터 비교 1단계)
   - 평가셋 유형: A 단일 정책 사실, B 조건 기반 추천, C 신청 가능 여부(6/30), D 버전 비교, E 답 없는 질문, F 정보 충돌(기상기후). 정답: doc_id·page, 핵심 사실 2~3개, 정답 조건
   - 지표: Recall@5·MRR, 필드별 정밀도·재현율·hard 오추출 비율, 정답성·충실도·출처 정확도·거절률, 지연·비용
   - 코퍼스 특징: 2,012쪽, 쪽수 중간값 11, 매뉴얼 6개(93~318쪽)가 쪽수 약 65% → 큰 문서 편중이 실험 가설 소재
   - 산출물: `docs/BASELINE_DESIGN.md` + 평가셋 스키마·샘플 10문항. HIGHLIGHTS 2.2의 추적 장치도 설계에 포함
2. [ ] 설계 완료 후 HIGHLIGHTS 3·4장과 노션 '강조점 요약' 갱신
3. [ ] 베이스라인 구현체 + 계약 테스트 + 추적 장치(질의 로그 등) + 공유 문서 청크 처리 확정
4. [ ] 노션 '청년정책 RAG 프로젝트' 본문에 HANDOFF_13~16 반영
5. [ ] (선택) 코드 안 옛 경로 문구 4곳 수정, 참여·기반 0개 원인 정리
6. [ ] (나중에) GitHub 원격 저장소 생성·push, HIGHLIGHTS를 바탕으로 README 작성

## 기여 구분

- **사용자:** PC에서 설치·pytest·Streamlit 실행 확인, 4개 차이 유지 결정, 정리 범위 승인, 커밋 4회·JSON 삭제 직접 실행, 강조점 항목 선정(robots·공공 출처·이전 대비 품질·분야 균형·API/PDF 불일치 답변 기준·사람 검토·API JSON 메타데이터 활용 추가, 방향 전환·디테일·한계 항목 제외), 강조점 문서 단일화와 README 재료 목적 지정, 코퍼스 전부 유지 결정
- **클로드:** HANDOFF_15 대조(커밋·md5), 폴더 구조·수집 단계 설명과 PROJECT_STRUCTURE_GUIDE 작성, uv venv 원인 진단, docstring 일괄 수정·코드 불변 검증, 강조점 후보 제안과 사실 확인(사람 검토 75/77, API·PDF 불일치 사례), 이전 팀 코퍼스 실측 비교, 추적 장치 점검, HIGHLIGHTS·노션 요약·인수인계 작성
  - 실수·주의: ① 처음 '사람 검토 전부'로 표현했다가 검토표 확인 후 '최종 53개 전부'로 정정 ② 이전 코퍼스 '표만 있는 1쪽' 사례는 데이터에서 특정하지 못함(1~2쪽 문서는 모두 웹 캡처 조각)

## 새 세션 시작 프롬프트

```markdown
청년정책 RAG 리빌딩을 이어서 진행해.
작업 폴더 youth_policy_rebuild를 연결했어. docs/handoff/에서 번호가 가장 큰 HANDOFF 파일, docs/HIGHLIGHTS.md, docs/PROJECT_STRUCTURE_GUIDE.md를 먼저 읽어.

HANDOFF_16 '다음 작업' 1번(RAG 베이스라인·평가셋 설계)부터 진행할 거야. 결정해야 할 4가지(임베딩·LLM, 평가셋 규모, 채점 방식, 평가셋 저장 위치)를 다시 정리해서 물어봐 줘.
```
