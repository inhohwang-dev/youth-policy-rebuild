# HANDOFF_13 — 청년정책 RAG 리빌딩 13차 인수인계

- 작성일: 2026-12-12 (작업 세션: 2026-12-12 00:38 ~ 02:36)
- 이전 문서: [HANDOFF_12.md](HANDOFF_12.md)
- 기준 문서: [PROJECT_CONTEXT.md](../../PROJECT_CONTEXT.md), [COLLECTION_CRITERIA.md](../COLLECTION_CRITERIA.md) (**이번 세션 갱신 완료**), [data/README.md](../../data/README.md) (**신설, 폴더 구조·옛 경로 대응표**), [DATA_CLEANUP_20261212.md](../DATA_CLEANUP_20261212.md) (**신설, 삭제·보존 기록**)

## 한 줄 요약

data 폴더를 정리하고(600MB → 92MB, 불필요 PDF·중복 CSV 삭제) **구조를 `01_api / 02_targets / 03_corpus_review / cache / archive`로 재구성**했다. 수집 스크립트 경로도 새 위치로 고쳤다.
HANDOFF_12 다음 작업 1·2번(기준 문서 갱신, 6/30 대상 목록 146개)을 끝냈고, 최종 코퍼스 36개 정책의 API JSON을 따로 뽑았다.
**3번(메타데이터 스키마 → `data/04_corpus/` 생성)은 스키마를 논의하는 중이며 아직 확정·실행하지 않았다.** 노션에 프로젝트 진행 기록 페이지를 만들었다.

## 현재 파일 상태 (중요)

**경로가 바뀌었다.** HANDOFF_01~12의 경로는 옛 경로다. 대응표는 `data/README.md`.

| 파일 | md5 | 상태 |
|---|---|---|
| `data/03_corpus_review/review_list.csv` | `05cadc8a` | 변경 없음. **확정 목록의 단일 출처**(`최종확정=Y` 53개). 옛 위치 `data/recollect/human_review/` |
| `data/03_corpus_review/*.pdf` | | **53개(확정분만).** 제외 22개는 삭제. **확정 PDF의 유일한 사본** — 새 코퍼스 만들기 전까지 건드리지 말 것 |
| `data/02_targets/active_targets_20260630.csv` | `85399752` | **신설.** 6/30 기준 대상 146개(11/30 대상 132 중 128 + 신규 18). 열 = active_targets 열 + `source`·`status_1130` |
| `data/02_targets/active_targets.csv` | `d97f9606` | 변경 없음(11/30 기준 132개, 17번 입력) |
| `data/01_api/policies_final_corpus.jsonl` | `39c59423` | **신설.** 최종 36개 정책의 API JSON 원본(61필드, 검토 번호 순) |
| `data/01_api/policies_final_corpus_readable.json` | `7d367e72` | **신설.** 위를 한글 묶음으로 바꾼 읽기용 + 정책별 확정 문서 목록 |
| `data_collection/17_targets_asof.py` | `4c874c2f` | **신설.** `--as-of`(기본 20260630) 기준 대상 목록 생성 |
| `data_collection/common.py` | `92e4aa83` | **수정.** 경로 상수 `API·TARGETS·CORPUS_REVIEW·CACHE·ARCHIVE` 추가 |
| `data_collection/01~16, export_readable_json.py` | | **수정(경로만 74곳).** 로직 변경 없음. 16번 md5 `bd43e901` |
| `data_collection/README.md` | `4835ec8b` | 상단에 "지금 위치는 data/README.md 대응표" 안내 한 줄 추가 |
| `docs/COLLECTION_CRITERIA.md` | `787d9d47` | **갱신.** HANDOFF_12 결정 반영(아래) |
| `docs/DATA_CLEANUP_20261212.md` | `def081c5` | **신설.** 지운 파일·남긴 파일과 이유 |
| `data/README.md` | `cd5e668d` | **신설.** 폴더 구조, archive 단계 설명, 옛 → 새 경로 대응표 |
| `data/archive/s6_old_corpus/accepted_docs.csv`, `corpus/manifest.csv` | `65ee4f3e` / `8fd39814` | 옛 코퍼스(41/68) 기록. **새 코퍼스는 아직 안 만듦** |

