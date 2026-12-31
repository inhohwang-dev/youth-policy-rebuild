# Git 자동화 계획

- 작성일: 2026-12-20
- 상태: **0단계·1단계 완료** (2026-12-20). 2~4단계 규칙 추가, 5단계 진행 전
- 저장소: [inhohwang-dev/youth-policy-rebuild](https://github.com/inhohwang-dev/youth-policy-rebuild) (공개)
- 관련 문서: [PROJECT_CONTEXT.md](../PROJECT_CONTEXT.md), [HIGHLIGHTS.md](HIGHLIGHTS.md)

## 1. 목적

실제 회사 협업처럼 **이슈 → 브랜치 → lint·test → commit → push → PR → CI 자동 검증 → 코드 리뷰 → main 병합 → CD·배포** 흐름을 갖춘다.

- 커밋 순간의 실수(비밀값·데이터 파일·형식 오류)를 자동으로 막는다.
- 커밋 이력을 정해진 형식으로 통일해 GitHub·포트폴리오에서 읽기 좋게 만든다.
- 커밋 자체를 자동으로 만들지는 않는다. 무엇을 언제 남길지는 사용자가 정한다.

## 2. 결정 사항 (2026-12-20)

| 항목 | 결정 |
|---|---|
| GitHub | 올린다. **공개 저장소** |
| 코드 리뷰 | **AI 자동 리뷰** (PR이 열리면 Claude가 리뷰 코멘트 작성) |
| 배포(CD) | 프로젝트가 끝난 뒤 결정 |
| 커밋 타입 | 9개 (C2) |
| 범위 | 10개 목록 제한, 해당 없는 범위가 생기면 확장 허용 (C3) |
| ruff | 적용. 대상은 새 코드 폴더만 (`data_collection/` 제외) |
| 제목 길이 | 최대 50자, 헤더 최대 72자. **평소에는 20~40자로 간결하게** (C4) |
| AI 공동 작성자 표기 | **하지 않는다** (C9) |
| 그 밖의 0단계 규칙 | 제안안 그대로 (H·G·R·T절) |
| 이슈 작성 범위 | **꼭 필요한 경우만** — `feat`·`fix`·`exp`·`eval`·`data`는 이슈 필수, 작은 문서·설정 작업은 PR만 (I3) |
| AI 리뷰 방식 | **Claude 공식 GitHub Action** (5단계). 인증은 **Max 구독 토큰**(GitHub Secrets) — 처음의 Workload Identity Federation에서 2026-12-31 변경(A10) |
| main 보호 예외 | **관리자도 예외 없음** — 인수인계 문서·`data/` 작업도 브랜치 → PR로 올린다 (5단계) |
| 커밋 단위 | 한 문장으로 설명되는 완결된 작업 하나 — 판단 기준 U1~U4, 본문 틀(왜 → 무엇 → 검증 → Refs). 자동 검사 없이 문서로만 둔다. 상세는 [COMMIT_CONVENTION.md](COMMIT_CONVENTION.md) |

## 3. 전체 단계

| 단계 | 내용 | GitHub 필요 | 시점 |
|---|---|---|---|
| 0 | 로컬 검사(pre-commit) + 커밋 메시지 규칙 | 아니요 | **완료** (2026-12-20) |
| 1 | 전체 이력 비밀값 검사(gitleaks) → 공개 저장소 생성 → 첫 push | 예 | **완료** (2026-12-20) |
| 2 | 이슈 양식(기능·버그·실험), 라벨, 브랜치 이름 규칙, `gh issue develop` | 예 | 1단계 후 |
| 3 | PR 양식, PR 제목 형식 검사, `Closes #N`으로 이슈 자동 닫기 | 예 | 〃 |
| 4 | CI(GitHub Actions): ruff·pytest·메시지 검사·gitleaks | 예 | 〃 |
| 5 | AI 자동 리뷰, main 보호 규칙(직접 push 금지·CI 통과 필수), Squash 병합 | 예 | 〃 |
| 6 | CD: Docker 이미지 빌드 → 배포 | 예 | 프로젝트 종료 후 결정 |

- 2~5단계의 상세 규칙은 0단계가 끝난 뒤 이 문서에 추가한다.

### 1단계 결과 (2026-12-20)

| 확인 | 결과 |
|---|---|
| 전체 이력 비밀값 검사 (gitleaks 8.30.1, 키 패턴, 금지 경로, 1MB 초과 파일) | 모두 0건 |
| 공개 저장소 생성·첫 push | 완료 — `inhohwang-dev/youth-policy-rebuild` |
| 올라가면 안 되는 파일 (`data/`·`.env`·`artifacts/`) | 저장소에 없음 |
| 커밋 작성자 메일 | 모두 GitHub noreply 메일 |
| README 화면 (한글·표) | 정상 표시 |
| 클라우드(리눅스)에서 설치 → `pre-commit run --all-files` → `pytest` | 모두 통과 (70 통과, 1 건너뜀) |

- `.env` 실제 값 대조 검사는 사용자 결정으로 건너뛰었다. 형태가 정해지지 않은 키(온통청년·네이버)는 gitleaks가 놓칠 수 있다는 한계가 남는다.
- 이후 작업 방식: 클로드가 클라우드에서 브랜치·커밋·push·PR을 만들고, 사용자가 GitHub에서 리뷰·병합한다. `data/`가 필요한 작업은 PC에서 커밋한다.
- 혼자 개발하므로 GitHub의 "승인 1명 필수"는 쓸 수 없다(PR 작성자는 자기 PR을 승인할 수 없다). 대신 AI 리뷰 + 본인 체크리스트 + CI 통과 필수로 대체한다.
- CI 서버에는 `data/`가 없으므로, 테스트는 작은 테스트용 PDF(`tests/fixtures/`)로 돌게 만든다. 실제 코퍼스로 하는 RAG 성능 평가는 CI에 넣지 않고 PC에서 실험으로 돌린다.

---

# 0단계 상세 규칙

## C. 커밋 메시지 규칙

### C1. 형식

```
<타입>(<범위>): <제목>      ← 첫 줄(헤더). 범위는 생략 가능
                            ← 빈 줄
<본문>                      ← 선택
                            ← 빈 줄
<꼬리말>                    ← 선택
```

### C2. 타입 9개

| 타입 | 쓰는 경우 | 헷갈릴 때 기준 |
|---|---|---|
| `feat` | 새 기능·모듈 추가 | 다른 곳에서 재사용하는 코드면 `feat` |
| `fix` | 버그 수정 | 잘못 동작하던 것을 고치면 `fix` |
| `refactor` | 동작은 그대로, 구조만 개선 | 결과가 바뀌면 `refactor`가 아님 |
| `exp` | 실험 실행, 실험 설정, 결과 기록 | 일회성 실험 스크립트·결과면 `exp` |
| `eval` | 평가셋, 평가 지표, 채점 코드 | 평가 "도구"를 만들면 `eval`, 평가를 "돌린 결과"는 `exp` |
| `data` | 데이터 수집·정제 규칙이나 스크립트 변경 | `data_collection/`, 코퍼스 기준 변경 |
| `docs` | 문서만 변경 | 코드가 하나라도 바뀌면 그 코드의 타입을 씀 |
| `test` | 테스트만 추가·수정 | 기능과 테스트를 함께 바꾸면 기능의 타입을 씀 |
| `chore` | 설정, 의존성, 도구, 잡일 | pre-commit, `pyproject.toml`, `.gitignore` |

### C3. 범위 10개 (생략 가능)

| 범위 | 대상 |
|---|---|
| `loader` | `src/youth_rag/loaders/`, 로더 평가 |
| `chunker` | `chunking/`, `preprocessing/` |
| `embedder` | `embeddings/` |
| `retriever` | `retrievers/`, `vectorstores/`, `query/`, `metadata/filters` |
| `reranker` | `rerankers/` |
| `generator` | `generation/`, `prompts/` |
| `config` | `configs/`, `config.py`, `registry.py`, git·검사 설정 |
| `app` | `app/` (Streamlit) |
| `collect` | `data_collection/`, 코퍼스, 메타데이터 구축 |
| `handoff` | `docs/handoff/` |

- 목록에 없는 범위는 검사에서 막는다. 오타나 같은 뜻의 다른 이름(`Loader`, `로더`)이 섞이는 것을 막기 위해서다.
- 여러 모듈에 걸친 변경은 범위를 생략한다.
- **확장 규칙**: 10개 중 어디에도 해당하지 않는 범위가 필요하면 목록을 늘릴 수 있다.
  1. 먼저 `chore(config): 커밋 범위 <이름> 추가` 커밋으로 목록과 이 표에 추가한다.
  2. 그다음 그 범위로 실제 작업 커밋을 한다.
  - 타입·범위 목록은 `pyproject.toml` 한 곳에만 두고, 검사기는 그 목록을 읽는다. 확장할 때 한 줄만 고치면 된다.

### C4. 제목 길이와 작성 규칙

| 규칙 | 기준 | 검사 |
|---|---|---|
| 제목(콜론 뒤) 길이 | **권장 20~40자**, 최대 50자 (한글도 1글자 = 1자) | 50자 초과는 막음. 40자 초과는 경고만 띄우고 통과 |
| 헤더 전체 길이 (타입 + 범위 + 제목) | 최대 72자 | 초과하면 막음 |
| 끝에 마침표(`.`, `。`) | 금지 | 막음 |
| 콜론 뒤 공백 1칸, 제목 비우지 않음 | 필수 | 막음 |
| 타입·범위는 영어 소문자 | 필수 | 막음 |
| 제목은 한국어로, "~ 추가 / 구현 / 수정"처럼 명사형 종결 | 권장 | 검사 안 함 |

- 50자와 72자는 **최대 허용 기준**이다. 평소에는 20~40자로 간결하게 쓴다.
- 길어지면 자세한 내용은 본문으로 옮긴다.

### C5. 본문

- 제목과 본문 사이에는 빈 줄 1개를 둔다(검사함).
- 무엇을, 왜 바꿨는지 적는다. 한 줄 72자 이내를 권장한다(검사 안 함).

### C6. 꼬리말

- `Refs: HANDOFF_22`: 관련 인수인계 문서
- (GitHub 이후) `Refs: #12`, `Closes #12`: 관련 이슈
- **이슈 번호 꼬리말 규칙 C6-1~C6-4** (2026-12-20 추가, 사용자 요청): 이슈가 있으면 `Refs: #번호` 필수, 브랜치 번호 기준 자동 검사. 상세는 [COMMIT_CONVENTION.md](COMMIT_CONVENTION.md)

### C7. 한 커밋에는 한 가지 목적

- 코드와 HANDOFF 문서는 따로 커밋한다(검사 안 함, 습관 규칙).

### C8. 자동으로 통과시키는 예외

- git이 만드는 메시지: `Merge ...`, `Revert "..."`, `fixup! ...`, `squash! ...`

### C9. AI 기여 표기

- 커밋 메시지에 AI 공동 작성자(`Co-authored-by`)를 **표기하지 않는다**.
- 사용자와 AI의 기여 구분은 지금처럼 HANDOFF 문서의 "기여 구분" 절에 기록한다.

### C10. 기존 커밋

- 지금까지의 커밋(`0976a47`, `12dbb9d`, `5a6a1bb` 등)은 형식에 맞으므로 고치지 않는다.

### 예시

```
feat(loader): pymupdf 로더 구현

쪽 번호를 메타데이터에 보존하도록 구현.
configs/baseline.yaml에서 로더 교체 가능.

Refs: HANDOFF_22
```

| 좋은 예 (20~40자) | 막히는 예 | 이유 |
|---|---|---|
| `docs(handoff): HANDOFF_22 추가` | `수정함` | 타입 없음 |
| `fix(retriever): 연도 필터 누락 수정` | `fixx: 수정` | 없는 타입 |
| `exp(chunker): 청크 크기 3종 비교 실험` | `feat(abc): 추가` | 없는 범위 |
| `chore(config): pre-commit 도입` | `docs: 문서 추가.` | 끝에 마침표 |

## H. 커밋 전 자동 검사 (pre-commit)

| 번호 | 검사 | 내용 | 걸리면 |
|---|---|---|---|
| H1 | 비밀값 (직접 작성) | ① `.env`의 **실제 키 값**이 커밋할 파일에 들어 있는지 그대로 대조 ② 일반 패턴(`sk-…`, `api_key = "…"` 등) 탐지. `.env.example`은 제외 | 막힘 |
| H2 | 금지 경로 | `data/`, `artifacts/`, `.env`, `*.pdf`, `*.hwp`, `*.hwpx`. 단 `tests/fixtures/`의 테스트용 PDF는 허용 | 막힘 |
| H3 | 큰 파일 | 1MB(1,000KB) 초과 | 막힘 |
| H4 | 공백·줄 끝 | 줄 끝 공백 제거, 파일 끝 줄바꿈 1개, 줄 끝 LF 통일 | 자동으로 고친 뒤 멈춤 → 다시 `git add` 후 커밋 |
| H5 | 파일 문법 | YAML·TOML 문법, 병합 충돌 표시(`<<<<<<<`), 대소문자만 다른 파일명 | 막힘 |
| H6 | ruff | 검사(lint) + 정리(format). 대상은 R절 | 고칠 수 있는 건 자동으로 고치고, 나머지는 막힘 |
| H7 | 커밋 메시지 | C1~C8 검사. 틀린 곳을 한국어로 안내 | 막힘 (40자 초과는 경고만) |

## G. 줄 끝 통일 (`.gitattributes`)

- 모든 텍스트 파일은 **LF**로 저장한다. CI(리눅스)와 맞추고 `LF will be replaced by CRLF` 경고를 없앤다.
- 윈도우 전용 스크립트(`*.bat`, `*.ps1`)만 CRLF로 둔다.
- PDF·이미지는 바이너리로 지정해 변환하지 않는다.
- 현재 코드 48개 파일은 이미 모두 LF다(2026-12-20 확인).

## R. ruff 설정

| 항목 | 값 | 이유 |
|---|---|---|
| 대상 | `src/`, `tests/`, `scripts/`, `app/` | `data_collection/`은 수집이 끝난 스크립트라 제외 |
| 줄 길이 | 100자 | 기본값 88은 한국어 문자열에 빡빡함 |
| 파이썬 버전 | 3.10 기준 | `pyproject.toml`의 `>=3.10`과 맞춤 |
| 규칙 묶음 | E, W(형식) · F(명백한 오류) · I(import 정렬) · B(버그 패턴) · UP(최신 문법) | 실무에서 흔히 쓰는 조합 |
| 끄는 규칙 | E501(줄 길이) | 대부분 한국어 주석·문자열이고, 코드 줄은 format이 알아서 줄임 |

**시험 실행 결과** (2026-12-20, 현재 코드 48개 파일, 클라우드 복사본으로 실행)

| 내용 | 건수 | 처리 |
|---|---:|---|
| E501 줄 길이 초과 | 85 | 규칙을 끄므로 해당 없음 |
| 자동 수정 가능 (import 정렬, `Optional[X]` → `X \| None` 등) | 19 | 첫 실행 때 자동 수정 |
| 직접 수정 필요 | 6 | 헷갈리는 변수명(`l`, `O`) 3, `zip()` 길이 불일치 위험 2, lambda 대입 1 |
| format으로 바뀌는 파일 | 36 / 48 | 따옴표·줄바꿈·공백만 바뀜, 동작은 바뀌지 않음 |

- `scripts/classify_pages.py`도 format 대상이라 md5 지문(`a238d3cb`)이 바뀐다. 판정 로직은 그대로이며, 새 지문은 HANDOFF에 기록한다.

## T. 커밋 입력 틀 (`.gitmessage`)

`git commit`만 입력하면 편집기에 아래 주석이 미리 뜬다. `#` 줄은 커밋에 들어가지 않는다.

```
# <타입>(<범위>): <제목 — 권장 20~40자, 최대 50자, 마침표 없이>
#
# 본문: 무엇을, 왜 (선택)
#
# Refs: HANDOFF_NN
#
# 타입: feat fix refactor exp eval data docs test chore
# 범위: loader chunker embedder retriever reranker generator
#       config app collect handoff  (생략 가능)
```

- VS Code 소스 제어 창에서 메시지를 입력하면 이 틀은 뜨지 않는다. 검사(H7)는 어느 쪽으로 커밋하든 똑같이 작동한다.

## 4. 0단계에서 만들거나 바꿀 파일

| 구분 | 파일 | 내용 |
|---|---|---|
| 새로 만듦 | `.pre-commit-config.yaml` | H1~H7 연결 |
| 새로 만듦 | `.gitattributes` | G절 |
| 새로 만듦 | `.gitmessage` | T절 |
| 새로 만듦 | `scripts/hooks/check_commit_msg.py` | 메시지 검사기 (H7) |
| 새로 만듦 | `scripts/hooks/check_secrets.py` | 비밀값 검사기 (H1) |
| 새로 만듦 | `tests/test_check_commit_msg.py` | 통과·차단 메시지 각 10개 이상 |
| 새로 만듦 | `tests/test_check_secrets.py` | 가짜 키로 탐지 확인 |
| 새로 만듦 | `docs/COMMIT_CONVENTION.md` | C절 (사람이 읽는 규칙 문서) |
| 수정 | `pyproject.toml` | 개발용 패키지에 `pre-commit`·`ruff` 추가, `[tool.ruff]` 설정, 타입·범위 목록 |
| 수정 | `README.md` | "개발 환경 설정" 몇 줄 |
| 수정 | `docs/HIGHLIGHTS.md` | 강조점 1항목 (문구는 따로 확인받음) |
| 자동 변경 | `src/`·`tests/`·`scripts/`·`app/`의 36개 파일 | ruff 정리 + 직접 수정 6건 |

## 5. 진행 순서와 역할

| 순서 | 할 일 | 하는 사람 |
|---|---|---|
| 1 | 규칙 확정 | 사용자 + 클로드 (**완료, 2026-12-20**) |
| 2 | 설정 파일·검사기·테스트·규칙 문서 작성 | 클로드 (승인 후) |
| 3 | 클라우드에서 검사기 테스트·ruff 시험 실행 → 결과 보고 | 클로드 |
| 4 | 설치 명령 실행 | 사용자 |
| 5 | 확인 시나리오 V1~V8 실행 | 사용자 (명령은 클로드가 안내) |
| 6 | 커밋 3개로 나눠 커밋 | 사용자 |

**설치 명령** (VS Code 터미널, 가상환경을 켠 상태)

```
pip install -e .[dev]
pre-commit install --hook-type pre-commit --hook-type commit-msg
git config commit.template .gitmessage
```

- 처음 실행할 때 pre-commit이 GitHub에서 검사 도구를 내려받아 1~2분 걸린다.

**커밋 나누기**

1. `chore(config): pre-commit·커밋 규칙 도입`: 설정 파일, 검사기, 테스트, 규칙 문서
2. `chore: ruff 서식 일괄 적용`: 36개 파일 자동 정리 + 직접 수정 6건 (동작 변화 없는 변경만 따로 모음)
3. `docs(handoff): HANDOFF_22 추가`

## 6. 확인 방법 (모두 통과하면 0단계 완료)

| 번호 | 시나리오 | 기대 결과 |
|---|---|---|
| V1 | `.env`의 실제 키를 넣은 파일을 커밋 | H1에서 막힘 |
| V2 | `git add -f data/accepted_docs.csv` 후 커밋 | H2에서 막힘 |
| V3 | 2MB 더미 파일을 커밋 | H3에서 막힘 |
| V4 | `수정함` / `fixx: 수정` / `feat(abc): 추가` / 제목 51자 이상 / 끝에 마침표 | 모두 H7에서 막히고, 이유가 한국어로 표시됨 |
| V5 | `docs(handoff): HANDOFF_22 추가` | 통과 |
| V6 | 제목 41~50자 메시지 | 경고가 뜨고 통과 |
| V7 | `pre-commit run --all-files`, `pytest` | 전체 통과 |
| V8 | 커밋할 때 CRLF 경고 | 더 이상 나오지 않음 |

- V1~V3에서 쓴 시험용 파일은 커밋하지 않고 지운다(사용자 터미널에서 삭제).

---

# 2단계 상세 규칙 — 이슈와 브랜치

## I. 이슈

### I1. 이슈 양식 3종 (`.github/ISSUE_TEMPLATE/`)

| 양식 | 파일 | 쓰는 때 | 적는 칸 | 자동 라벨 |
|---|---|---|---|---|
| 기능 | `feature.yml` | 새 부품·기능 | 목적 · 할 일 · 완료 기준 · 범위 | `feat` |
| 버그 | `bug.yml` | 잘못 동작할 때 | 증상 · 재현 방법 · 기대 결과 · 환경 | `fix` |
| 실험 | `experiment.yml` | 설정 비교 실험 | 가설 · 조건 · 지표 · 판정 기준 · 결과와 원인 분석 | `exp` |

- 양식 없는 빈 이슈는 막는다 (`config.yml`의 `blank_issues_enabled: false`).
- 실험 양식은 **가설과 판정 기준을 실행 전에** 적게 만든다. 결과를 본 뒤 기준을 바꾸지 않는다.
- `eval`·`data` 이슈는 기능 양식으로 만들고 라벨만 바꾼다.

### I2. 라벨

- 종류 라벨 9개: 커밋 타입과 같다 (`feat` `fix` `refactor` `exp` `eval` `data` `docs` `test` `chore`).
- 상태 라벨 1개: `blocked` — 다른 작업을 기다리는 중.
- 범위(loader 등)는 라벨로 만들지 않는다. 이슈 제목과 양식의 범위 칸으로 충분하다.
- GitHub 기본 라벨(`bug`, `enhancement` 등)은 그대로 둔다(정리 여부는 따로 정한다).

### I3. 이슈를 만드는 경우 (사용자 결정: 꼭 필요한 경우만)

| 이슈 필수 | 이슈 없이 PR만 |
|---|---|
| `feat` `fix` `exp` `eval` `data` | `docs` `chore` `test` `refactor`의 작은 작업 |

- 이유: 작은 문서 수정까지 이슈를 만들면 기록만 늘고 이슈 목록을 읽기 어려워진다.
- 작은 작업이라도 여러 PR에 걸치거나, 나중에 근거로 다시 찾아볼 결정이 들어 있으면 이슈를 만든다.

## B. 브랜치

### B1. 이름: `<타입>/<이슈번호>-<짧은-영문-설명>`

| 경우 | 예 |
|---|---|
| 이슈 있음 | `feat/12-pymupdf-loader`, `exp/15-chunk-size` |
| 이슈 없음 | `docs/git-plan-stage1`, `chore/git-stage2-issues` |

- 타입은 커밋 타입 9개 중 하나. 설명은 영문 소문자와 하이픈, 2~4단어.
- 브랜치 하나 = PR 하나. 병합한 브랜치는 지운다(5단계에서 자동 삭제 설정).
- 이슈 화면 오른쪽 **Development → Create a branch**로 만들면 이슈와 브랜치가 연결된다. 클로드가 클라우드에서 만들 때는 PR 본문의 `Closes #번호`로 연결한다(3단계).

---

# 3단계 상세 규칙 — PR

## P. Pull Request

### P1. PR 양식 (`.github/pull_request_template.md`)

PR을 열면 본문에 자동으로 채워진다. 순서: **왜 → 무엇 → 검증 → 체크리스트 → `Closes #번호` → `Refs: HANDOFF_NN`**

| 칸 | 적는 것 |
|---|---|
| 왜 | 문제와 필요성 |
| 무엇 | 바꾼 파일과 내용, 주요 결정이 있으면 이유와 대안 |
| 검증 | 실행한 명령과 결과, 실험이면 결과 위치 |
| 체크리스트 | `data/`·`.env` 없음 · PR 제목 규칙 · 실험 기록 · HIGHLIGHTS 반영 |

- 면접에서 "무엇을, 왜, 어떻게 확인했나"를 PR 하나로 설명할 수 있게 하는 것이 목적이다.

### P2. PR 제목 = 커밋 메시지 형식

- Squash 병합(5단계 M3)에서는 **PR 제목이 main에 남는 커밋 메시지**가 된다. 그래서 PR 제목도 커밋 규칙(C1~C4: 타입·범위·길이·마침표 없음)을 지킨다.
- GitHub가 Squash 커밋 끝에 `(#번호)`를 붙인다. 헤더 72자 기준은 이 꼬리를 뺀 길이로 본다.
- 검사는 4단계 CI의 `pr-title`에서 한다. 검사기는 0단계의 `scripts/hooks/check_commit_msg.py`를 그대로 써서 규칙을 한 곳(`pyproject.toml`)에서만 관리한다.

### P3. 이슈 자동 닫기

- PR 본문에 `Closes #12`를 적으면 main에 병합될 때 이슈 12가 자동으로 닫힌다.
- 이슈가 없는 PR(I3의 작은 작업)은 `Closes` 줄을 지운다.
- 하나의 PR이 이슈 여러 개를 닫으면 `Closes #12, closes #13`처럼 각각 적는다.

---

# 4단계 상세 규칙 — CI

## K. GitHub Actions (`.github/workflows/ci.yml`)

### K1. 언제 도나

- PR을 열 때, PR에 새로 push할 때, **PR 제목만 고칠 때**(제목 검사 재실행), main에 병합될 때.
- 같은 PR에 새로 push하면 이전 검사는 취소한다(`concurrency`).
- 공개 저장소라 GitHub Actions 사용료는 없다.

### K2. 검사 4개

| 이름 | 하는 일 | 왜 필요한가 |
|---|---|---|
| `lint` | `pre-commit run --all-files` (H1~H6: 비밀값·금지 경로·큰 파일·문법·공백·ruff) | PC에서 hook을 건너뛰거나(`--no-verify`) 설치하지 않은 커밋도 잡는다 |
| `test` | `pytest` (Python 3.11) | 코드가 깨지지 않았는지 확인 |
| `pr-title` | `check_commit_msg.py --title "<PR 제목>"` (PR에서만) | Squash 병합 때 PR 제목이 main 커밋 메시지가 된다 (P2) |
| `secrets` | gitleaks 8.30.1로 PR에 들어온 커밋 전체 검사 | `.env`가 없는 CI에서도 키 패턴을 잡는 두 번째 그물. `lint`는 마지막 파일 상태만 보지만 이것은 **중간 커밋까지** 본다 |

- 5단계 M1에서 이 4개를 "통과해야 병합 가능"으로 묶는다. (`pr-title`은 main push에서는 돌지 않는다.)

### K3. 안전하게 쓰기

| 규칙 | 이유 |
|---|---|
| 외부 Action은 **커밋 SHA로 고정**하고 옆에 태그를 주석으로 적는다 | 태그는 나중에 다른 코드로 바뀔 수 있다(공급망 공격 대비) |
| gitleaks는 공식 릴리스를 받아 **SHA256 체크섬을 확인**한 뒤 실행 | 내려받은 파일이 바뀌지 않았는지 확인 |
| 권한은 `contents: read`만 | 검사는 코드를 읽기만 한다 |
| PR 제목은 **환경 변수로** 넘긴다 | 제목을 명령 줄에 직접 넣으면 제목에 쓴 명령이 실행될 수 있다(스크립트 주입) |
| gitleaks 결과는 `--redact`로 값을 가린다 | 공개 저장소의 CI 로그에 키가 찍히지 않게 |

### K4. CI에 넣지 않는 것

- 실제 코퍼스(`data/`)를 쓰는 RAG 평가·실험 — CI 서버에 데이터가 없다. PC에서 실험으로 돌리고 결과를 `experiments/`에 남긴다.
- 커밋 하나하나의 메시지 검사 — Squash 병합이라 main에는 PR 제목만 남는다. 개별 커밋은 PC의 commit-msg hook이 본다.

### K5. 실패했을 때

- PR 화면의 **Checks** 탭에서 실패한 검사 → 로그를 연다. `lint`는 `--show-diff-on-failure`로 무엇이 바뀌어야 하는지 보여 준다.
- 고쳐서 같은 브랜치에 push하면 자동으로 다시 돈다. `pr-title`은 PR 제목만 고치면 다시 돈다.
- 검사를 끄거나 건너뛰어 통과시키지 않는다.

## S. 소요 시간 최적화 (2026-12-20 추가, 사용자 요청)

> 배경: 이전 팀 프로젝트에서 규모가 커지며 lint·pytest·AI 리뷰가 길어져 불편했다. 지금(약 30초)은 빠르지만, RAG 코드가 들어오며 느려질 지점을 규칙으로 미리 막는다.

**도입 시점 실측 (PR #4)**: lint 20초 · test 12초 · pr-title 8초 · secrets 4초 → 동시 실행으로 전체 약 30초

| 규칙 | 내용 | 막는 것 |
|---|---|---|
| S1 | 무거운 테스트에 표시: `@pytest.mark.slow`(모델·큰 파일), `@pytest.mark.api`(외부 API). PR CI는 `-m "not slow and not api"`로 제외하고 PC에서만 돈다. 표시는 `pyproject.toml`에 등록하고 `--strict-markers`로 오타를 막는다 | 모델 다운로드·API 대기 |
| S2 | CI 테스트는 네트워크 없이 작은 테스트 PDF(`tests/fixtures/`)와 가짜 임베더만 쓴다 | 다운로드 대기 |
| S3 | CI가 가장 느린 테스트 10개를 로그에 출력한다 (`--durations=10`) | 느려진 테스트를 늦게 발견 |
| S4 | lint: PR은 **바뀐 파일만**, main 병합 때 전체 검사. lint job은 `pre-commit`만 설치(프로젝트 패키지 설치 생략) | 저장소가 커질수록 늘어나는 검사·설치 시간 |
| S5 | uv 패키지 캐시(`pyproject.toml` 기준), pre-commit 도구 캐시 | 매번 반복되는 설치 |
| S6 | 문서만 바뀐 PR(`docs/`, `*.md`, 이슈 양식)은 test 단계를 건너뛰고 "통과"로 끝낸다 | 문서 PR의 불필요한 테스트 |
| S7 | AI 리뷰 범위·횟수 제한 (5단계 A절) | 리뷰 시간·토큰 |

- **S6 주의**: `paths` 필터로 job 자체를 띄우지 않으면, 병합 필수 검사가 "대기 중"으로 남아 병합 버튼이 영원히 잠긴다. 그래서 job은 항상 띄우고 안에서 단계만 건너뛴다.
- **시간 목표**: PR CI 전체 **2분 이내**. 3분을 넘기 시작하면 규칙을 다시 검토한다(병렬 테스트 `pytest-xdist` 등).
- **상한**: 각 job `timeout-minutes` 설정 — 멈춘 검사가 끝없이 돌지 않게 한다.
- 이미 적용: 검사 4개 동시 실행, 새 push 시 이전 실행 취소, gitleaks는 PR 범위 커밋만.

---

# 5단계 상세 규칙 — AI 리뷰

## A. AI 자동 리뷰 (`.github/workflows/ai-review.yml`)

| 규칙 | 내용 |
|---|---|
| A1 리뷰 시점 | PR을 **처음 열 때 한 번**(reopened·ready_for_review 포함). 다시 받으려면 PR에 `@claude` 댓글. push할 때마다 돌지 않는다 |
| A2 건너뛰는 PR | 초안(Draft) PR, 문서(`docs/`·`*.md`)만 바꾼 PR |
| A3 리뷰 범위 | **바뀐 부분(diff)만** 읽는다 |
| A4-1 대화 횟수 | 최대 **8턴** (`--max-turns 8`) — 토큰을 직접 막는 장치 |
| A4-2 도구 제한 | `gh pr diff`·`gh pr view`·코멘트 쓰기(요약·줄 단위)만 허용. 저장소 파일을 열 수 없어 읽는 양이 diff 크기로 고정된다 |
| A4-3 큰 PR | 바뀐 줄이 **600줄**을 넘으면 자동 리뷰를 생략하고 안내 댓글만 남긴다. `@claude`로 직접 요청하면 리뷰한다 |
| A4-4 제한 시간 | **5분** — 멈췄을 때 끊는 안전장치 |
| A4-5 비용 상한 | Max 구독 사용 한도를 함께 쓴다(API 요금 없음). 리뷰 1회 사용량은 A4-1~A4-4로 묶는다 |
| A5 병합 조건 | **넣지 않는다.** 리뷰가 실패해도 병합을 막지 않는다 |
| A6 리뷰 기준 | 버그·예외·테스트 누락 / 비밀값·`data/` 혼입 / 재현성 / 실험 규칙(test 셋 금지, 판정 기준 사전 기록) / 커밋·PR 규칙 / 무거운 테스트 표시 |
| A7 출력 | 줄 단위 코멘트 + 요약 1개, 심각도 🔴 필수 / 🟡 권장 / 💬 참고, 한국어 |
| A8 권한 | `contents: read`, `pull-requests: write`(코멘트), `id-token: write`(Claude GitHub 앱 토큰 발급). 코드 수정·push 불가 |
| A9 리뷰어 | Claude GitHub 앱(`claude` 봇) |

- 모델: Sonnet 계열(`claude-sonnet-5-5`) — 리뷰는 빠르게 자주 돌아야 하므로 시간·비용을 우선했다.
- 600줄·8턴은 처음 값이다. 첫 리뷰의 실제 시간·사용량을 보고 조정한다.

### A10. 인증: Max 구독 토큰 (2026-12-31 변경, #12)

| 항목 | 값 |
|---|---|
| 방식 | `claude setup-token`으로 만든 구독 토큰을 GitHub Secrets에 저장해 쓴다 |
| Secret 이름 | `CLAUDE_CODE_OAUTH_TOKEN` (Repository secret) |
| 유효기간 | 1년. 2026-12-31에 등록했으므로 **2027-12월 안에 새로 만들어 교체**한다 |
| 관리 | 토큰 값은 채팅·이슈·코드·로그에 남기지 않는다 |

**바꾼 이유**: 처음에는 저장된 키가 없는 Workload Identity Federation(WIF)과 Max 월 API 크레딧을 썼다. 인증은 됐지만 리뷰가 `Credit balance is too low`(billing_error)로 실패했다. 월 API 크레딧은 API 직접 호출에만 적용되고, 리뷰 Action이 실행하는 Claude Code에는 적용되지 않는다. 확인 과정은 #12에 있다.

| 대안 | 고르지 않은 이유 |
|---|---|
| WIF 유지 + 콘솔 크레딧 충전 | 저장할 토큰이 없어 더 안전하지만 리뷰마다 비용이 든다 |
| API를 직접 호출하는 리뷰 스크립트 | 월 크레딧을 쓸 수 있지만 직접 만들고 관리해야 한다 |

- 감수한 점: 공개 저장소의 Secrets에 1년짜리 토큰을 둔다. 포크에서 온 PR의 실행에는 Secrets가 전달되지 않고, `@claude` 재요청은 저장소 권한이 있는 사람만 할 수 있다(A8의 권한 제한도 그대로).
- 한계: 줄 단위 코멘트를 올리기 전 한 번 더 거르는 부가 기능(`classify_inline_comments`)은 API 키에서만 동작해 빠진다.
