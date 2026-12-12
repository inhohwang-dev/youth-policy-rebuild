# 메타데이터 스키마 (METADATA_SCHEMA)

- 확정일: 2026-12-12 (사용자 결정: "추천 방식으로 진행, 문제가 발견되면 수정")
- 만드는 스크립트: `data_collection/18_build_corpus.py` → `data/04_corpus/`
- 코드 뜻: `docs/API_CODE_TABLE.md` (공식 원문 아님, 수집 837건과 대조해 일치 확인)
- 기준이 바뀌면 이 문서를 고치고, 바뀐 항목은 "이전: …"으로 이력을 남긴다.

## 1. 설계 원칙

**API JSON과 정책 PDF는 서로 어긋날 수 있다.** 확인된 사례: 기상기후(JSON 신청기간 1/1~12/31, 공고 PDF는 4~5월 모집 → PDF가 맞음), 장병내일준비적금(옛 홍보물 vs JSON → JSON이 맞음, 해당 홍보물은 코퍼스에서 제외), 성북구 응시료·신생아 특례(코퍼스 밖). 어느 쪽이 맞는지 일정하지 않다.

| 역할 | 뜻 | 쓰는 필드 |
|---|---|---|
| **hard filter** | 조건에 안 맞으면 검색 전에 뺀다 | **PDF와 충돌할 여지가 없는 값**만 (분류·식별·문서 정보) |
| **soft filter** | 빼지 않고 순위를 낮추거나 "공고문 확인 필요"를 붙인다. **값이 비어 있으면 통과** | JSON과 PDF가 다를 수 있거나, 값이 비었거나, 코드 뜻이 추정인 필드 |
| 답변·카드 | 답변 옆 요약 카드에 "온통청년 기준"으로 표시. 답변 근거는 PDF | API 문장 필드 |
| 추적 | 필터에 쓰지 않음. 출처 확인·재현용 | 날짜·md5·URL 등 |

## 2. 정책 표 `data/04_corpus/policies.csv` (36행)

`policy_id`: P01~P36. 분야(일자리 → 교육･직업훈련 → 금융･복지･문화 → 주거) 순, 분야 안에서는 정책명 가나다순(앞의 '(부처)'·연도 무시).

### API 필드 40개

| 역할 | 필드 | 근거 |
|---|---|---|
| hard | `plcyNo` | 정책 키. 정책명을 지정한 질문, 표 연결 |
| hard (조건부) | `lclsfNm` 대분류 | API 자체 분류라 PDF와 충돌 없음(4종). **사용자가 분야를 직접 말할 때만 hard, 시스템이 추측하면 soft** — 이름과 분류가 엇갈리는 정책이 있음(예: '기업인력애로센터 활용 취업 지원'은 교육･직업훈련, '청년주택드림청약통장'은 주거). 중복값(`교육･직업훈련,교육･직업훈련`)은 정리 |
| hard | `scope` | 수집 때 붙인 값. 36개 모두 서울 청년 대상이라 현재 효과는 거의 없음 |
| soft | `mclsfNm` 중분류, `plcyKywdNm` 키워드 | 세밀한 분류라 질문 분류 오류 위험이 큼 |
| soft | `aplyPrdSeCd` 신청 구분, `aplyYmd` 신청기간 | **JSON–PDF 불일치 확인됨** |
| soft | `bizPrdSeCd`·`bizPrdBgngYmd`·`bizPrdEndYmd` 사업기간 | 19/36만 채워짐 |
| soft | `sprtTrgtMinAge`·`sprtTrgtMaxAge`·`sprtTrgtAgeLmtYn` 나이 | 0~0이 12개. 제한여부 Y는 '제한 없음'으로 추정(코드표에 없음) |
| soft | `earnCndSeCd` 소득 구분 | 실제 기준은 문장(`earnEtcCn`)에만 있음 |
| soft | `sprtArvlSeqYn` 선착순 | 회차마다 달라질 수 있음 |
| soft | `mrgSttsCd` 혼인, `jobCd` 취업, `schoolCd` 학력, `plcyMajorCd` 전공, `sbizCd` 특화, `plcyPvsnMthdCd` 제공방법 | 코드표로 한글 변환. 36개 중 27~34개가 '제한없음'이라 효과는 제한적. **값이 여러 개라 청크에는 넣지 않고 정책 표에서 조회** |
| 답변·카드 | `plcyNm`, `plcyExplnCn`, `plcySprtCn`, `sprvsnInstCdNm`, `operInstCdNm`, `aplyUrlAddr`, `refUrlAddr1`, `refUrlAddr2`, `bizPrdEtcCn`, `plcyAplyMthdCn`, `srngMthdCn`, `sbmsnDcmntCn`, `etcMttrCn`, `addAplyQlfcCndCn`, `ptcpPrpTrgtCn`, `earnEtcCn`, `sprtSclCnt` | 내용이 PDF와 다를 수 있어 필터로 쓰지 않음 |
| 추적 | `frstRegDt`, `lastMdfcnDt` | JSON과 PDF가 어긋날 때 어느 쪽이 새로운지 판단 근거 |

