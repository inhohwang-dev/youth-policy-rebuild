# HANDOFF_25 — 청년정책 RAG 리빌딩 25차 인수인계

- 작성일: 2026-12-31
- 이전 문서: [HANDOFF_24.md](HANDOFF_24.md) — Git 자동화 2~5단계 상세(PR #1~#10, 결정 사항, AI 리뷰 실패 분석)는 24를 본다
- 추적 이슈: [#6 Git 자동화 5단계](https://github.com/inhohwang-dev/youth-policy-rebuild/issues/6) (열림)

## 한 줄 요약

HANDOFF_24 이후 **새 작업은 없다.** PR #10(HANDOFF_24)이 병합되면서 **병합 후 브랜치 자동 삭제(G4)가 실제로 동작함**을 확인했다. 남은 일은 그대로 **AI 리뷰 인증 수정**과 **이슈 #6 마무리 PR**이다.

## HANDOFF_24 이후 바뀐 점

| 항목 | 내용 |
|---|---|
| PR #10 병합 | `f251ee3 docs(handoff): HANDOFF_24 추가 (#10)` — Squash, 제목 = PR 제목 |
| main CI | lint·test·secrets 통과, pr-title은 PR 전용이라 건너뜀(정상) |
| G4 자동 삭제 | `docs/6-handoff-24` 브랜치가 병합과 함께 삭제됨 — 처음 확인 |
| 진행 상황 정리 | 사용자 요청으로 전체 진행 상황을 도표로 설명 (아래 "현재 상태" 표와 같음) |

## 현재 상태 (2026-12-31 확인)

### 저장소
- `main` = `f251ee3`. 열린 PR 없음
- 원격 브랜치: `main`, `test/6-merge-lock` ← **아직 남아 있음** (시험 PR #9용, 사용자가 삭제 필요)
- 코퍼스: 정책 36 / PDF 53 / 2,012쪽 (변경 없음)

### Git 자동화 진행

| 단계 | 내용 | 상태 |
|---|---|---|
| 0 | 로컬 검사(pre-commit), 커밋 메시지 규칙 | ✅ |
| 1 | 공개 저장소, 이력 비밀값 검사 | ✅ |
| 2 | 이슈 양식·라벨·브랜치 규칙, 이슈 번호 꼬리말(C6) | ✅ |
| 3 | PR 양식, PR 제목 검사, `Closes #N` | ✅ |
| 4 | CI 4종(lint·test·pr-title·secrets) + 시간 최적화(S1~S6), 전체 약 15초 | ✅ |
| 5 | main 보호·Squash 설정 ✅ / **AI 리뷰 ⚠️ 실패** / 규칙 문서 마무리 ⬜ | 🔄 |
| 6 | CD(배포) | ⏸ 프로젝트 종료 후 결정 |

### 동작 확인된 것
- 이슈 번호 빠진 커밋 차단 (PR #7 작업 중 실제 차단)
- 검사 실패 시 병합 잠금 (시험 PR #9: `blocked`)
- 문서만 PR은 test·AI 리뷰 건너뜀 (PR #10)
- 병합 후 브랜치 자동 삭제 (PR #10)

### GitHub 설정 (사용자가 화면에서 적용, API로 읽어 확인)
- Squash만 허용, Squash 제목 = PR 제목 / 본문 = 커밋 메시지, 브랜치 자동 삭제
- Ruleset `main-protection`: 삭제·강제 push 금지, PR 필수(승인 0, Squash만), 필수 검사 4개, 최신화 강제 끔
- 우회로: Repository admin, **PR에서만**(직접 push 불가) — 원래 "예외 없음"에서 사용자가 변경
- AI 리뷰는 병합 조건 아님

### AI 리뷰 — ⚠️ 미해결 (HANDOFF_24와 같음)
- 인증: Workload Identity Federation(저장된 키 없음), Claude GitHub 앱 설치됨
- PR #9에서 OIDC → 앱 토큰 → Claude Code 설치까지 성공, **Claude 호출이 0.5초 만에 오류**(토큰 0, 비용 $0)
- 원인 추정(미확정): Max 월 API 크레딧은 **Claude Code에 적용되지 않음**(공식 문서). 콘솔 테스트(API 직접 호출)는 성공했음
  - https://platform.claude.com/docs/about-claude/api-credits-for-subscribers

## 다음 작업

1. [ ] (사용자) `test/6-merge-lock` 브랜치 삭제 — https://github.com/inhohwang-dev/youth-policy-rebuild/branches → All
2. [ ] (사용자) 콘솔 **Logs**에서 2026-12-20 19:29 전후 `github-ai-review` 서비스 계정 요청의 오류 메시지 확인 → 크레딧 문제인지 확정
3. [ ] (사용자 결정) AI 리뷰 수정 방식
   | 안 | 방법 | 장점 | 단점 |
   |---|---|---|---|
   | 가 (클로드 추천) | Max 구독 토큰(`claude setup-token` → Secrets `CLAUDE_CODE_OAUTH_TOKEN`) | 추가 비용 없음, 설정 몇 줄 | Secrets에 토큰 1개, Max 사용 한도 공유 |
   | 나 | 콘솔에 크레딧 소액 충전 | WIF 유지 | 리뷰마다 비용 |
   | 다 | Claude API 직접 호출 리뷰 스크립트 | WIF·크레딧 유지 | 직접 구현·관리 |
4. [ ] 수정 PR (`chore/6-ai-review-auth`, 꼬리말 `Refs: #6`) → AI 리뷰 첫 실제 실행 → 소요 시간·사용량 보고, 600줄·8턴 조정 검토
5. [ ] 이슈 #6 마무리 PR (`Closes #6`): `GIT_AUTOMATION_PLAN.md`에 5단계 M·G 절(우회로 변경 반영, 화면 설정값), `CONTRIBUTING.md`, HIGHLIGHTS 문구(**사용자 승인 후**)
6. [ ] README "현재 상태" 표 갱신(2026-12-13 기준), 저장소 Description·Topics, `artifacts\repo.bundle` 삭제 확인
7. [ ] Git 자동화가 끝나면 RAG 본작업(베이스라인)으로 복귀. 로더 평가 설계는 **사용자가 다시 꺼내기 전까지 보류**

### PC에서 작업을 올리는 방법 (main 보호 이후)
```
git checkout main
git pull
git switch -c docs/6-handoff-26      # 이슈가 있으면 번호 포함, 없으면 docs/handoff-26
git add <파일>
git commit                            # 번호 브랜치면 꼬리말에 Refs: #번호
git push -u origin docs/6-handoff-26
```
→ GitHub 화면 "Compare & pull request" → CI 통과 확인 → Squash and merge

## 환경 제약 (클라우드 세션)
- 안 되는 것: 원격 브랜치 삭제, 저장소 설정 변경(병합 설정·Ruleset), `gh pr create`(GraphQL 차단)
- 되는 것: 브랜치 push, REST로 PR 생성·닫기, 이슈 생성·수정, 설정·Ruleset·Actions 로그 읽기

## 기여 구분 (HANDOFF_24 이후)
- 사용자: PR #10 검수·병합, 진행 상황 설명 요청
- 클로드: 병합 결과·자동 삭제 확인, 진행 상황 도표 정리, 이 문서 작성

## 새 세션 시작 프롬프트

```markdown
청년정책 RAG 리빌딩을 이어서 진행해.
GitHub 저장소 inhohwang-dev/youth-policy-rebuild(공개)를 연결하고 docs/handoff/에서 번호가 가장 큰 HANDOFF 파일을 먼저 읽어.
방법 C(클라우드에서 브랜치·커밋·PR, 나는 검수·병합)로 진행하고, 모든 규칙은 내가 검수·승인할 거야.
지금은 이슈 #6(Git 자동화 5단계)의 AI 리뷰 인증 문제부터 이어서 하자.

로더 평가 설계는 보류 중이니 내가 말하기 전까지 꺼내지 마.
```
