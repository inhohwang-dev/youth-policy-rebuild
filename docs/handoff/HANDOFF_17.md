# HANDOFF_17 — 청년정책 RAG 리빌딩 17차 인수인계

- 작성일: 2026-12-13 (작업 세션: 2026-12-13 03:57 ~ 05:55)
- 이전 문서: [HANDOFF_16.md](HANDOFF_16.md)
- 기준 문서: [PROJECT_CONTEXT.md](../../PROJECT_CONTEXT.md), [HIGHLIGHTS.md](../HIGHLIGHTS.md) **(3장 신설)**, [PROJECT_STRUCTURE_GUIDE.md](../PROJECT_STRUCTURE_GUIDE.md), [METADATA_SCHEMA.md](../METADATA_SCHEMA.md)

## 한 줄 요약

베이스라인을 "그냥 단순하게"가 아니라 **코퍼스 측정 → 특징(F1~F10) → 예측(H1~H9) → 베이스라인** 순서로 설계하기로 했다. 코퍼스 측정 스크립트(`scripts/analyze_corpus.py`)를 만들고, 청커(recursive + 개조식 경계)·청크 800 / overlap 100을 측정 근거로 확정했다. 평가셋 300문항(6유형)과 로더 평가(쪽 이미지 + 멀티모달 LLM) **상세 계획을 제시했고 사용자 결정 4가지 대기 중.**

## 현재 상태

### git (로컬만, push 안 함)
- HEAD `4119bfd` (docs: HANDOFF_16 추가). **이번 세션 변경은 전부 미커밋** — 사용자가 직접 커밋할 것
  - `M docs/HIGHLIGHTS.md` (3장 신설)
  - `M configs/baseline.yaml` (chunker size 500→800, overlap 50→100)
  - `?? scripts/analyze_corpus.py` (신설)
  - `?? docs/handoff/HANDOFF_17.md` (이 문서)
- HANDOFF_16에는 "HANDOFF_16 미커밋"으로 적혀 있었으나 실제로는 커밋돼 있었음(사용자가 세션 후 커밋). 그 외 HANDOFF_16과 저장소 상태(md5 6개) 일치 확인

### 주요 파일 md5
| 파일 | md5 | 비고 |
|---|---|---|
| `docs/HIGHLIGHTS.md` | `fdcc4d77` | 3장 추가 |
| `configs/baseline.yaml` | `ad85f435` | chunker 800/100 |
| `scripts/analyze_corpus.py` | `514e8be8` | 신설 |
| `data/raw/metadata/policies.csv` | `be8f6df7` | 변경 없음 |
| `data/raw/metadata/documents.csv` | `ac94989d` | 변경 없음 |

### 권한·환경
- 클로드 권한: `youth_policy_rebuild` 읽기·쓰기, `~/youth_policy`(이전 팀)·`~/youth_policy_v2` 읽기 전용
- 측정은 클라우드 컨테이너에서 실행(PDF 53개를 device_stage_files로 올림). 사용자 PC에서 `artifacts/analysis/` 결과 파일은 **아직 생성 안 됨** → 필요하면 `python scripts/analyze_corpus.py` 실행(표 감지 포함 약 13분, `--no-tables` 수 초, 토큰 수는 `tiktoken` 있을 때만)
- 사용 가능 API: **OpenAI 키 있음**. Cohere는 리랭킹 단계에서 사용자가 알려주기로 함
- Upstage 가격(2026-12 확인): Standard $0.01/쪽, Enhanced $0.03/쪽(VAT 별도). 2,012쪽 기준 Standard 약 $20

## 이번 세션 사용자 결정 (시간순)

