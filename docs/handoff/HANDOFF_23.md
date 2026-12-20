# HANDOFF_23 — 청년정책 RAG 리빌딩 23차 인수인계

- 작성일: 2026-12-20 (HANDOFF_22 커밋 뒤 17:05 ~ 17:22 작업분)
- 이전 문서: [HANDOFF_22.md](HANDOFF_22.md) — 같은 세션의 앞부분(git 자동화 계획, 0단계 구현)은 22에 있다
- 기준 문서: [PROJECT_CONTEXT.md](../../PROJECT_CONTEXT.md), [GIT_AUTOMATION_PLAN.md](../GIT_AUTOMATION_PLAN.md), [COMMIT_CONVENTION.md](../COMMIT_CONVENTION.md)

## 한 줄 요약

0단계 검증(V8 포함)을 마쳤다. 1단계에서 **공개 전 전체 이력 비밀값 검사(0건)**를 하고 GitHub 공개 저장소 **`inhohwang-dev/youth-policy-rebuild`**에 첫 push까지 끝냈다. 앞으로는 **방법 C**(클로드가 클라우드에서 브랜치·커밋·push·PR, 사용자는 리뷰·병합)로 진행한다.

## 현재 상태

### 코퍼스 (변경 없음)
- 정책 36 / PDF 53 / 2,012쪽

### git
- 원격: `origin` = `https://github.com/inhohwang-dev/youth-policy-rebuild.git` (**공개**, 저장소 이름은 하이픈)
  - PC 폴더 이름은 `youth_policy_rebuild`(밑줄) 그대로다. 둘은 달라도 된다.
- `main` 추적 설정 완료. 로컬 `main` = `origin/main` = `76b9470` (2026-12-20 17:21 확인)
- 커밋 15개(초기 커밋 `c4e3461`부터). 최근 순서:
  - `30f567e` chore(config): pre-commit·커밋 규칙 도입
  - `1141e92` chore: ruff 서식 일괄 적용
  - `f6161af` chore(config): ruff 캐시 폴더 git 제외
  - `df4d2e0` docs: HIGHLIGHTS에 개발 프로세스 자동화 추가
  - `76b9470` docs(handoff): HANDOFF_22 추가 ← HEAD
- 아직 커밋하지 않은 파일: `docs/handoff/HANDOFF_23.md`(이 문서), `docs/LOADER_EVAL_PLAN.md`(보류 초안, 계속 커밋하지 않음)
- 정리할 파일: `artifacts/repo.bundle`(이력 검사용 임시 파일, git 제외 폴더). `Remove-Item artifacts\repo.bundle`로 지운다.

### 다른 저장소 주의
- 같은 계정에 비공개 저장소 `inhohwang-dev/youth-policy-rag`(2026-10 마지막 push)가 따로 있다. 이번 프로젝트 저장소가 아니니 헷갈리지 않게 주의한다.

### 환경 (HANDOFF_22와 같음)
- uv 가상환경(`.venv`, Python 3.11.15). 설치는 `uv pip install -e ".[dev]"`
- git hook(pre-commit, commit-msg) 설치됨. `commit.template = .gitmessage`
- 클로드는 `.pre-commit-config.yaml`을 사용자 PC에 직접 쓸 수 없다. 임시 이름으로 넣고 사용자가 `Move-Item`으로 바꾼다.

## 이번 작업

### 1. 0단계 마무리
- 남은 커밋 3개를 확인했다(`f6161af`, `df4d2e0`, `76b9470`).
- **V8 통과**: 커밋할 때 `LF will be replaced by CRLF` 경고가 나오지 않는다(사용자 확인). 0단계 검증 V1~V8이 모두 끝났다.

### 2. 진행 방식 결정: 방법 C (사용자 결정)
| 방법 | 내용 |
|---|---|
| A | 사용자가 명령을 붙여 넣어 커밋 (지금까지 방식) |
| B | VS Code 터미널에서 Claude Code를 쓰고, 사용자가 명령을 승인 |
| **C (선택)** | 클로드가 클라우드에서 저장소를 받아 브랜치 생성·커밋·push·PR 생성까지 하고, 사용자는 GitHub에서 리뷰하고 병합 |

- C를 고른 이유: 처음 목표로 한 "실제 회사 협업" 흐름 그 자체다.
- 예외: `data/`가 필요한 작업(실험, 로더 평가)은 클라우드에 데이터가 없으므로 PC에서 A나 B로 커밋한다.
- 이번 세션에서 클로드는 사용자 PC의 셸을 쓸 수 없었다. 셸이 있더라도 리눅스 가상 환경이라 윈도우용 hook이 돌지 않는다. 그래서 A를 쓰지 않을 때는 C가 맞다.