코드 필드(`aplyPrdSeCd`·`bizPrdSeCd`·`earnCndSeCd`와 위 6종)는 **한글 이름으로 저장**한다(예: `대학 재학,대학 예정`). 원래 코드는 `data/01_api/policies_final_corpus.jsonl`에 있다.

### 제외한 API 필드 21개

| 필드 | 근거 |
|---|---|
| `bscPlanCycl`, `bscPlanPlcyWayNo`, `bscPlanFcsAsmtNo`, `bscPlanAsmtNo` | 정부 기본계획 분류 번호, 사용자 질문과 무관 |
| `plcyAprvSttsCd` | 36개 모두 같은 값 |
| `pvsnInstGroupCd` | 2값, `scope`와 역할 겹침 |
| `sprvsnInstCd`, `operInstCd`, `rgtrInstCd`, `rgtrUpInstCd`, `rgtrHghrkInstCd` | 기관 이름과 1:1 중복 코드 |
| `rgtrInstCdNm`, `rgtrUpInstCdNm`, `rgtrHghrkInstCdNm` | 데이터 입력 기관. 주관기관과 겹치고 답변에 쓸 일 없음 |
| `sprvsnInstPicNm`, `operInstPicNm` | 담당자 개인 이름 |
| `earnMinAmt`, `earnMaxAmt` | 36개 중 0이 아닌 값이 최대 2개 |
| `sprtSclLmtYn` | 지원 규모 숫자가 7개뿐이라 의미 없음 |
| `inqCnt` | 수집 시점 조회수. 검색 품질과 무관, 재현성만 해침 |
| `zipCd` | 29개 전국 / 7개 서울 전체라 효과 없음, 값 목록이라 Chroma에 넣기 어려움 → `scope`로 대신 |

### 계산 필드 8개

| 필드 | 역할 | 규칙 |
|---|---|---|
| `age_min`, `age_max` | soft | 0~0이면 둘 다 빈 값(제한 없음, 통과). 한쪽만 0이면 그쪽만 빈 값 |
| `apply_start`, `apply_end` | soft | `aplyYmd`('YYYYMMDD ~ YYYYMMDD')를 나눈 값 |
| `apply_status_asof` | soft | 검색 기준일(6/30) 기준 가능/마감/예정/불확실. 상시 = 가능. `meta_conflict=Y`면 불확실. 현재 가능 35 / 불확실 1 |
| `meta_conflict` | soft 조정 | Y면 soft filter 감점 없이 통과. **현재 코퍼스 문서로 불일치가 확인된 정책만 Y** (기상기후 1개). 목록은 18번의 `META_CONFLICT`. 답변 시 PDF 기준으로 답하고 "온통청년 등록 정보와 다를 수 있어 공고 원문 기준으로 안내" 한 줄을 붙인다(결정 10) |
| `as_of` | 추적 | 20260630 |
| `api_collected` | 추적 | 20261115 |

## 3. 문서 표 `data/04_corpus/documents.csv` (54행 = 문서 53 × 정책, 일상돌봄 공유 문서 2행)

| 필드 | 역할 | 내용 |
|---|---|---|
| `doc_id` | 연결 | `P01-1` (정책번호-순번, 순번은 검토 번호의 순번). 공유 문서는 `P25·26-1` |
| `policy_id`, `plcyNo` | 연결 | 정책 표와 연결 |
| `review_no` | 추적 | 검토 번호 (`03_corpus_review`의 번호) |
| **`version`** | **hard** | 사업 연도(회차) `2026`/`2025`/`2020`. 사용자가 연도를 말할 때만 사용. **53개 모두 2026-12-12 사람 검토 완료** |
| **`version_status`** | **hard (기본 켬)** | 정책 안 최대 연도 = `latest`, 나머지 `past`(8개). 평소에는 latest만 검색하고, "작년과 뭐가 달라졌어?" 같은 비교 질문일 때만 past 포함 |
| `doc_role` | soft | 공고·정정공고·안내문·지침·매뉴얼 = 핵심, 보도자료·FAQ·Q&A = 보조(6개). 핵심에 가점. 검토표 사람 판정 '보조'와 일치 확인 |
| `doc_kind` | 답변 | 사람이 적은 종류가 있으면 그 값, 없으면 AI 판정 종류 |
| `file`, `original_title`, `pages` | 답변·출처 | 새 파일명(`P01-1_정책명_종류_연도.pdf`), 원래 제목, PDF에서 센 쪽수 |
| `source_url`, `host_site` | 추적 | 내려받은 주소, 그 도메인(실제 게시처) |
| `is_copy`, `author_org` | 추적 | 사본 여부(D8, 8개). 사본의 원 작성기관은 검토표의 원본 조사 기록에서 옮김. **사본이 아닌 문서는 API 주관기관명을 넣었으며 실제 문서 작성기관은 검증하지 않음** (예: 매입임대 2025 공고는 관악구 등 다른 기관 사이트 게시) |
| `md5` | 추적 | 전체 md5. 검토표 md5(앞 8자리)와 일치 확인 |