| # | 결정 |
|---|---|
| 1 | 베이스라인은 **단순하게** 가되, **이유 없이 단순하게 만들지 않는다** — 도메인·코퍼스 분석 → 예측 → 전략으로 정한다 |
| 2 | 로더 후보: **pypdf, pymupdf, pdfplumber, docling**. Upstage는 비용 보고 결정 |
| 3 | 코퍼스 특징 조사와 예측을 **베이스라인 설계의 강조점**으로 HIGHLIGHTS에 기록 |
| 4 | 청커 = **recursive**(`RecursiveCharacterTextSplitter`) + 개조식 기호 경계 |
| 5 | overlap은 넣되 **고정(실험 축 아님)** — 최종 **100자** |
| 6 | **메타데이터 사용 vs 미사용 비교 실험을 반드시 기록**(H9, 필수 실험) |
| 7 | 청크 크기 **800자** (`□` 항목 길이 측정 근거). 개조식 관례(`□ → ○ → - → ※`)를 청커·크기·overlap 설정 근거로 기록 |
| 8 | 임베딩 = **OpenAI text-embedding-3-small**, 생성 = OpenAI 소형 모델(모델명은 구현 때 확정), 리랭커 = 베이스라인 없음(Cohere는 나중) |
| 9 | 평가셋 **300문항**: 단순 사실 90 / 지원 자격·조건 60 / 다중 조건 추론 45 / 정책 비교·복합 30 / 신청 절차·서류 45 / 답변 불가·범위 밖 30 |
| 10 | 로더 평가 = **PDF 쪽 이미지 선별 → 멀티모달 LLM** 방식 |

## 작업 결과

### 1. 이전 프로젝트 부품 조사 (사용자 질문에 답함)
| 단계 | 이전 팀(`~/youth_policy`) | v2 확정 |
|---|---|---|
| Loader | pypdf → pdfplumber → Upstage(`split=page`) | Upstage (5종 중 pdfplumber만 실험상 탈락) |
| Chunker | 2단: 마크다운 헤더·키워드 → Recursive 850/100 | table_aware 1200 / o15% |
| Embedder | text-embedding-3-small | KURE-v1 (bge-m3와 구분 불가) |
| Store | Chroma | Chroma (5종 품질 동일) |
| Retriever | BM25+벡터 앙상블, MultiQuery | hybrid (MMR 해로움, MultiQuery 무효과) |
| Reranker | bongsoo/kpf-cross-encoder-v1 | Cohere rerank-v4.0-fast (유일하게 성능 향상, 재현됨) |
- 근거: `~/youth_policy/기술선택근거_WHY_청년정책RAG.md`, `core/*.py`, `config.py` / v2는 `docs/파이프라인_확정.md`·`docs/v2_최종보고서.md`

### 2. `scripts/analyze_corpus.py` (신설)
- 입력 `data/raw/metadata/documents.csv` + `data/raw/pdf/`, 출력 `artifacts/analysis/corpus_profile.json`·`.md`
- 측정: 쪽·글자·토큰, 한글/한자/영문/숫자 비율, 저텍스트·가로형 쪽, 표(find_tables), 개조식 기호, 쪽 번호 줄, 날짜·금액·나이·법령 수, 정책명 등장 횟수, 버전 문서 10자 조각 겹침률, `□`/`○` 항목 길이 분포
- 공유 문서 P25·26-1은 한 번만 측정. 컨테이너에서 전체 실행(표 포함) 오류 0 확인
- **실수·정정:** 처음 임시 측정에서 P25·26-1을 일부 항목에 두 번 셌음 → 스크립트 결과로 HIGHLIGHTS 숫자 정정(날짜 848→795, 금액 1,898→1,511, "만 N세" 145→113, 법령 1,146→1,025, 표 있는 문서 50→49 등). 결론 영향 없음

### 3. 측정 결과 요약 (상세는 HIGHLIGHTS 3.1)
- 53개 PDF · 2,012쪽 · 공백 제외 133만 자 · OpenAI 토큰 약 174만(한국어 1자 ≈ 1.3토큰)
- F1 한글 78% / F2 60쪽 이상 8개 문서가 글자 68% / F3 표 49개 문서·808쪽 / F4 개조식(`□` 43개 문서) / F5 정책명 0회 문서 10개 / F6 버전 겹침 최대 0.99 / F7 숫자 많음 / F8 저텍스트 111쪽 / F9 쪽 번호 줄 36개 문서 / F10 질문·문서 말투 차이
- 청크 크기 근거: `□` 항목 724개, 중앙값 112자, 90% 1,009자. 한 청크에 통째로: 500자 81% / **800자 87%** / 1,000자 90% / 1,200자 91%

