# HANDOFF_14 — 청년정책 RAG 리빌딩 14차 인수인계

- 작성일: 2026-12-12 (작업 세션: 2026-12-12 02:37 ~ 03:28)
- 이전 문서: [HANDOFF_13.md](HANDOFF_13.md)
- 기준 문서: [PROJECT_CONTEXT.md](../../PROJECT_CONTEXT.md), [COLLECTION_CRITERIA.md](../COLLECTION_CRITERIA.md), [data/README.md](../../data/README.md), **[METADATA_SCHEMA.md](../METADATA_SCHEMA.md) (신설)**, **[API_CODE_TABLE.md](../API_CODE_TABLE.md) (신설)**

## 한 줄 요약

메타데이터 스키마를 확정하고(`docs/METADATA_SCHEMA.md`), 온통청년 API 코드표를 찾아 기록했으며(`docs/API_CODE_TABLE.md`), **`18_build_corpus.py`로 RAG 입력용 최종 코퍼스 `data/04_corpus/`를 만들었다** (정책 36 / PDF 53, 검증 10개 통과, 재실행 결과 동일).
HANDOFF_13 다음 작업 1·2번 완료.

## 현재 파일 상태 (중요)

| 파일 | md5 | 상태 |
|---|---|---|
| `data/04_corpus/pdf/*.pdf` | | **신설. 53개.** 새 이름 `P01-1_정책명_종류_연도.pdf` (공유 문서 `P25·26-1_…`). 원본은 `03_corpus_review/` 그대로 |
| `data/04_corpus/policies.csv` | `be8f6df7` | **신설.** 36행 = `policy_id` + API 필드 40(코드 → 한글) + 계산 필드 8 |
| `data/04_corpus/documents.csv` | `ac94989d` | **신설.** 54행 (문서 53 × 정책, 일상돌봄 공유 문서 2행) |
| `data/03_corpus_review/review_to_plcyno.csv` | `662c5893` | **신설.** 검토번호 → plcyNo·사본 여부 (54행). 18번 입력. HANDOFF_13의 일회성 읽기용 JSON에서 추출 |
| `data/03_corpus_review/review_list.csv` | `05cadc8a` | 변경 없음 (확정 목록의 단일 출처) |
| `data/01_api/policies_final_corpus.jsonl` | `39c59423` | 18번으로 다시 생성 — **이전 일회성 결과와 바이트 단위 동일**(재현 확인) |
| `data/01_api/policies_final_corpus_readable.json` | `4577f04a` | 18번으로 다시 생성. 코드 → 한글 이름, `policy_id`·계산 필드·확정 문서(documents 행) 포함 |
| `data_collection/18_build_corpus.py` | `b1b7fef9` | **신설** |
| `data_collection/code_table.py` | `48a6aaaf` | **신설.** 코드 63개 사전 + `to_name()` (모르는 코드는 KeyError) |
| `docs/METADATA_SCHEMA.md` | `bb446b60` | **신설.** 필드 역할·근거, 결정 9개, 질문 조건 추출 설계, `ask_llm` 비교 |
| `docs/API_CODE_TABLE.md` | `acc2ad76` | **신설.** 코드표 + 출처 + 837건 대조 검증 |
| `data/README.md` | `64b16416` | 04_corpus 행 추가, 03_corpus_review 설명 보강 |
| `data_collection/README.md` | `433824e7` | 18번·code_table 행 추가 (10~17번 행은 아직 없음) |

- data 전체: 파일 583개, 163MB(04_corpus PDF 복사분 72MB 증가), CSV 37개.
- 프로젝트 폴더는 이번 세션에서 쓰기 권한만 받았다(삭제 권한 없음). 18번은 재실행 시 파일을 지우지 않고 덮어쓴다.

## 이번 세션 사용자 결정 (시간순)

| # | 결정 |
|---|---|
| 1 | 필드 구성을 필수/애매/제외로 다시 검토 → **hard filter / soft filter 구분**으로 재정리. 분명한 것은 hard, 애매하거나 PDF와 다를 수 있는 것은 soft |
| 2 | 필드에 **버전(2026, 2025 …)** 추가, 과거/최신 PDF 구분 → `version`(사업 연도), `version_status`(latest/past) |
| 3 | 코드표를 찾아보고 없으면 코드 필드 제거 → **찾음(비공식, 837건 대조 일치) → 사용**, 내용 기록 |
| 4 | 필드는 클로드 추천 방식으로 진행, 문제가 발견되면 추후 수정 (아래 결정 9개 일괄 확정) |
| 5 | **연도 53개 모두 사람 검토 완료, 모두 맞음** (과거 버전 8개 포함) |
| 6 | 18번 계획 승인 → 실행 |

