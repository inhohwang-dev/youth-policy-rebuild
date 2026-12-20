# HANDOFF_22 — 청년정책 RAG 리빌딩 22차 인수인계

- 작성일: 2026-12-20 (작업 세션: 2026-12-20 00:39 ~ 17:05, 중간 휴식 포함)
- 이전 문서: [HANDOFF_21.md](HANDOFF_21.md)
- 기준 문서: [PROJECT_CONTEXT.md](../../PROJECT_CONTEXT.md), [HIGHLIGHTS.md](../HIGHLIGHTS.md), [GIT_AUTOMATION_PLAN.md](../GIT_AUTOMATION_PLAN.md)

## 한 줄 요약

실제 회사처럼 **이슈 → PR → CI → AI 리뷰 → 병합 → 배포**까지 가는 git 자동화 계획을 세우고, 그 첫 단계인 **0단계(커밋할 때 자동 검사 + 커밋 메시지·커밋 단위 규칙)**를 구현·검증·커밋했다. 로더 평가는 계속 보류 중이다.

## 현재 상태

### 코퍼스 (변경 없음)
- 정책 36 / PDF 53 / 2,012쪽

### git (로컬만)
- `5a6a1bb` docs: HANDOFF_21 추가
- `30f567e` chore(config): pre-commit·커밋 규칙 도입
- `1141e92` chore: ruff 서식 일괄 적용 ← HEAD
- 아직 커밋하지 않은 파일
  - `.gitignore`: `.ruff_cache/` 한 줄 추가 → `chore(config): ruff 캐시 폴더 git 제외`
  - `docs/HIGHLIGHTS.md`: 6절 추가 → `docs: HIGHLIGHTS에 개발 프로세스 자동화 추가`
  - `docs/handoff/HANDOFF_22.md`(이 문서) → `docs(handoff): HANDOFF_22 추가`
  - `docs/LOADER_EVAL_PLAN.md`: 보류 중인 초안이라 계속 커밋하지 않는다

### 스크립트
- `scripts/classify_pages.py` 지문(md5): `a238d3cb` → **`74f5def7`**(현재, 커밋됨)
  - ruff 서식 정리와 `zip(..., strict=False)` 추가뿐이다. 분류 판정 로직은 그대로다.
- `scripts/analyze_corpus.py`: 서식 정리, 변수명 `l` → `ln`, `S = lambda` → `def S`, `zip(..., strict=False)`. 동작은 같다.

### 환경
- 가상환경은 **uv**로 만든 `.venv`(Python 3.11.15)다. pip이 없으므로 설치는 `uv pip install -e ".[dev]"`로 한다. README도 uv 기준으로 고쳤다.
- 개발 도구: pytest, pre-commit(4.x), ruff 0.16.9 (`pyproject.toml`의 dev 의존성)
- git hook 설치됨: `.git/hooks/pre-commit`, `.git/hooks/commit-msg`
- 커밋 입력 틀 연결됨: `git config commit.template .gitmessage`
- 윈도우 git의 기본 편집기는 Vim이다. 본문이 짧은 커밋은 `git commit -m "제목" -m "본문"`으로 편집기 없이 한다. (선택) `git config --global core.editor "code --wait"`로 VS Code를 편집기로 쓸 수 있다.
- **원격 도구 제한**: 클로드는 `.pre-commit-config.yaml`을 사용자 PC에 직접 쓸 수 없다. 이번에는 임시 이름(`pre-commit-config.tmp.yaml`)으로 넣고 사용자가 `Move-Item`으로 이름을 바꿨다. 이 파일을 고칠 때도 같은 방법을 쓴다.
- 클로드 권한: `youth_policy_rebuild` 읽기·쓰기(이번 세션 한정). 사용자 PC에서 git 명령은 계속 사용자만 실행한다.

## 이번 세션 작업

### 1. 세션 시작
- HANDOFF_21을 읽고 상태를 요약했다. HANDOFF_21 커밋(`5a6a1bb`)은 `.git` 기록 파일을 읽어 확인했다(PC에서 git 명령은 실행하지 않음).

### 2. git 자동화 계획 수립 (사용자 결정)
- 범위: 이슈 생성 → 브랜치 → lint·test → commit → push → PR → CI → 코드 리뷰 → main 병합 → CD·배포
- 결정
  - GitHub에 **공개 저장소**로 올린다.
  - 코드 리뷰는 **AI 자동 리뷰**로 한다. 혼자 개발해서 GitHub의 "승인 1명 필수"는 쓸 수 없으므로, AI 리뷰 + CI 통과 필수로 대체한다.
  - 배포는 **프로젝트가 끝난 뒤** 결정한다.
- 단계: 0 로컬 검사·커밋 규칙 → 1 GitHub 첫 push(전체 이력 비밀값 검사) → 2 이슈·브랜치 → 3 PR → 4 CI → 5 AI 리뷰·main 보호 → 6 CD(추후)
- 기록: `docs/GIT_AUTOMATION_PLAN.md`

