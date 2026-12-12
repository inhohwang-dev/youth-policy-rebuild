# data 정리 기록 (2026-12-12)

이날 data 폴더를 세 번 정리했다. 무엇을 왜 지웠고 무엇을 왜 남겼는지 기록한다.
경로는 정리 후 기준이다(옛 경로 대응표: `data/README.md`).

| 순서 | 작업 | 결과 |
|---|---|---|
| 1 | 불필요한 PDF·다운로드 파일 삭제 | 600MB → 92MB, 파일 454개 삭제 |
| 2 | 폴더 구조 재구성 (삭제 없음) | `01_api / 02_targets / 03_corpus_review / cache / archive(s1~s7)` |
| 3 | 중복·불필요 CSV 삭제 | 파일 8개 삭제 |

사용자 결정: 1·3은 사용자가 목록을 보고 삭제를 승인했다. 2는 "삭제하지 않는 방향으로 폴더명·구조를 명확하게"라는 지시에 따른 것이다.

---

## 1. PDF·다운로드 파일 삭제

**전제:** 최종 확정 PDF 53개가 `03_corpus_review/`(당시 `recollect/human_review/`)에 복사되어 있고, 검토표 `review_list.csv`의 md5와 53개 모두 일치함을 삭제 전후에 확인했다.

| 지운 것 | 파일 수 | 이유 |
|---|---|---|
| `recollect/files/` 전체 (원본 다운로드 + 임시 조사 폴더 b_orig·b_orig2·balance·d0630·d_latest) | 283 | 재수집 때 받은 원본. 쓸 문서는 검토 폴더에 복사돼 있음 |
| 검토 폴더의 제외 PDF | 22 | 사람 검토에서 제외된 문서 |
| 옛 `corpus/` PDF | 68 | 옛 코퍼스(정책 41 / PDF 68). 새 코퍼스는 `04_corpus/`에 다시 만듦 |
| `full/files`, `current/files`, `docs/files`, `pilot/files`, `review/`, `manual/`의 PDF·파일 | 81 | 예전 단계에서 받은 파일. 확정 문서는 검토 폴더에 있음 |
| 빈 폴더 `docs/`, `recollect/probe/` | - | 비어 있음 |

CSV는 이 단계에서 하나도 지우지 않았다. 남긴 CSV 중 일부는 지금 없는 PDF 경로를 가리킨다.

## 2. 폴더 구조 재구성

파일은 옮기기만 했다(이동 전후 531개로 같음). 수집 스크립트 17개의 경로를 새 위치로 고쳤다. 자세한 구조와 대응표는 `data/README.md`에 있다.

## 3. CSV 삭제 (8개)

### 지운 파일

| 파일 | 내용 | 지운 이유 (삭제 전 확인한 것) |
|---|---|---|
| `archive/s7_recollect/s16_policy_summary_before630.csv` | 16번 재실행 전 백업한 정책별 요약(127행) | `s16_policy_summary.csv`와 **내용이 완전히 같음** |
| `archive/s7_recollect/search_candidates_before630.csv` | 16번 재실행 전 백업한 검색 후보(1,533행) | 1,533행이 **모두** `search_candidates.csv`(1,781행)에 그대로 있음. 6/30 신규 정책 검색 결과가 그 뒤에 덧붙었을 뿐 |
| `02_targets/active_targets_before_T3.csv` | 개인 대상 기준(T3) 변경 전 대상 목록(144개) | 지금 목록(132개)과 다른 12개가 **모두** `excluded_targets.csv`에 제외 사유와 함께 있음. 144 → 132 과정은 `COLLECTION_CRITERIA.md` T3에도 기록됨 |
| `archive/s3_search_pilot/accepted_docs.csv` | 시범 채택 문서 1차본(14행) | 14개 파일이 **모두** 2차본 `accepted_docs_v2.csv`(18행)에 있음. 13번 스크립트도 2차본만 읽음 |
| `archive/s3_search_pilot/review_sample.csv` | 시범 PDF 사람 판정용 표(32행) | 사람 판정 칸 3개가 **32행 모두 빈칸**. 실제 판정은 `accepted_docs_v2.csv`에 반영됨 |
| `archive/s4_search_full/review_sample.csv` | 전체 실행 PDF 사람 판정용 표(362행) | 사람 판정 칸 3개가 **362행 모두 빈칸**. 실제 판정(AI)은 `accepted_candidates.csv`에 있음 |
| `archive/s1_link_survey/survey_sample.csv` | 링크 조사 결과에서 화면 확인용으로 뽑은 표본(40행) | 원본 `link_survey.csv`에 전부 있음 |
| `archive/s7_recollect/s16_run.log` | 16번 실행 로그(CSV 아님) | 결과는 `s16_policy_summary*.csv`·`search_candidates.csv`에 있음 |

