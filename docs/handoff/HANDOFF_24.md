# HANDOFF_24 — 청년정책 RAG 리빌딩 24차 인수인계

- 작성일: 2026-12-20 (17:28 ~ 19:31)
- 이전 문서: [HANDOFF_23.md](HANDOFF_23.md)
- 기준 문서: [PROJECT_CONTEXT.md](../../PROJECT_CONTEXT.md), [GIT_AUTOMATION_PLAN.md](../GIT_AUTOMATION_PLAN.md), [COMMIT_CONVENTION.md](../COMMIT_CONVENTION.md)
- 추적 이슈: [#6 Git 자동화 5단계](https://github.com/inhohwang-dev/youth-policy-rebuild/issues/6) (열림)

## 한 줄 요약

방법 C(클로드가 클라우드에서 브랜치·커밋·PR, 사용자가 검수·병합)로 Git 자동화 **2~5단계를 거의 끝냈다**. 이슈 양식·PR 양식·CI 4종·CI 시간 최적화·이슈 번호 꼬리말·AI 리뷰 workflow·main 보호·Squash 전용 설정까지 적용했고, 시험 PR로 **병합 잠금이 동작함**을 확인했다. **남은 문제: AI 리뷰가 Claude 호출 단계에서 실패**(원인 추정: Max 월 API 크레딧이 Claude Code 사용에 적용되지 않음).

## 현재 상태

### 코퍼스 (변경 없음)
- 정책 36 / PDF 53 / 2,012쪽

### git
- `main` = `07b04df` (PR #8 병합). 이번 세션 PR #1~#8 병합, #9(시험용) 닫음
- **main 보호 적용됨** → PC에서도 `git push`로 main에 직접 올릴 수 없다. 모든 변경은 브랜치 → PR → CI 통과 → Squash 병합
- 남은 원격 브랜치: `main`, `test/6-merge-lock`(시험 PR #9용, **사용자가 삭제 필요**)
- PC 로컬 `main`은 뒤처져 있다 → 새 작업 전 `git checkout main` → `git pull`

| PR | 제목 | 내용 |
|---|---|---|
| #1 | docs: GIT_AUTOMATION_PLAN에 1단계 완료 반영 | 방법 C 시험 (Merge commit으로 병합됨) |
| #2 | chore(config): 이슈 양식·브랜치 규칙 추가 | 2단계: 이슈 양식 3종(기능·버그·실험), 라벨 10개, 브랜치 이름 B1 |
| #3 | chore(config): PR 양식·제목 규칙 추가 | 3단계: PR 양식, PR 제목 = 커밋 규칙, `Closes #N` |
| #4 | chore(config): CI 검사 4종 추가 | 4단계: lint·test·pr-title·secrets |
| #5 | chore(config): CI 소요 시간 최적화 | S1~S6: 무거운 테스트 표시·제외, 바뀐 파일만 lint, 문서 PR은 테스트 건너뜀 |
| #7 | chore(config): 이슈 번호 꼬리말 규칙 추가 | C6: 번호 브랜치면 `Refs: #N` 필수(hook), PR 본문 `Closes/Refs #N` 필수(CI) |
| #8 | chore(config): AI 자동 리뷰 추가 | A1~A10, WIF 인증 |
| #9 | 수정함 (시험용, 닫음) | 병합 잠금 확인 |

### CI 소요 시간 (실측)
- 도입 시점(PR #4): lint 20초 · test 12초 · pr-title 8초 · secrets 4초 → 동시 실행 약 30초
- 최근(PR #7): lint 9초 · test 13초 · pr-title 12초 · secrets 8초 → 약 15초. 목표 2분 이내

### GitHub 설정 (사용자가 화면에서 적용, 클로드가 API로 읽어 확인)
| 항목 | 값 |
|---|---|
| 병합 방식 | Squash만 (Merge commit·Rebase 끔) |
| Squash 커밋 | 제목 = **PR 제목**, 본문 = 커밋 메시지들 ("Pull request title and commit details") |
| 브랜치 자동 삭제 | 켜짐 |
| Ruleset `main-protection` | Active, 기본 브랜치 대상. 삭제 금지·강제 push 금지·PR 필수(승인 0, Squash만)·필수 검사 `lint` `test` `pr-title` `secrets`·최신화 강제 끔 |
| 우회로 (M3 변경) | **Repository admin, "For pull requests only"** — PR에서만 규칙 무시 병합 가능, 직접 push는 불가 (사용자 결정, 원래 "예외 없음"에서 변경) |
| AI 리뷰 | 병합 조건 아님(A5) |

### AI 리뷰 상태 — ⚠️ 미해결
- 인증: **Workload Identity Federation** (저장된 키 없음). 콘솔 규칙 `github-ai-review` — 소유자 `inhohwang-dev`(숫자 ID 114664820), 저장소 `youth-policy-rebuild`, 워크스페이스 1개, 서비스 계정 `github-ai-review`. ID들은 `ai-review.yml`에 있음
- Claude GitHub 앱: 설치됨 (PR #9 로그에서 앱 토큰 발급 성공으로 확인)
- 확인된 것: 콘솔 테스트 workflow(Claude API 직접 호출)는 **성공**. PR #8에서는 "workflow 파일이 main과 같아야 함" 보안 장치로 정상적으로 건너뜀
- **실패(PR #9)**: OIDC → 앱 토큰 → 권한 확인 → Claude Code 설치까지 성공, **Claude 호출이 0.5초 만에 `is_error: true`** (토큰 0, 비용 $0). 오류 본문은 보안상 로그에서 가려짐
- **원인 추정(미확정)**: 공식 문서상 Max 월 API 크레딧은 **Claude Code에 적용되지 않는다**. 콘솔 테스트는 API 직접 호출이라 성공했고, Action은 내부에서 Claude Code를 실행해서 실패한 것으로 본다
  - 근거: https://platform.claude.com/docs/about-claude/api-credits-for-subscribers

## 이번 세션 결정 사항 (사용자)

- 모든 CI·CD·커밋 규칙은 사용자가 검수·승인한다
- 소요 시간 최적화를 계획의 고려 사항에 포함 (이전 팀 프로젝트에서 리뷰·lint·pytest가 길어져 불편했던 경험)
- 이슈는 꼭 필요한 경우만 (I3). 단, 여러 PR에 걸치거나 결정 근거가 남는 작업은 이슈로 묶는다 → 5단계를 이슈 #6으로 묶음
- 이슈가 있으면 커밋 꼬리말에 이슈 번호 (C6)
- AI 리뷰: Claude 공식 Action, Sonnet 계열, 처음 열 때만 + `@claude` 재요청, 병합 조건 아님
- AI 리뷰 토큰 상한(A4): 최대 8턴 · 도구 3종 제한 · 바뀐 줄 600줄 초과 시 자동 리뷰 생략 · 5분
- 인증은 API 키 대신 WIF (콘솔 안내를 따라 "CI 파이프라인" 선택)
- main 보호: 처음엔 "관리자도 예외 없음" → **PR 병합에 한해 관리자 우회 허용**으로 변경
- CD(배포)는 프로젝트 종료 후 결정 (기존 결정 유지)

## 환경 제약 (이번 세션에서 확인)

- 클라우드 세션에서 **안 되는 것**: 원격 브랜치 삭제, 저장소 설정 변경(병합 설정·Ruleset), `gh pr create`(GraphQL 차단), Actions Secrets 조회
- **되는 것**: 브랜치 push, REST로 PR 생성·닫기, 이슈 생성·수정, 라벨 생성, 설정·Ruleset·Actions 로그 **읽기**
- 그래서 설정 변경과 브랜치 삭제는 사용자가 GitHub 화면에서 한다

## 다음 작업

1. [ ] (사용자) `test/6-merge-lock` 브랜치 삭제: https://github.com/inhohwang-dev/youth-policy-rebuild/branches → All
2. [ ] (사용자) 콘솔 **Logs**에서 19:29 전후 `github-ai-review` 서비스 계정 요청의 오류 메시지 확인 → 크레딧 문제인지 확정
3. [ ] (사용자 결정) AI 리뷰 수정 방식
   | 안 | 방법 | 장점 | 단점 |
   |---|---|---|---|
   | 가 (클로드 추천) | Max 구독 토큰(`claude setup-token` → Secrets `CLAUDE_CODE_OAUTH_TOKEN`) | 추가 비용 없음, 설정 몇 줄 | Secrets에 토큰 1개 저장, Max 사용 한도 공유 |
   | 나 | 콘솔에 크레딧 소액 충전 | WIF 유지 | 리뷰마다 비용 |
   | 다 | Claude API 직접 호출 리뷰 스크립트 | WIF·크레딧 유지 | 직접 구현·관리 |
4. [ ] 수정 PR (`chore/6-ai-review-auth`, `Refs: #6`) → **AI 리뷰 첫 실제 실행** → 소요 시간·사용량 보고, 600줄·8턴 조정 여부 검토
5. [ ] 마지막 PR (`Closes #6`): `GIT_AUTOMATION_PLAN.md`에 5단계 M·G 절 추가(**M3 우회로 변경 반영**, 화면 설정값 기록), `CONTRIBUTING.md`(작업 흐름 한 장), HIGHLIGHTS 문구(**사용자 승인 후**)
6. [ ] README "현재 상태" 표 갱신 (2026-12-13 기준으로 멈춰 있음)
7. [ ] (HANDOFF_23에서 남은 것) 저장소 Description·Topics 입력, `artifacts\repo.bundle` 삭제 확인
8. [ ] (보류) 로더 평가 재개 여부는 사용자가 결정

### PC에서 작업을 올리는 방법 (main 보호 이후)
```
git checkout main
git pull
git switch -c docs/handoff-25        # 이슈가 있으면 docs/6-handoff-25 처럼 번호 포함
git add <파일>
git commit                            # 번호 브랜치면 꼬리말에 Refs: #번호
git push -u origin docs/handoff-25
```
→ GitHub 화면의 "Compare & pull request"로 PR 생성 → CI 통과 확인 → Squash and merge

## 기여 구분

- **사용자**: 모든 규칙 검수·승인, 소요 시간 최적화 요구, 이슈 꼬리말 규칙 요구, 이슈 누락 지적, AI 리뷰 상한(10분 → 토큰 상한) 문제 제기, Max 크레딧 활용 제안, 콘솔 WIF 설정, GitHub 병합 설정·Ruleset 적용, 우회로(B) 결정, 브랜치 정리, PR 검수·병합
- **클로드**: 2~5단계 계획·규칙 초안, workflow·검사기·테스트·문서 작성, 브랜치·커밋·PR 생성, CI 실측, 설정 API 읽기 검증, 시험 PR로 잠금 검증, AI 리뷰 실패 로그 분석, 이 문서 작성
- 클로드의 잘못: 3·4단계를 단계별 승인 없이 이어서 진행함, I3 예외(여러 PR에 걸친 작업)를 적용하지 않아 PR #2~#5를 이슈 없이 진행함, Max 요금제 API 크레딧을 처음에 몰랐음, 설정 위치 안내가 부정확했음

## 새 세션 시작 프롬프트

```markdown
청년정책 RAG 리빌딩을 이어서 진행해.
GitHub 저장소 inhohwang-dev/youth-policy-rebuild(공개)를 연결하고 docs/handoff/에서 번호가 가장 큰 HANDOFF 파일을 먼저 읽어.
방법 C(클라우드에서 브랜치·커밋·PR, 나는 검수·병합)로 진행하고, 모든 규칙은 내가 검수·승인할 거야.
지금은 이슈 #6(Git 자동화 5단계)의 AI 리뷰 인증 문제부터 이어서 하자.

로더 평가 설계는 보류 중이니 내가 말하기 전까지 꺼내지 마.
```