## 4. 청크 메타데이터 (청킹 단계에서 적용)

Chroma에는 **필터에 쓰는 값만** 복사하고, 나머지는 `plcyNo`·`doc_id`로 위 두 표에서 조회한다.

| 구분 | 필드 |
|---|---|
| hard | `plcyNo`, `lclsfNm`, `scope`, `version`, `version_status` |
| soft | `mclsfNm`, `doc_role`, `apply_status_asof`, `aplyPrdSeCd`, `age_min`, `age_max`, `meta_conflict` |
| 연결·출처 | `doc_id`, `page`(청크 쪽 번호) |

- Chroma는 None을 받지 않으므로 빈 나이는 `-1`, 빈 문자열은 `""`로 넣고, `-1`은 통과로 처리한다.
- 값이 여러 개인 코드 필드는 넣지 않는다(정책 표에서 조회해 재정렬 단계에서 soft 적용).

## 5. 질문 조건 추출 (RAG 단계에서 구현 예정)

- **LLM 구조화 출력 + 규칙 검증.** 조건마다 `value`, `explicit`(사용자가 직접 말했는가), `evidence`(근거 문구)를 낸다.
- 검증: ① `evidence`가 질문에 실제로 없으면 버림 ② 값은 코드표 한글 값·분야 4개 안에서만 허용 ③ **hard는 `explicit=true`이고 근거가 확인된 경우만**, 나머지는 soft ④ 나이·연도는 정규식으로 한 번 더 확인
- 대화 상태는 세션별로 두고, 없는 값을 기본값으로 채우지 않는다.
- 되묻기 단계는 넣지 않고, 베이스라인 평가에서 조건 부족 질문 성능이 낮으면 추가한다.
- 평가: "질문 → 정답 조건" 셋으로 추출 정확도, 특히 **hard 오추출 비율**을 잰다. 비교: 필터 없음 / 규칙만 / LLM + 검증.

### 이전 팀 프로젝트 `ask_llm`과의 비교

`youth_policy`(팀 레포)의 `ask_llm`(git 기록, `feature/askllm`, 2026-04-27 추가, 현재 main에는 없음): LLM으로 7개 항목 추출 → 전역 `state`에 누적 → '대상'만 있으면 통과(지역 "서울"·분야 "주택,금융"을 기본값으로 채움) → 검색 질문 2개 작성 또는 되묻기.

| | `ask_llm` | 이번 설계 |
|---|---|---|
| 뽑은 값의 용도 | 검색 질문 문장 작성·되묻기 판단 (**필터 없음**) | hard/soft 필터 |
| 지어낸 값 방지 | 프롬프트 지시("애매하면 null")뿐, 기본값을 채움 | 근거 문구 확인, 기본값 채우지 않음 |
| 상태 | 모듈 전역 변수(사용자 간 공유, 초기화 없음) | 세션별 |
| 가져온 점 | "명시 우선·애매하면 null" 원칙, 허용값 목록, 표현→값 예시, JSON 출력 강제, 예시를 붙인 한 문장 되묻기 | |

## 6. 결정 기록 (2026-12-12)

| # | 결정 |
|---|---|
| 1 | API 필드는 hard 3 / soft 18 / 답변 17 / 추적 2 / 제외 21 |
| 2 | 대분류는 사용자가 직접 말하면 hard, 추측이면 soft |
| 3 | 코드표(비공식, 837건 대조 검증)를 사용해 코드 필드를 한글로 변환. 코드표를 못 찾으면 제거하기로 했었음 |
| 4 | `meta_conflict` 열 사용 (확인된 정책만 Y) |
| 5 | 버전은 사업 연도(회차) 기준, `version_status`는 기본 latest만 검색하는 hard filter |
| 6 | 나이 0~0은 제한 없음(빈 값, 통과) |
| 7 | 값이 여러 개인 코드 필드는 정책 표에만 두고 재정렬 단계에서 조회 |
| 8 | 정책 번호는 분야 → 정책명 순 P01~P36, 검토 번호는 `review_no`로 보존 |
| 9 | 질문 조건 추출은 LLM 구조화 출력 + 규칙 검증 |
| 10 | **답변은 PDF 기준** (2026-12-12 사용자 결정). 대상·지원내용·신청기간·방법 등 사실은 검색된 PDF 청크에서만 가져오고, API 값으로 덮어쓰지 않는다. API 메타데이터는 검색·필터에만 쓴다. `meta_conflict=Y`면 "온통청년 등록 정보와 다를 수 있어 공고 원문 기준으로 안내" 한 줄을 붙인다. PDF에 없는 내용은 추측하지 않고 "문서에서 확인되지 않음"으로 답하며, API에만 있는 링크·기관명은 출처를 밝혀 참고로만 보여준다 |