### 4. `docs/HIGHLIGHTS.md` 3장 신설
- 3.1 코퍼스 특징 F1~F10 (실측·영향·측정 주의·근거 스크립트) + 청크 크기 측정
- 3.2 예측 H1~H9 (H9 메타데이터 사용 여부 = **필수 실험**)
- 3.3 확정 결정: 청커(개조식 관례 근거 + P34-1 예시) / 크기 800 / overlap 100 고정 / 메타데이터 비교 필수

### 5. 베이스라인 구성 (현재 합의 상태)
| 단계 | 선택 | 상태 |
|---|---|---|
| Loader | pymupdf (4종 비교 기준) | 합의 |
| 전처리 | 쪽 번호 줄 제거 + 공백 정리 | 제안(명시 확정 전) |
| Chunker | recursive + 개조식 구분자, 800/100 | **확정** |
| Chunk header(정책명 붙이기) | 없음 → 첫 개선 실험(H3) | 합의 |
| Embedder | text-embedding-3-small | **확정** |
| Store | Chroma | 합의 |
| Retriever | dense top-5 + `version_status=latest` 필터 | 합의 |
| Reranker | 없음 | **확정** |
| Generator | OpenAI 소형 모델(구현 때 모델명 확정) | 확정 |
- 메타데이터 비교(H9)는 **① 없음 → ② 버전 필터만 → ③ 버전 + 조건 필터** 3단계로 제안함

## 제시한 상세 계획 (결정 대기)

### 로더 평가 (쪽 이미지 + 멀티모달 LLM)
- 쪽 단위 특징으로 6개 층 자동 분류 후 약 70쪽 표본(시드 42): 일반 텍스트 15 / 단순 표 15 / 복잡 표 15 / 개조식 10 / 가로형·다단 8 / 스캔 7. 문서당 최소 1쪽, 큰 매뉴얼은 문서당 최대 5쪽. 부적격만 육안 재배정
- 정답 방식 추천 **(a)**: 멀티모달 LLM이 2회 독립 전사 → 불일치만 사람 확정 → 로더 출력과 코드로 비교. (b) LLM 직접 채점은 보조
- 지표: 문자 F1, **숫자 회수율**, 읽기 순서, 표 셀 회수율·구조, 개조식 보존율, 처리 시간. 층별 페어드 비교 + 부트스트랩, 판정 규칙 사전 고정
- 최종 로더 선택 = 파싱 정확도 + 평가셋 검색 점수

### 평가셋 300문항
- 유형별 가설 연결: ① 표·숫자·정책명 없음 / ② `※` 예외 / ③ 다중 조건 + **6/30 신청 가능 여부(제안)** / ④ 다문서 + **버전 비교(제안)** / ⑤ 목록형 / ⑥ 범위 밖·제외 정책·문서에 없는 세부(각 10)
- 정책당 4~15문항, 큰 문서 문항 상한, 특징 태그(`table`, `exception`, `numeric`, `no_policy_name`, `multi_doc`, `version`)
- 스키마(`data/evaluation/eval_v1.jsonl`): qid, type, question, answer_facts, gold[{doc_id, page, evidence}], conditions, answerable, tags, policy_ids, split, author, reviewed
- 생성: 시범 30 → 프롬프트 수정 → 270. 근거 구간 먼저 고르고 질문 생성, 질문·근거 단어 겹침률 하한·상한(v2 실패 교훈), 인용 원문 존재·중복·분포 자동 점검, 사람 검토
- 분할 dev 100 / test 200(유형 층화, test 사전 동결)
- 지표: Recall@5·MRR·Hit@5 / 필터 필드별 정밀도·재현율·오제외율 / 정답률·충실도·출처·**숫자 정확 일치**·거절 정확도 / 지연·토큰·비용. LLM 채점 + 사람 60문항 재채점 일치율