확정된 스키마 결정 (`METADATA_SCHEMA.md` 6장): ① API 필드 hard 3 / soft 18 / 답변 17 / 추적 2 / 제외 21 ② 대분류는 사용자가 직접 말하면 hard, 추측이면 soft ③ 코드 필드 한글 변환 ④ `meta_conflict` 열 ⑤ 버전 = 사업 연도, `version_status`는 기본 latest만 검색하는 hard ⑥ 나이 0~0 = 제한 없음(빈 값, 통과) ⑦ 값이 여러 개인 코드 필드는 정책 표에만(청크 X) ⑧ 정책 번호 분야 → 정책명 순 P01~P36, 검토 번호는 `review_no` ⑨ 질문 조건 추출 = LLM 구조화 출력 + 규칙 검증

## 작업 결과

### 1. 필드 분류 (API 61개 = 60 + scope)
- hard: `plcyNo`, `lclsfNm`(조건부), `scope`
- soft: 중분류·키워드, 신청기간 구분·기간, 사업기간 3개, 나이 3개, 소득 구분, 선착순, 코드 6종(혼인·취업·학력·전공·특화·제공방법)
- 답변·카드 17개(설명·지원내용·신청방법 등 문장, 기관명, 링크), 추적 2개(등록·수정일)
- 제외 21개(기본계획 코드, 승인상태, 기관 코드, 등록기관, 담당자명, 소득 금액, 지원규모제한여부, 조회수, zipCd)
- 대분류 4종이지만 이름과 분류가 엇갈리는 정책이 있음(기업인력애로센터 '취업 지원' = 교육･직업훈련, 청년주택드림청약통장 = 주거 등) → 추측 시 soft

### 2. 코드표
- 공공데이터포털 API 페이지에는 코드표 없음. GitHub `sjungwon03/data-go-youth-policy-mcp`의 `docs/api-reference.md`에서 발견("공식 문서와 제공된 코드표 기준")
- 837건 대조: 신청·사업기간 구분과 날짜 유무, 소득 구분과 금액·문장 유무가 정확히 대응, 나머지 코드 범위도 표와 일치
- `sprtTrgtAgeLmtYn`은 표에 없음: Y 421건 중 373건이 0~0 → Y = 제한 없음 추정

### 3. 이전 팀 프로젝트 `ask_llm` 확인 (사용자 요청)
- `youth_policy` 현재 main에는 없고 git 기록에만 있음(`feature/askllm`, 2026-04-27 "askllm 추가")
- 역할: LLM 7개 항목 추출 → 전역 `state` 누적 → 대상만 있으면 통과(지역·분야 기본값 채움) → 검색 질문 2개 작성 또는 되묻기. **뽑은 값을 필터로 쓰지 않음**
- 가져올 점(명시 우선·애매하면 null, 허용값, 예시, JSON 강제)과 피할 점(전역 상태, 기본값 채움, 근거 확인 없음)은 `METADATA_SCHEMA.md` 5장

### 4. `18_build_corpus.py` 실행 결과
- 검증 10개 OK: 정책 36 / 문서행 54·파일 53 / 정책당 ≤3 / 분야 10·10·10·6 / past 8 / 신청상태 가능·불확실만 / 사본 8 / 보조 문서 = 사람 판정 보조(6) / 쪽수 31개 일치 / pdf 폴더에 목록 밖 파일 없음
- md5 53개 일치(복사 시 assert), 2회 실행 결과 동일
- 신청상태: 가능 35 / 불확실 1(기상기후, meta_conflict)
- 나이 빈 값(0~0) 12개
- 쪽수는 pymupdf, 없으면 pypdf로 셈 (작업 VM에는 pypdf만 있음)

## 미해결·주의