### 3. 1단계: 공개 전 전체 이력 비밀값 검사
- 방법: 사용자가 `git bundle create artifacts\repo.bundle --all`로 이력을 묶고, 클로드가 클라우드에서 검사했다.

| 검사 | 범위 | 결과 |
|---|---|---|
| gitleaks 8.30.1 | 커밋 15개 전체(약 712KB) | **0건** |
| 0단계 검사기의 키 패턴 | 이력의 모든 파일 버전 | **0건** |
| 금지 경로(`data/`·`artifacts/`·`.env`·PDF·HWP) | 이력에 들어간 파일 121개 | **0건** |
| 1MB 넘는 파일 | 이력 전체 | **0건**(가장 큰 파일 26KB) |

- **`.env` 실제 값 대조 검사는 사용자 결정으로 건너뛰었다.** 온통청년·네이버처럼 형태가 정해지지 않은 키는 gitleaks가 놓칠 수 있다는 한계가 남는다. 위험은 낮다고 판단했다.

### 4. 1단계: GitHub 저장소 생성과 첫 push
- 사용자가 웹에서 공개 저장소를 만들었다. 이름은 `youth-policy-rebuild`(클로드는 `seoul-youth-policy-rag`를 추천했지만 사용자가 이 이름으로 결정).
- 겪은 문제 2가지(모두 해결)
  1. 원격 주소에 예시의 `<저장소이름>`이 그대로 들어갔다 → `git remote set-url`로 고침. 이 덕분에 검사 전에 push되지 않았다.
  2. 원격 주소를 밑줄 이름으로 적었다(`youth_policy_rebuild`) → GitHub 이름은 하이픈이라 "Repository not found"가 났다. 클로드가 GitHub 저장소 목록을 조회해 원인을 찾았고, 하이픈 주소로 고쳐 push에 성공했다.

## 다음 작업

1. [ ] (사용자) `Remove-Item artifacts\repo.bundle`로 검사용 파일 삭제
2. [ ] (사용자) 저장소 설명과 Topics 입력: GitHub 저장소 화면 → About ⚙
   - Description: `서울 청년이 지금 신청할 수 있는 정책을 원문 PDF 기준으로 찾아 주는 RAG`
   - Topics: `rag`, `llm`, `retrieval-augmented-generation`, `python`, `pre-commit`, `korean-nlp`
3. [ ] (사용자) 이 문서 커밋과 push: `git add docs/handoff/HANDOFF_23.md` → `git commit -m "docs(handoff): HANDOFF_23 추가"` → `git push`
4. [ ] **1단계 마무리 (새 세션 첫 작업)**: 클로드가 클라우드에서 저장소를 연결하고(push 권한) P2~P5를 확인한다.
   - P2: 공개 상태, 커밋 수, `data/`·`.env`·`LOADER_EVAL_PLAN.md`가 없음
   - P3: README의 한글과 표가 정상으로 보임
   - P4: 작성자가 noreply 메일로 표시됨
   - P5: 클라우드에서 `uv pip install -e ".[dev]"` → `pre-commit install` → `pytest` 통과
5. [ ] 방법 C 시험 운영: 작은 문서 작업 하나를 클로드가 브랜치 → 커밋 → push → PR까지 처리하고, 사용자가 병합해 본다. 예: `GIT_AUTOMATION_PLAN.md`에 1단계 완료와 저장소 주소를 반영하는 작업
6. [ ] 2~5단계 상세 규칙 작성(이슈 양식, 브랜치 이름, PR 양식, CI, AI 자동 리뷰, main 보호 규칙). 계획을 먼저 보여 주고 승인을 받는다.
7. [ ] (보류) 로더 평가 재개 여부는 사용자가 결정한다.

## 기여 구분

- **사용자**: 방법 C 결정, 저장소 이름(`youth-policy-rebuild`)·공개 결정, `.env` 대조 검사 생략 결정, GitHub 저장소 생성, 번들 생성·원격 연결·push 실행, V8 확인
- **클로드**: 방법 A·B·C 비교, 1단계 계획, 이력 검사(gitleaks 설치·실행, 키 패턴·금지 경로·큰 파일 검사), 원격 주소 오류 2건 원인 파악(git 설정 파일 확인, GitHub 저장소 목록 조회), push 결과 확인, 이 문서 작성

## 새 세션 시작 프롬프트

```markdown
청년정책 RAG 리빌딩을 이어서 진행해.
작업 폴더 youth_policy_rebuild를 연결했어. docs/handoff/에서 번호가 가장 큰 HANDOFF 파일을 먼저 읽어.
GitHub 저장소는 inhohwang-dev/youth-policy-rebuild(공개)이고, 앞으로는 방법 C(클라우드에서 브랜치·커밋·PR)로 진행할 거야.

로더 평가 설계는 보류 중이니 내가 말하기 전까지 꺼내지 마.
```