### 남긴 파일과 이유

**지금 쓰는 것**

| 파일 | 내용 |
|---|---|
| `03_corpus_review/review_list.csv` | 확정 목록의 단일 출처(`최종확정=Y` 53개) |
| `02_targets/active_targets.csv` | 11/30 기준 대상 132개. 17번 입력 |
| `02_targets/active_targets_20260630.csv` | 6/30 기준 대상 146개 |
| `02_targets/new630_t3.csv`, `targets_630new.csv` | 6/30 신규 26개의 T3 판정, 그중 포함 18개(16·17번 입력) |
| `02_targets/excluded_targets.csv`, `personal_review.csv` | 대상에서 뺀 정책과 사유, 개인 대상 판정 기록. 10번 입력 |

**스크립트 입력·각 단계의 최종 결과**

| 파일 | 내용 |
|---|---|
| `01_api/scope_review.csv` | 서울 범위 판정에서 애매했던 정책 목록(04번 출력) |
| `archive/s1_link_survey/link_survey.csv`, `link_classified.csv` | 링크 680개 조사 원본과 판정. `link_classified`는 10·11·15번 입력 |
| `archive/s2_attachments/attach_queue.csv`, `attach_log.csv`, `doc_inventory.csv`, `doc_policies.csv` | 첨부 수집 단계 결과. `doc_policies`는 10번 입력 |
| `archive/s3_search_pilot/accepted_docs_v2.csv` | 시범 채택 문서(13번 입력) |
| `archive/s4_search_full/accepted_candidates.csv` | 전체 실행 PDF 362개 판정(13번 입력) |
| `archive/s5_search_current/accepted_current.csv` | 2026 공고 재검색 판정(13번 입력) |
| `archive/s6_old_corpus/accepted_docs.csv`, `review_overrides.csv`, `manual/accepted_manual.csv`, `corpus/manifest.csv` | 옛 코퍼스 목록, 판정 변경 기록(사유·날짜), 수동 수집 판정, 옛 코퍼스 파일 목록 |
| `archive/s7_recollect/search_candidates.csv`, `s16_policy_summary.csv`, `s16_policy_summary_targets_630new.csv` | 재수집 검색 후보와 요약 |
| `archive/s7_recollect/youthcenter_attach_144.csv` | 온통청년 상세 첨부 144개 정책 전수 조회 결과 |

**판단 후 남긴 것 (지금 작업에는 안 쓰지만 기록의 근거)**

| 파일 | 내용 | 남긴 이유 |
|---|---|---|
| `archive/s7_recollect/review/review_index.csv` | 재수집 초기 검토표(25행) | `review_list.csv`가 대체했지만, 사람 검토 전 AI 판정 기록 |
| `archive/s7_recollect/s16_core_review_ai.csv` | 자동 '핵심 PDF 후보' 51개의 AI 판정 | "자동 후보 51개 중 약 9개만 채택"(휴리스틱 과대 추정)의 근거 |
| `archive/s7_recollect/core_survey.csv` | 시범 15개 정책 수동 조사표 | 재수집 시범 과정 기록 |
| `archive/s7_recollect/old_corpus_check.csv` | 옛 코퍼스 문서를 새 기준으로 재대조한 결과 | "옛 41정책 중 23정책 재사용 가능" 판단의 근거 |
| `archive/s3_search_pilot/pilot_policies.csv`, `archive/s4_search_full/pilot_policies.csv` | 정책별 최선 검색 결과 요약 | 후보 목록에서 다시 계산할 수 있지만 작음 |
| `archive/s3·s4·s5/candidates.csv` | 검색 후보 원본(합계 약 1.1MB) | "후보 1,539행, robots 차단 168행" 등 수치의 근거 |