- data 전체: 파일 527개, 92MB. CSV 34개.
- 프로젝트 폴더 삭제 권한은 **이 세션 한정**이었다. 다음 세션에서 삭제가 필요하면 다시 요청.

## 새 data 구조

```
data/
├─ README.md            구조 안내 + 옛 경로 대응표
├─ 01_api/              API 원본(raw/), policies.jsonl(837), policies_scoped.jsonl(669),
│                       policies_final_corpus(.jsonl / _readable.json), 읽기용 JSON, 수집 확인
├─ 02_targets/          대상 판정(active_targets, active_targets_20260630, excluded_targets,
│                       personal_review, new630_t3, targets_630new)
├─ 03_corpus_review/    확정 PDF 53 + review_list.csv
├─ cache/naver/         네이버 검색 캐시(16번)
└─ archive/             s1_link_survey · s2_attachments · s3_search_pilot · s4_search_full ·
                        s5_search_current · s6_old_corpus · s7_recollect (단계별 기록, PDF 없음)
```

- 새 코퍼스는 `data/04_corpus/`에 만들 예정이다.

## 이번 세션 사용자 결정 (시간순)

| # | 결정 |
|---|---|
| 1 | 노션 '개인 프로젝트' 상위 페이지 + 하위 2개(청년정책 RAG / 쇼핑몰 AX화 = jarvis-ai) 생성, 본문은 목차 뼈대 |
| 2 | 청년정책 RAG 진행 과정을 자세히 기록 → 초안 검토 후 노션 페이지에 그대로 반영. README는 나중에 요약판을 따로 만듦 |
| 3 | data의 불필요한 PDF·다운로드 파일 삭제 (확정 53개는 검토 폴더에 있음을 md5로 확인 후) |
| 4 | CSV는 삭제하지 않고 **폴더명·구조를 명확하게** 재구성 |
| 5 | HANDOFF_12 다음 작업 진행 승인 (1·2번 실행, 3번은 스키마 확인 후) |
| 6 | 최종 코퍼스 36개 정책의 API JSON만 따로 모으기 + 읽기용 버전 |
| 7 | 중복·불필요 CSV 8개 삭제 — **내용·삭제 이유·보존 이유를 기록한 뒤** 삭제 |
| 8 | 메타데이터는 **최대한 많이 넣는 방향** (간단안·최소안은 채택하지 않음) |

## 작업 결과

### 1. 노션 기록
- 황인호 워크스페이스, 사이드바 비공개 영역: 🗂️ 개인 프로젝트 → 🏛️ 청년정책 RAG 프로젝트 / 🛒 쇼핑몰 AX화 및 AI 에이전트 활용 데이터분석
- 청년정책 페이지: https://app.notion.com/p/433072579c5d81b593abc53084a190b2 — HANDOFF_01~12 기반 진행 기록 13장(개요, v2 한계, 문제 정의, 진행 방식, 단계별 과정 1~8, 규모 변화, 수집 기준, 파이프라인, 기술적 결정, 면접 사례 15개, 한계, 다음 단계, 기여 구분). 칼럼·콜아웃 없이 제목·본문·표만 사용
- 쇼핑몰 AX화 페이지는 목차 뼈대만 있음

### 2. data 정리 (`docs/DATA_CLEANUP_20261212.md`에 전체 기록)
- PDF·다운로드 파일 454개 삭제(600MB → 92MB). 확정 53개 md5 전후 대조 일치
- 폴더 재구성(이동만, 531개 유지), 스크립트 경로 74곳 수정. 검증: 17개 컴파일 OK, 참조 경로 71곳 존재, 없는 10곳은 실행 시 새로 만드는 다운로드 폴더
- CSV 8개 삭제: before630 백업 2(현재본과 동일·포함), active_targets_before_T3(차이 12개 모두 excluded_targets에 있음), 시범 accepted_docs 1차본(2차본에 포함), review_sample 2(사람 판정 칸 전부 빈칸), survey_sample(표본), s16_run.log