### 3. 0단계 규칙 확정 (사용자 피드백 반영)
- 타입 9개: feat fix refactor exp eval data docs test chore
- 범위 10개: loader chunker embedder retriever reranker generator config app collect handoff. 목록 밖이면 막고, 필요하면 `pyproject.toml`에 먼저 추가하는 커밋을 만든 뒤 쓴다.
- 제목: **평소 20~40자**, 최대 50자. 첫 줄 전체는 최대 72자. 50자와 72자는 첫 줄에만 적용되고, 본문 길이는 제한하지 않는다.
- AI 공동 작성자(`Co-authored-by`)는 **표기하지 않는다**. 기여 구분은 HANDOFF "기여 구분" 절에 적는다.
- ruff는 새 코드 폴더만 검사한다(`data_collection/` 제외). 줄 길이 100자, E501(줄 길이 초과)은 끈다.
- **커밋 단위**: 한 문장으로 설명되는 완결된 작업 하나. 판단 기준 U1~U4(한 문장 / 완결 / 되돌리기 / 성격 분리). 본문은 왜 → 무엇 → 검증 → Refs 순서로 쓴다. 자동 검사 없이 문서로만 둔다.
- 기록: `docs/COMMIT_CONVENTION.md`

### 4. 0단계 구현
- `.pre-commit-config.yaml`: H2 금지 경로 → H3 큰 파일 → H1 비밀값 → H5 문법 → H4 공백·줄 끝 → H6 ruff → H7 메시지. `fail_fast`(실패하면 그 자리에서 멈춤), 메시지 검사는 `verbose`(통과할 때도 경고가 보이게)
- `scripts/hooks/check_secrets.py`: `.env` 실제 값 대조 + 키 패턴. 값은 출력하지 않는다. 오탐이면 줄 끝에 `# pragma: allowlist secret`
- `scripts/hooks/check_commit_msg.py`: 형식 검사, 오류는 한국어로 안내. 41~50자는 경고만 한다.
- `.gitattributes`(LF 통일), `.gitmessage`(입력 틀), `pyproject.toml`(dev 의존성, `[tool.ruff]`, `[tool.commit-convention]`), `README.md`(개발 규칙 절, uv 설치)
- 테스트: `tests/test_check_commit_msg.py`, `tests/test_check_secrets.py`

### 5. 검증
- pytest 70개 통과, 1개 건너뜀(새 검사기 테스트 44개 포함)
- 클라우드의 임시 git 저장소에서 V1~V6 확인: 실제 키 포함, `data/` 강제 추가, 2MB 파일, 잘못된 메시지 5종 차단 / 정상 메시지 통과 / 41~50자 제목은 경고 후 통과
- 시험 중 발견해서 고침: 통과한 검사의 출력이 숨겨져 40자 초과 경고가 보이지 않던 문제 → 메시지 검사에 `verbose: true` 추가
- PC에서 실제로 커밋할 때 1차 관문(파일 검사)과 2차 관문(메시지 검사)이 모두 통과했다(`30f567e`, `1141e92`).
- 아직 PC에서 확인하지 않은 것: V8(CRLF 경고가 사라졌는지). 다음 커밋 때 확인한다.

### 6. 기타
- `docs/HIGHLIGHTS.md`에 6절 "개발 프로세스 자동화 (Git)"를 추가했다(사용자 확인 후).
- `.gitignore`에 `.ruff_cache/`를 추가했다. ruff를 실행하면서 생긴 캐시 폴더인데, 처음 계획에서 빠뜨렸다.

## 다음 작업

1. [ ] 남은 커밋 3개 (사용자): `.gitignore` → HIGHLIGHTS → HANDOFF_22 순서
2. [ ] V8 확인: 커밋할 때 `LF will be replaced by CRLF` 경고가 나오지 않는지
3. [ ] **1단계**: 첫 push 전에 전체 커밋 이력의 비밀값 검사(gitleaks) → GitHub 공개 저장소 생성 → 원격 연결 → push. 상세 계획은 승인을 받고 진행한다.
4. [ ] 2~5단계 상세 규칙을 `GIT_AUTOMATION_PLAN.md`에 추가 (이슈 양식, 브랜치 이름, PR 양식, CI, AI 리뷰)
5. [ ] (보류) 로더 평가 재개 여부는 사용자가 결정한다.

## 기여 구분

- **사용자**: git 자동화 범위 지정(이슈부터 배포까지), 공개 저장소·AI 자동 리뷰·배포 시점 결정, 타입 9개·범위 10개(확장 허용)·제목 20~40자 기준·AI 공동 작성자 표기 안 함 결정, 커밋 단위 원칙 제시("너무 잘게도, 한 번에 몰아서도 아닌 작업 단위"), 설치·커밋 실행, HIGHLIGHTS 문구 확인
- **클로드**: 단계별 계획과 대안 비교, ruff 사전 측정(110건 → E501 제외 25건), 검사기 2종·테스트 44개·설정 파일·규칙 문서 작성, 임시 저장소 시뮬레이션과 경고 숨김 문제 발견·수정, 커밋 단위 기준(U1~U4)과 본문 틀 제안, uv 환경 원인 파악, 커밋 결과 확인

## 새 세션 시작 프롬프트

```markdown
청년정책 RAG 리빌딩을 이어서 진행해.
작업 폴더 youth_policy_rebuild를 연결했어. docs/handoff/에서 번호가 가장 큰 HANDOFF 파일을 먼저 읽어.

로더 평가 설계는 보류 중이니 내가 말하기 전까지 꺼내지 마.
```
