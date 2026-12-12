# HANDOFF_02 — 청년정책 RAG 리빌딩 2차 인수인계

- 작성일: 2026-11-15
- 이전 문서: [HANDOFF_01.md](HANDOFF_01.md)
- 원본: Claude Doc "청년정책 RAG 리빌딩 — 2차 인수인계" (https://claude.ai/artifact/CNFYjiCdxNsQNP7kbj3VK6)

## 한 줄 요약

1단계(API 전수 수집과 범위 확정)가 끝났다. B안 범위 669건이 `data/policies_scoped.jsonl`에 있다. **다음 세션의 첫 작업은 2단계 링크 조사 스크립트 작성**이다.

다음 세션에서 클로드가 할 일은 세 가지다.

1. `survey_links.py`를 작성한다. 669건의 링크를 도메인별로 묶고, 링크마다 상태와 첨부파일 유무를 분류한다.
2. 사용자가 실행하고 요약 출력을 붙이면, 그 결과로 원문 수집 대상 사이트와 HWP 포함 여부를 함께 정한다.
3. 원문 확보 목표치(서울 주관 정책 기준)를 정한다.

## 1단계 결과

서울(`zipCd=11000`)로 837건을 받았고, 타 시도 168건을 빼서 669건을 남겼다.

| scope | 건수 | 내용 |
| --- | --- | --- |
| seoul_city | 116 | 서울시 주관 |
| seoul_gu | 21 | 자치구 주관 (판별 규칙 단순, 과소 집계 가능) |
| central | 532 | 중앙부처·공공기관, 전국 청년 대상 |
| other_region | 168 | 제외. 경북 32, 전남광주 24, 충남 16, 세종 15 등 유치형 정책 |
| **남긴 건수** | **669** | |

**검증** — `11000`이 서울 전체를 뜻하는지 두 가지로 확인했다. 종로구(11110) 819건이 모두 포함되었고(누락 0), 25개 구별 건수 최대 826건이 837건을 넘지 않았다.

**요약 지표 (837건 기준)**

- 링크 1개 이상: 727건. 파일(.pdf/.hwp) 직접 링크는 0건이고, 대부분 `.do`나 일반 웹페이지다.
- 링크 도메인 상위: youth.seoul.go.kr 123, kosaf 42, work24 41(+16), bokjiro 25, myhome 19
- 필드 채움률: refUrlAddr1 79%, aplyUrlAddr 43%, refUrlAddr2 23%, 나이 51~54%, 소득 금액 필드 0~2%
- 등록 연도: 2026년 455, 2025년 374, 2024년 8. 마감 정책이 섞여 있을 수 있다.

## API 명세 (실측으로 확정)

공식 문서는 표가 JS로 렌더링되어 읽히지 않았다. 그래서 `probe_api.py`로 직접 호출해 확정했다.

| 항목 | 값 |
| --- | --- |
| 엔드포인트 | `https://www.youthcenter.go.kr/go/ythip/getPlcy` (안내 페이지 예시의 `/opi/youthPlcyList.do`는 구형) |
| 파라미터 | `apiKeyNm`, `pageNum`, `pageSize`, `rtnType=json`, `zipCd` |
| 서울 지정 | `zipCd=11000`. `11`은 무시되어 전체 4029건이 나옴 |
| 페이지 크기 | 100은 정상, 500은 HTTP 500 |
| 응답 구조 | 목록 `result.youthPolicyList`, 건수 `result.pagging.totCount` |
| 정책 ID | `plcyNo` |
| 링크 필드 | `aplyUrlAddr`, `refUrlAddr1`, `refUrlAddr2` |
| 기관 필드 | `rgtrHghrkInstCdNm`(최상위, 7% 공란) → `rgtrUpInstCdNm` → `rgtrInstCdNm` → `sprvsnInstCdNm` |
| 대상 지역 | `zipCd` 필드에 법정시군구코드를 쉼표로 나열. 200개 이상이면 전국 단위 |

키는 `.env`의 `YOUTH_API_KEY`에 있다. 호출 간격은 1초, 실패하면 재시도한다.

## 면접용 발견

1단계에서 "데이터를 어떻게 모으고 다듬었나"라는 질문에 쓸 사례가 세 개 나왔다.

1. **"서울 정책"과 "서울 청년이 받을 수 있는 정책"은 다르다.** 서울 필터 837건 중 서울 주관은 137건(16%)뿐이다. 그래서 범위를 기관 기준이 아닌 사용자 자격 기준으로 정의했다.
2. **필드 하나만 믿으면 데이터를 잃는다.** 최상위기관 필드에만 의존했다면 서울 정책 53건(서울 주관의 약 40%)을 놓쳤다. 공란이면 하위 기관 필드로 차례로 내려가 판정했다. "광주시청"처럼 기관명 끝의 "청" 때문에 생긴 오분류도 규칙을 고쳐 잡았다.
3. **문서 대신 실측을 했다.** 공식 명세를 읽을 수 없어 탐침 호출로 엔드포인트, 서울 코드, 페이지 상한을 확정했다. `11000`이 서울 전체라는 것은 종로구 포함 여부와 구별 건수 상한으로 검증했다.

## 결정 사항

**확정**

| 항목 | 결정 |
| --- | --- |
| 범위 | B안: 서울 주관 + 중앙 정책, 타 시도 제외 → 669건 |
| 규모 방향 | 두 층 구조. API 텍스트 층은 669건 전부, 원문 층은 150~300건을 목표로 함(링크 조사 후 조정) |
| 규모를 키운 이유 | v2는 PDF 25건이라 top-5 검색만으로도 코퍼스의 20%를 봐서, 검색기 간 차이가 드러나기 어려웠다 |
| 작업 폴더 | `~/youth_policy_rebuild` |
| 실행 분담 | 클로드가 스크립트 작성, 사용자가 VS Code(Git Bash)에서 실행 |

**2단계 결과를 본 뒤 결정**

- [ ] HWP/HWPX를 수집 대상에 포함할지
- [ ] 원문 확보 목표치 (제안: 서울 주관 70% 이상, 중앙은 커버리지 리포트로 공개)
- [ ] 대응할 사이트 수 (상위 N개 도메인)
- [ ] JS 렌더링 사이트용 Playwright 허용 여부

**아직 열려 있음**

- [ ] 마감 정책 처리 규칙 (2024~2025년 등록 382건)
- [ ] 면접관 관점 설계 기준 (사용자 제공 예정)

## 폴더 구조와 환경

환경은 준비가 끝났다. 데스크톱 앱에 이 폴더를 연결하면 클로드가 스크립트를 직접 써넣을 수 있다.

```
youth_policy_rebuild/
├── .env                  # YOUTH_API_KEY (gitignore)
├── .env.example          # 빈 값
├── .gitignore            # .env, .venv/, __pycache__/, data/
├── requirements.txt      # requests, python-dotenv
├── probe_api.py          # API 구조 탐침 (완료, 재실행 불필요)
├── fetch_policies.py     # 서울 전수 수집 + 검증 (API 호출은 여기서만)
├── summarize.py          # 수집 요약 → data/summary.md
├── filter_scope.py       # B안 범위 확정 → policies_scoped.jsonl
└── data/
    ├── raw/page_001~009.json
    ├── probe/
    ├── policies.jsonl         # 837건
    ├── policies_scoped.jsonl  # 669건, scope 필드 포함 ← 2단계 입력
    ├── fetch_check.json
    ├── summary.md
    └── scope_review.csv
```

- Python 3.11.15, uv로 만든 `.venv`. 시스템 PATH의 `python`은 Windows 스토어 가짜라 venv를 켜야 한다(`source .venv/Scripts/activate`). 패키지 추가는 `uv pip install`로 한다.
- git은 아직 초기화하지 않았다.

## 2단계 링크 조사 설계

목표는 "어느 사이트에서 원문 파일이 실제로 나오는가"를 숫자로 보는 것이다. 원문 다운로드는 아직 하지 않는다.

**`survey_links.py`** — `policies_scoped.jsonl`만 읽는다

1. 정책별 링크 3개를 모아 URL 기준으로 중복을 제거한다(같은 공고가 여러 정책에 붙는 경우).
2. 링크마다 GET 요청을 한 번 보낸다. 간격은 도메인당 1~2초로 두고, 실행 전에 상위 도메인의 robots.txt를 확인한다.
3. 상태를 분류한다: 정상 / 없음 / 404 / 리다이렉트 / 로그인 필요 / JS 필요(본문이 거의 빈 HTML) / 타임아웃.
4. 정상 HTML에서는 첨부 링크 후보만 뽑는다. 대상은 `.pdf .hwp .hwpx .docx` 확장자, `download`·`fileDown`·`atchFile` 같은 패턴이다. HTML 원문은 `data/html/`에 저장하고, 화면에는 출력하지 않는다.
5. 결과를 `data/link_survey.csv`(링크 1행)로 저장한다.

**화면 요약** (사용자가 붙일 부분)

- 상태별 건수
- 도메인 상위 15: 링크 수, 정상 비율, 첨부 발견 비율, 첨부 확장자 분포
- scope별(서울시·자치구·중앙) 첨부 발견 정책 비율
- 정상인데 첨부 패턴이 0인 도메인 상위 5 → 셀렉터 확인 대상

**판단에 쓰는 법**

- 첨부 확장자 중 HWP 비중 → HWP 포함 여부
- 도메인별 첨부 발견 비율 × 링크 수 → 어댑터를 만들 상위 N개 사이트
- JS 필요 비율 → Playwright 필요 여부

**예상**: 링크는 1천 개 내외로, 실행에 20~40분 걸린다(대부분 대기 시간). 토큰은 작성과 해석을 합쳐 2만~4만이고, LLM 비용은 0이다. 중간에 끊겨도 이어받도록 만든다.

## 새 세션 시작 프롬프트

아래 문장을 새 대화에 그대로 붙이면 된다. 데스크톱 앱에서 `youth_policy_rebuild` 폴더를 연결해 두면 클로드가 스크립트를 직접 써넣는다.

```markdown
청년정책 RAG 리빌딩 2단계(링크 조사)를 진행해.
인수인계 문서: https://claude.ai/artifact/CNFYjiCdxNsQNP7kbj3VK6
작업 폴더: youth_policy_rebuild (입력: data/policies_scoped.jsonl, 669건)

문서의 '2단계 링크 조사 설계'대로 survey_links.py를 작성해줘.
실행은 내가 VS Code 터미널(Git Bash, venv 켠 상태)에서 하고 요약 출력만 붙여줄게.
결과를 보고 HWP 포함 여부, 대응할 사이트, 원문 확보 목표치를 같이 정하자.
토큰 절약 원칙(데이터는 파일로, 대화에는 요약만)을 지켜줘.
```

1차 문서: [HANDOFF_01.md](HANDOFF_01.md)