### 3. `COLLECTION_CRITERIA.md` 갱신 (HANDOFF_12 다음 작업 1번)
- T4: 검색 기준일 2026-06-30, 신청 가능 판정에만 사용. 기준일 비교표(4/30·5/31·6/30·11/30)와 선택 근거
- D1: 해당 회차 최신본 허용(기준일 이후 공개 문서도)
- 보조 문서에서 리플렛·포스터 제외(2026-12-10)
- D6: 가로형·PPT 형식 제외, (b)안(웹페이지 PDF 저장) 불채택
- D8: md5로 원본 확인, 공식본이 더 오래되면 최신 사본 유지
- 사람 검토 제외 유형 표, 분야 균형 결정, 4장 '최종 코퍼스' 추가
- 바뀐 기준은 "이전: …"으로 이력 유지

### 4. 6/30 기준 대상 목록 (다음 작업 2번)
- `17_targets_asof.py` 신설. 10번을 `--date`로 재실행하지 않은 이유: 10번은 `active_targets.csv`를 덮어쓰고 6/30 신규 T3 판정(`new630_t3.csv`)을 모름
- 결과 **146개** (상시 101 / 신청중 45). 분야: 금융·복지·문화 42, 일자리 36, 주거 32, 교육·직업훈련 29, 참여·기반 7
- 빠진 4개는 6/30에 아직 신청 시작 전: 청년도약 인재양성 부트캠프(7/7~), k-뉴딜 아카데미(7/7~), 고교 취업연계 장려금(9/1~), 중소기업 계약학과(11/2~)
- 최종 코퍼스 36개 정책 모두 146개 안에 있음

### 5. 최종 코퍼스 API JSON
- `policies_final_corpus.jsonl`: HANDOFF_12 표의 plcyNo 36개로 `policies_scoped.jsonl`에서 추출. 정책명 대조 불일치 0, API 대분류 기준 분야 10/10/10/6 일치
- `policies_final_corpus_readable.json`: `export_readable_json.py`의 `readable()` 형식 + `분야` + `확정_문서`(검토번호·파일·종류·연도·쪽수·사본·출처URL). 36개 정책 모두 문서 1개 이상, 53개 문서 모두 연결
- 두 파일 모두 일회성 실행으로 만듦(스크립트 없음) → 3번의 `18_build_corpus.py`에 생성 로직을 넣을 것
- ⚠️ `review_list.csv`에는 plcyNo 열이 없다. 이번에는 HANDOFF_12 '최종 코퍼스' 표에서 번호 → plcyNo를 읽었다. 18번에서는 대응표 파일로 만들 것

## 메타데이터 스키마 논의 (진행 중, 미확정)

### API JSON 구조 확인 결과
- API가 주는 필드는 **60개**, 837개 정책 모두 같은 필드 구성(1종). 61번째 `scope`는 04번에서 붙인 값
- 필드는 있어도 값이 비어 있는 경우가 많다(36개 기준): 소득 금액 34~36개 0, 신청기간 날짜 22개 빈칸(상시), 사업기간 날짜 17개 빈칸, 나이 0~0 12개, 신청방법 12개 빈칸
- 36개 값 분포: 지역 전국 29 / 서울 전체 7(일부 구만 0) → 이 코퍼스에서 지역 필터는 효과 없음. 혼인·취업·학력·전공·특화 코드는 30~34개가 같은 값(아마 '무관'). 신청 상시 22 / 특정기간 14
- **데이터로 추정한 코드 뜻 (공식 코드표 미확인):**
  - `sprtTrgtAgeLmtYn`: Y 15개 중 10개가 나이 0~0, N 21개 중 19개가 나이 있음 → **Y가 '제한 없음'일 가능성**(이름과 반대). 예외 7개
  - `earnCndSeCd`: 0043003(13개)일 때만 `earnEtcCn` 문장 있음, 0043001(21) '무관' 추정, 0043002(2) '금액' 추정이나 금액 0

