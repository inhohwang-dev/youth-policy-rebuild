# data_collection — 데이터 수집 단계 (메인 RAG 이전)

RAG 파이프라인에 넣을 원천 데이터를 모으고 범위를 정하는 스크립트 모음이다.
메인 RAG 프로젝트의 폴더 구조는 이후 따로 설계하며, 이 폴더는 그 이전 단계만 담는다.

- 모든 스크립트는 프로젝트 루트의 `data/`와 `.env`를 사용한다(`common.py`). 어느 위치에서 실행해도 같다.
- 2026-12-12 data 폴더 구조를 정리했다(`data/README.md`). 표의 파일 위치는 정리 전 기준으로 적혀 있으니, 지금 위치는 `data/README.md`의 대응표를 본다. 스크립트 코드는 새 위치로 고쳤다.
- 네트워크 요청은 01·02·05·08에서만 한다. 03·04·06·07·09는 파일만 읽으므로 몇 번이고 다시 돌려도 된다.
- LLM 호출은 없다.

## 실행 순서

프로젝트 루트에서 venv를 켠 상태(`source .venv/Scripts/activate`)로 실행한다.

| 순서 | 스크립트 | 단계 | 하는 일 | 입력 → 출력 |
|---|---|---|---|---|
| 01 | `01_probe_api.py` | 1. API 수집 | 온통청년 API 구조 탐침 (완료, 재실행 불필요) | → `data/01_api/probe/` |
| 02 | `02_fetch_policies.py` | 1. API 수집 | 서울(`zipCd=11000`) 전수 수집 + 포함 검증 | → `data/01_api/raw/`, `policies.jsonl`(837), `fetch_check.json` |
| 03 | `03_summarize_policies.py` | 1. API 수집 | 수집 결과 요약 | `policies.jsonl` → `summary.md` |
| 04 | `04_filter_scope.py` | 1. 범위 확정 | B안 범위(서울 주관 + 중앙) 필터 | `policies.jsonl` → `policies_scoped.jsonl`(669), `scope_review.csv` |
| 05 | `05_survey_links.py` | 2. 링크 조사 | 정책 링크 상태·첨부 후보 조사 (이어받기 지원) | `policies_scoped.jsonl` → `link_survey.csv`, `html/` |
| 06 | `06_summarize_survey.py` | 2. 링크 조사 | 저장된 HTML로 페이지 유형 판정 + 요약 + 검증 표본 | `link_survey.csv`, `html/` → `link_classified.csv`, `survey_summary.md`, `survey_sample.csv` |
| 07 | `07_extract_attach_links.py` | 3. 원문 수집 | 정책전용 페이지 HTML에서 첨부 URL 추출 (오프라인). 받을 수 없는 JS 함수형·게시판 목록 의심(review)은 표시만 | `link_classified.csv`, `link_survey.csv`, `html/` → `attach_queue.csv` |
| 08 | `08_download_attachments.py` | 3. 원문 수집 | 첨부 다운로드(네트워크). 실제 형식은 매직 바이트로 판정, 문서만 저장. 이어받기·`--retry` | `attach_queue.csv` → `docs/files/<att_id>.<형식>`, `attach_log.csv` |
| 09 | `09_summarize_docs.py` | 3. 원문 수집 | zip 풀기, PDF 텍스트 층 검사(pymupdf), 정책명 관련도, 정책별 A~E 분류 (오프라인) | `attach_queue.csv`, `attach_log.csv`, `docs/files/` → `docs/unzipped/`, `doc_inventory.csv`, `doc_policies.csv`, `docs_summary.md` |
| 18 | `18_build_corpus.py` | 5. 코퍼스 생성 | 확정 코퍼스를 RAG 입력 형태로 생성(PDF 복사·이름 변경, 정책·문서 표, 코드 한글 변환, 검증 10개). 재실행해도 같은 결과 | `03_corpus_review/`(review_list·review_to_plcyno·PDF), `01_api/policies_scoped.jsonl` → `04_corpus/`, `01_api/policies_final_corpus(.jsonl/_readable.json)` |
| - | `code_table.py` | 공용 | 온통청년 API 코드 → 한글 이름 (`docs/API_CODE_TABLE.md`) | - |