- **`meta_conflict`는 기상기후 1개만 Y — 사용자 확인 필요.** 계획에는 3개(기상기후·응시료·장병적금)였으나 현재 코퍼스 문서 기준 근거가 없어 제외함: 장병적금은 불일치 원인이던 옛 홍보물(09-2)이 제외됨 / '성북구 응시료' 사례는 코퍼스의 고용노동부 국가기술자격 응시료(25-1)와 다른 정책. 바꾸려면 18번의 `META_CONFLICT`에 추가
- **`author_org`:** 사본 8개는 검토표 원본 조사 기록에서 옮김. 사본이 아닌 문서는 API 주관기관명이며 **실제 문서 작성기관은 미검증**(예: 매입임대 2025 공고 07-2·07-3은 관악구·경북개발공사 사이트 게시)
- 코드표는 비공식 출처. 공식 코드표를 찾으면 `API_CODE_TABLE.md`·`code_table.py` 교체
- `sprtTrgtAgeLmtYn` 뜻 추정(Y = 제한 없음)
- 6/30 신규 정책의 T3 판정은 AI 판정(사람 미검토), 사본 8개 원본 미발견, 농식품 바우처 서울 시행 여부 미확인 (HANDOFF_12·13과 같음)
- 작업 VM(device bash)의 `$HOME` 디스크가 가득 참 → 임시 파일은 `/tmp` 사용. 정리: Claude 앱 Help > Troubleshooting > Free Up Cowork Disk Space…
- 노션 진행 기록은 HANDOFF_12까지. 13·14 세션 내용 미반영
- git 미초기화

## 다음 작업

1. [ ] `meta_conflict` 대상 확인 (기상기후만 / 응시료·장병적금 추가)
2. [ ] 노션 진행 기록에 HANDOFF_13·14 내용 추가 (data 정리, 6/30 대상 146개, 스키마·hard/soft 설계, 코드표, 04_corpus 생성, `ask_llm` 비교)
3. [ ] 메인 RAG 전 폴더 구조 재설계 (RAG 모듈 위치, `code_table.py`를 공용 위치로 옮길지) + `data_collection/README.md` 10~17번 행 추가
4. [ ] RAG 베이스라인·평가셋 설계: 평가셋에 '정보 충돌'·'답 없는 질문'·필터 비교, **질문 조건 추출 평가("질문 → 정답 조건", hard 오추출 비율)** 포함. 비교: 필터 없음 / 규칙만 / LLM + 검증
5. [ ] 청킹 단계에서 청크 메타데이터 적용 (`METADATA_SCHEMA.md` 4장: Chroma 빈 값 처리 `-1`/`""`)
6. [ ] (선택) 비사본 문서의 실제 작성기관 확인

## 기여 구분

- **사용자:** hard/soft filter 구분 원칙 제시(분명 → hard, 애매·PDF 불일치 가능 → soft), 버전 필드 추가와 과거/최신 구분 요구, 대분류가 4개뿐인데 오판 가능한지 질문, 코드표 탐색·없으면 제거 지시와 사용 결정, 이전 팀 프로젝트 `ask_llm` 확인 요청(위치를 `youth_policy`로 지정), 연도 53개 사람 검토, 스키마 일괄 확정, 18번 계획 승인
- **클로드:** 인수인계·실제 파일 대조(md5 11개 일치), 필드 61개 채움률·값 분포 분석과 분류안, hard/soft 재분류, 버전 필드 설계·검토표 대조, 코드표 탐색·837건 검증·기록, 대분류 오분류 사례 분석, 질문 조건 추출 설계, `ask_llm` git 기록 조사·비교, `code_table.py`·`18_build_corpus.py` 작성·실행·검증, 스키마 문서·README·인수인계 작성
  - 실수: ① `ask_llm`을 처음에 현재 파일만 검색해 "없다"고 함(git 기록에 있었음) ② 18번 첫 재실행이 삭제 권한 문제로 실패했는데 출력을 버려 "2회 결과 동일"로 잘못 보고(이후 덮어쓰기 방식으로 고치고 재확인) ③ `host_site`에 포트가 붙음(수정) ④ `meta_conflict`를 계획에 근거 확인 없이 3개로 적음(실행 전 확인해 1개로 줄이고 보고)

## 새 세션 시작 프롬프트

```markdown
청년정책 RAG 리빌딩을 이어서 진행해.
작업 폴더 youth_policy_rebuild를 연결했어. docs/handoff/에서 번호가 가장 큰 HANDOFF 파일, docs/METADATA_SCHEMA.md, data/README.md를 먼저 읽어.

최종 코퍼스는 data/04_corpus/(policies.csv 36행, documents.csv 54행, pdf/ 53개)이고 data_collection/18_build_corpus.py로 다시 만들 수 있어.
HANDOFF_14 '미해결'의 meta_conflict 확인부터 하고, '다음 작업' 2~4번 중 무엇을 먼저 할지 계획을 제시해.
```