### 사용자 방향: 메타데이터 최대한 많이
마지막으로 제안한 구성(사용자 확정 전):
- **API 필드 44개 넣음:** 식별(plcyNo, plcyNm), 분류(lclsf·mclsf·키워드), 설명·지원내용, 신청기간(구분·기간), 사업기간(구분·시작·종료·기타), 나이(최소·최대·제한여부), 소득(구분·문장), 추가 자격·참여 제한, 자격 코드 5종, zipCd, 지원 규모·선착순, 신청·심사방법·제출서류, 기관명 5종(주관·운영·등록 3단계), 링크 3개, 기타사항, 최초등록·최종수정·조회수
- **API 필드 16개 뺌:** 기본계획 코드 4, 내부 코드 3(승인상태 36개 동일), 기관 코드 5, 담당자명 2, 소득 금액 2(대부분 0), 지원규모제한여부
- **계산 필드 8개:** scope, age_min/age_max 정리본(0~0 → 빈 값, 원값 보관), apply_start/apply_end, apply_status_asof, region_type, income_type(추정), as_of(20260630), api_collected(20261115)
- **문서·청크 필드:** doc_id, file, doc_kind, doc_role(핵심/보조), doc_year, is_latest, pages, source_url, original_title, md5, is_copy, author_org, host_site, page(청크 쪽 번호)
- 표 구성안: `04_corpus/policies.csv`(정책 36행) + `documents.csv`(문서 × 정책 54행, 일상돌봄 공유 문서는 2행) + 청크 메타데이터(필터용만 복사, 정책번호로 연결)

### JSON–PDF 불일치 논의
- 확인된 사례: 기상기후(JSON 1/1~12/31, 실제 4~5월 모집 → PDF가 맞음), 성북구 응시료(JSON 상시, 실제 조기 마감), 장병내일준비적금(PDF 옛 홍보물 3대1 vs JSON 100% → JSON이 맞음), 신생아 특례(JSON이 더 최신) → **어느 쪽이 맞는지 일정하지 않음**
- 제안했던 것: ① 필드별 기준 출처 + `meta_conflicts.csv` 대조표 → 사용자가 "너무 복잡" ② 어긋날 수 있는 필드는 메타데이터에서 빼기 → "필터 효과 감소" 우려 ③ 나이·신청기간만 느슨하게 거르기 → 사용자가 "최대한 많이" 요청
- **현재 원칙(제안):** 필터는 느슨하게(값이 없거나 애매하면 통과, 확실히 해당 안 될 때만 제외), 답변 내용은 PDF 근거, 메타데이터 문장 필드는 보조. 필터 효과는 나중에 평가셋으로 비교 실험(필터 없음 / 분야·최신 / +나이·신청기간)

## 미해결·주의

- **스키마 미확정.** 사용자 확인 필요: ① 44 + 8 + 문서 필드 구성 확정 ② 파일 번호 방식 (가) 검토 번호 그대로(빈 번호 있음) / (나) 분야 → 정책명 순 01~36 새로 매김(클로드 추천) ③ is_latest 규칙(정책 안 최신 연도 문서 = Y, 예: 기숙사형 2020 공고 2개는 N) ④ API 문장 필드 역할(요약 카드 / 2단계 검색 재료) ⑤ 나이 0~0 처리(제한 없음으로 볼지, PDF 대조할지) ⑥ JSON–PDF 불일치 처리 방식
- **코드 뜻 미확인:** 혼인·취업·학력·전공·특화·소득·나이제한여부 코드. 온통청년 공통코드표를 찾으면 이름으로 바꿀 것
- **Chroma 메타데이터 제약:** 값이 여러 개인 필드(학력 코드 등)는 목록으로 못 넣음 → 문자열로 붙이거나 정책 표에만 두고 정책번호로 연결
- **파일 전달 문제 재발:** 클라우드 → PC로 같은 이름 파일을 보냈을 때 수정 전 버전이 들어감(`COLLECTION_CRITERIA.md`). **새 이름으로 보내고 md5 확인 후 `mv`** 방식 유지
- 6/30 신규 정책의 T3 판정은 AI 판정(사람 미검토)
- 사본 8개 원본 미발견, 농식품 바우처 서울 시행 여부 미확인 (HANDOFF_12와 같음)
- PC 다운로드 폴더의 작업 복사본(yc_*.pdf 등)은 연결 폴더 밖이라 사용자가 직접 정리
- 노션 진행 기록은 HANDOFF_12까지 내용. 이번 세션 작업(정리·17번·스키마 논의)은 아직 노션에 반영 안 함
- git 미초기화