### 진행 단계 A~I
A `docs/BASELINE_DESIGN.md` + 사전등록 → B 쪽 표본 동결(`scripts/sample_loader_pages.py`) → C 멀티모달 2회 전사 → D 로더 4종 파싱·채점 → E 시범 30문항 → F 270문항 → G dev/test 동결 → H 베이스라인 구현·질의 로그·계약 테스트 → I 베이스라인 측정·HIGHLIGHTS 갱신. (B~D와 E~F는 병행 가능)

## 미해결·주의

- **사용자 결정 4가지 대기**: ① 로더 정답 방식 (a) 여부 ② 버전 비교 → ④, 6/30 신청 가능 여부 → ③ 편입 동의 ③ dev 100 / test 200 ④ 사람 검토 범위(300 전수 vs ③④⑥ 105 전수 + 나머지 표본)
- 전처리(쪽 번호 줄 제거)는 제안만 했고 명시 확정 전
- `.gitignore`가 `data/` 전체 제외 → 평가셋을 git으로 관리하려면 `!data/evaluation/` 예외 필요(HANDOFF_16 결정 ④, 미결)
- `artifacts/analysis/` 결과는 사용자 PC에 없음(스크립트 실행 필요). HIGHLIGHTS 숫자의 근거는 이 스크립트
- 측정 주의: 표 감지는 pymupdf 자동 감지(과대·과소 가능), 저텍스트 쪽에 빈 쪽·표지 포함, 겹침률 대략값
- HANDOFF_16에서 이어진 것: 참여·기반 분야 0개 원인 미정리, 코드 안 옛 경로 문구 4곳, 공유 문서 청크 처리 잠정, 사본 8개 원본 미발견, 노션 본문 HANDOFF_13~ 미반영

## 다음 작업

1. [ ] 이번 세션 변경 커밋 (사용자): HIGHLIGHTS, baseline.yaml, analyze_corpus.py, HANDOFF_17
2. [ ] 위 결정 4가지 받기
3. [ ] **A단계**: `docs/BASELINE_DESIGN.md` 작성 — 베이스라인 구성·근거, 로더 평가 설계, 평가셋 설계, 지표, 판정 규칙(사전등록), 추적 장치(HIGHLIGHTS 2.2)
4. [ ] B~I 단계 순서대로 (각 단계 시작 전 승인)
5. [ ] 노션 '강조점 요약'에 HIGHLIGHTS 3장 반영(원하면)

## 기여 구분

- **사용자:** 베이스라인을 도메인·코퍼스 분석으로 정하라는 방향 제시(정부 문서·한글 특징 예시), 로더 후보 4종 지정, 청커 recursive·overlap·크기 결정, 메타데이터 비교 실험 필수 지정, 평가셋 300문항 6유형 비율 설계, 로더 평가를 멀티모달 LLM 방식으로 지정, `□` 기호 출처 확인 요청
- **클로드:** 이전 팀·v2 부품 조사, Upstage 가격 확인, 코퍼스 측정(53개 PDF)·특징 F1~F10·예측 H1~H9 도출, `□` 항목 길이 측정과 800/100 제안, `analyze_corpus.py` 작성·검증, HIGHLIGHTS 3장·yaml 수정, 로더 평가·평가셋 상세 계획 작성
  - 실수: 임시 측정에서 공유 문서 이중 집계 → 스크립트 재측정으로 정정. 초기 버전 겹침률 계산을 조각 간격 3으로 해 과소 추정했다가 간격 1로 재계산

## 새 세션 시작 프롬프트

```markdown
청년정책 RAG 리빌딩을 이어서 진행해.
작업 폴더 youth_policy_rebuild를 연결했어. docs/handoff/에서 번호가 가장 큰 HANDOFF 파일과 docs/HIGHLIGHTS.md(특히 3장)를 먼저 읽어.

HANDOFF_17 '미해결·주의'의 결정 4가지를 다시 정리해서 물어보고, 답을 받으면 A단계(docs/BASELINE_DESIGN.md 작성)부터 진행해.
```