> 10~17번 행은 아직 이 표에 없다 (HANDOFF_13 다음 작업 5에서 갱신 예정).

```bash
python data_collection/05_survey_links.py --limit 30         # 시범
python data_collection/06_summarize_survey.py
python data_collection/05_survey_links.py                    # 전체 (이어서 진행)
python data_collection/05_survey_links.py --detail-probe 20  # 온통청년 상세 페이지 탐침
python data_collection/06_summarize_survey.py
```

## 05 링크 조사 규칙

- 도메인마다 robots.txt를 확인하고, 막힌 URL은 요청하지 않는다(`robots_blocked`).
- 같은 도메인 요청 간격 1.5초, 타임아웃 15초, User-Agent 명시. 로그인이 필요한 페이지는 기록만 한다.
- 상태: `ok` / `js_needed`(본문 텍스트 200자 미만, 휴리스틱) / `file_direct` / `login_redirect` / `forbidden` /
  `not_found` / `http_error` / `other_type` / `timeout` / `ssl_error` / `conn_error` / `robots_blocked` / `invalid_url` / `error`
- 첨부 후보: `.pdf .hwp .hwpx .doc(x) .xls(x) .zip` 확장자, `download·fileDown·atchFile` 등 href·onclick 패턴.
  원문은 내려받지 않는다.
- `js_needed`일 때 원인을 `js_hint`에 남긴다: `meta_refresh` / `js_redirect` / `iframe` / `spa` / `unknown`.
  앞의 셋은 대상 주소를 한 번 따라가 다시 판정한다(`redirect` 열에 기록). 끝까지 비면 Playwright 후보다.
- 첨부 후보에서 미리보기·뷰어 링크는 빼고, 라벨이 '다운로드'뿐이면 같은 칸의 파일명에서 확장자를 찾는다.
- `html_id`: 판정에 쓴 HTML 파일. 리다이렉트를 따라갔으면 따라간 페이지의 파일이다.

## 06 페이지 유형 판정 (오프라인)

HTTP 200이어도 사이트 첫 화면이거나 정책과 무관한 페이지가 많다. 06은 05가 저장한 HTML로 다시 판정하므로
기준(`REL`, `SHARED_MIN`, `MAIN_PATH`)을 바꿔도 사이트에 다시 요청하지 않는다.

- **공용**: 사이트 첫 화면(`/`·`main`·`index`·`home` 등, 리다이렉트로 도착한 곳 포함) 또는 정책 3개 이상이 함께 쓰는 링크
- **정책전용**: 공용이 아니고, 연결된 정책의 핵심 단어(흔한 단어 제외)가 본문에 50% 이상 나옴
- **무관**: 그 밖
- 정책 단위 집계는 그 정책 **자신의** 이름이 맞은 정책전용 페이지만 인정한다. 공용·무관 페이지의 첨부 후보는 세지 않는다.
- 05가 기록하는 `name_match`는 참고값이고, 판정은 06이 정책별로 다시 계산한다.

- `js_needed`·페이지 유형 기준은 휴리스틱이므로 `survey_sample.csv`로 사람 판정과 대조해 일치율을 기록한다.

## 이전 파일명

2026-11-15에 루트에서 이 폴더로 옮기며 이름을 바꿨다. 내용은 데이터 경로 처리(`common.py`)만 달라졌다.

| 이전 | 현재 |
|---|---|
| `probe_api.py` | `01_probe_api.py` |
| `fetch_policies.py` | `02_fetch_policies.py` |
| `summarize.py` | `03_summarize_policies.py` |
| `filter_scope.py` | `04_filter_scope.py` |