## 다음 작업

1. [ ] **메타데이터 스키마 확정** (위 '미해결' ①~⑥ 사용자 결정)
2. [ ] `18_build_corpus.py` 작성 → `data/04_corpus/` 생성: PDF 53개 복사(03_corpus_review는 유지), `policies.csv`·`documents.csv`, 번호 → plcyNo 대응표, `policies_final_corpus(.jsonl/_readable.json)` 생성 로직 포함. 검증: md5 53개, plcyNo 36개 JSON 존재·이름 일치, 정책당 ≤3, 분야 10/10/10/6
3. [ ] (선택) 온통청년 공통코드표 찾기
4. [ ] 노션 진행 기록에 이번 세션 내용 추가(data 정리, 기준일 대상 146개, 스키마 결정)
5. [ ] 메인 RAG 전 폴더 구조 재설계(코드 쪽: data_collection 외 RAG 모듈 위치), `data_collection/README.md` 표의 경로·10~17번 갱신
6. [ ] RAG 베이스라인·평가셋 설계 (평가셋에 '정보 충돌'·'답 없는 질문'·필터 비교 유형 포함)

## 기여 구분

- **사용자:** 노션 기록 구조와 반영 방식 결정, data 정리 범위(PDF 삭제, CSV는 보존 후 구조 정리, 이후 중복 CSV만 기록 후 삭제), 최종 코퍼스 JSON 추출 지시, API JSON 구조와 필드 채움 상태 직접 확인, JSON–PDF 불일치 문제 제기, 메타데이터를 최대한 넣는 방향 결정
- **클로드:** 인수인계 대조, HANDOFF 12개 기반 진행 기록 작성·노션 반영, data 현황 분석·삭제 후보 선별·md5 검증, 폴더 재구성과 스크립트 경로 수정·검증, `COLLECTION_CRITERIA.md` 갱신, `17_targets_asof.py` 작성·실행, 최종 코퍼스 JSON 추출, 필드 채움률·코드 분포 분석, 스키마 안 작성, 정리 기록·인수인계 작성
  - 실수: ① 계획에서 "스크립트 경로를 common.py 상수로 모은다"고 했으나 기존 스크립트는 문자열만 고치고 상수는 추가만 함(보고함) ② 처음 md5 검증에서 검토표 md5가 8자리인 것을 몰라 0개 일치로 잘못 나옴(재확인 후 53개 일치) ③ JSON–PDF 불일치 대응을 처음에 복잡하게 제안함

## 새 세션 시작 프롬프트

```markdown
청년정책 RAG 리빌딩을 이어서 진행해.
작업 폴더 youth_policy_rebuild를 연결했어. docs/handoff/에서 번호가 가장 큰 HANDOFF 파일, docs/COLLECTION_CRITERIA.md, data/README.md를 먼저 읽어.

data 폴더 구조가 바뀌었어(옛 경로 대응표는 data/README.md).
확정 코퍼스는 data/03_corpus_review/review_list.csv의 최종확정=Y(36개 정책 / PDF 53개)야.
HANDOFF_13 '메타데이터 스키마 논의'와 '미해결' ①~⑥을 정리해서 보여 주고, 스키마를 확정한 뒤 18_build_corpus.py 계획을 제시해.
```
