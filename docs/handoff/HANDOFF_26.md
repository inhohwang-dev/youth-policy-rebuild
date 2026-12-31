# HANDOFF_26 — 청년정책 RAG 리빌딩 26차 인수인계

- 작성일: 2026-12-31 (17:01 ~ 18:55)
- 이전 문서: [HANDOFF_25.md](HANDOFF_25.md), Git 자동화 2~5단계 상세는 [HANDOFF_24.md](HANDOFF_24.md)
- 기준 문서: [PROJECT_CONTEXT.md](../../PROJECT_CONTEXT.md), [GIT_AUTOMATION_PLAN.md](../GIT_AUTOMATION_PLAN.md), [CONTRIBUTING.md](../../CONTRIBUTING.md)

## 한 줄 요약

**Git 자동화 0~5단계를 모두 끝냈다.** AI 리뷰가 실패하던 원인(크레딧 부족)을 확정해 인증을 Max 구독 토큰으로 바꾸고, 리뷰가 자기 댓글에 취소되는 버그를 고치고, 리뷰 기준을 RAG 프로젝트에 맞게 개편했다. 다음은 **RAG 베이스라인**이다.

## 현재 상태

### 저장소
- `main` = `e18df8b` (PR #14 병합). 이 문서의 PR을 빼면 열린 PR·이슈 없음
- 원격 브랜치: `main`, `test/6-merge-lock`(임시 진단 파일이 있는 시험용, **사용자가 삭제 필요**)
- 코퍼스: 정책 36 / PDF 53 / 2,012쪽 (변경 없음)

### RAG 코드
- 뼈대만 있다. 부품별 `base.py`(인터페이스), 레지스트리, 설정 검증, 공통 필터는 있고 **실제 구현체는 `none`(reranker·preprocessor)뿐**이다.
- `configs/baseline.yaml`에서 loader·embedder·vectorstore·retriever·generator·query_extractor의 이름이 아직 `null`이다. chunker는 이름만 `null`이고 크기 800·overlap 100이 정해져 있다.
- 이미 정한 것: recursive 청킹과 개조식 기호 경계, 메타데이터 사용/미사용 비교 실험 필수(H9), 검색 기준일 2026-06-30. 근거와 가설 H1~H9는 [HIGHLIGHTS.md](../HIGHLIGHTS.md) 3장에 있다.

## 이번 작업

| PR | 제목 | 내용 |
|---|---|---|
| #13 | fix(config): AI 리뷰 인증을 구독 토큰으로 변경 | WIF → `CLAUDE_CODE_OAUTH_TOKEN` |
| #15 | fix(config): AI 리뷰가 자기 댓글에 취소되는 문제 수정 | `concurrency`를 workflow에서 job으로 이동 |
| #16 | chore(config): AI 리뷰 기준 개편 | 7개 분야, 리뷰 원칙·심각도, 8턴 → 12턴 |
| #14 | docs: Git 자동화 5단계 문서 마무리 | main 보호(M)·병합 설정(Q) 절, `CONTRIBUTING.md`, README, HIGHLIGHTS 6장 |

이슈 #6(5단계)과 #12(AI 리뷰 실패)를 닫았다.

### 1. AI 리뷰 실패 원인 확정
- 오류 문구가 가려져 있었다. GitHub의 `Enable debug logging`으로 재실행해도 이 Action에서는 보이지 않고, `show_full_output: "true"`가 있어야 보인다.
- 시험 브랜치에서 최소 요청만 보내는 진단용 workflow를 돌려 `Credit balance is too low`(billing_error)를 확인했다.
- 원인: Max 월 API 크레딧은 API 직접 호출에만 적용되고, Action이 실행하는 Claude Code에는 적용되지 않는다.

### 2. 구독 토큰 전환
- 첫 시도는 0.05초 만에 실패했고 다시 실행했을 때 성공했다. 첫 실패의 오류 문구는 확인하지 않아 **원인은 확정하지 못했다**(토큰을 복사할 때 줄바꿈이 섞였을 가능성을 추정했다).
- 토큰은 1년짜리다. **2027년 12월 안에 새로 만들어 교체**해야 한다.

### 3. 첫 정상 리뷰 실측 (PR #14, 문서 PR)
- 전체 52초, 3턴, API 요금 환산 약 $0.09(구독 토큰이라 청구되지 않고 Max 한도를 쓴다)

## 이번 세션 결정 사항 (사용자)
- AI 리뷰 인증은 Max 구독 토큰을 쓴다
- AI 리뷰 기준: 사용자가 쓴 9개 분야 초안을 7개로 정리한 안으로 확정. 상한 12턴
- `HIGHLIGHTS.md` 6.4~6.7절 문구 확정
- **HANDOFF 작성 규칙 변경안은 반영하지 않는다.** (클로드가 "새 작업이 있을 때만 작성" 등을 제안했으나 보류)

## 미해결·주의
- **AI 리뷰의 줄 단위 코멘트와 RAG 품질 기준은 아직 써 보지 못했다.** 첫 코드 PR에서 확인하고, 필요하면 12턴·600줄 상한을 조정한다.
- `ai-review.yml`을 고친 PR에서는 `ai-review`가 초록색이어도 실제로는 리뷰를 건너뛴 것이다.
- PR 제목이나 본문을 고치면 CI가 다시 돌아 이전 검사가 "취소됨"으로 보인다. 정상이다.
- `data/`(PDF 53개, 검토 결과)는 git에 없다. **다른 곳에 백업했는지 확인되지 않았다.**
- 세션을 시작할 때 PC 폴더는 `32ae5a6`(HANDOFF_23)에 머물러 있었다. 새 작업 전 `git pull`이 필요하다.

## 다음 작업

1. [ ] (사용자) `test/6-merge-lock` 삭제: https://github.com/inhohwang-dev/youth-policy-rebuild/branches
2. [ ] (사용자) 저장소 About ⚙에서 소개 입력
   - Description: `서울 청년이 지금 신청할 수 있는 정책을 원문 PDF 기준으로 찾아 주는 RAG`
   - Topics: `rag`, `llm`, `retrieval-augmented-generation`, `python`, `pre-commit`, `korean-nlp`
3. [ ] (사용자) PC에서 `git checkout main` → `git pull`, `data/` 백업, `artifacts\repo.bundle` 삭제 확인
4. [ ] **RAG 베이스라인 계획 수립** (다음 세션 첫 작업, 승인 후 진행)
   - HIGHLIGHTS 3장과 `configs/baseline.yaml`을 출발점으로 삼아, 아직 `null`인 부품을 하나씩 정한다.
   - 사용자가 설명을 이해하고 정할 수 있도록 **결정은 한 번에 하나씩**, 쉬운 말로 제시한다.
   - `data/`가 필요하므로 PC에서 실행해야 한다. VS Code의 Claude Code를 쓰는 방법을 클로드가 추천했고, 사용자 결정은 아직이다.
5. [ ] (보류) 로더 평가 설계는 사용자가 다시 꺼내기 전까지 진행하지 않는다. 베이스라인에는 로더가 하나 필요하므로, 평가 없이 임시로 정할지는 사용자에게 묻는다.

## 환경 제약 (클라우드 세션)
- 안 되는 것: 원격 브랜치 삭제, 저장소 설정 변경, Actions Secrets 조회
- 되는 것: 브랜치 push, REST로 PR·이슈 생성·수정·닫기, 설정·Actions 로그 읽기

## 기여 구분
- **사용자**: AI 리뷰 인증 방식 결정, 구독 토큰 생성·등록, 리뷰 기준 9개 분야 초안 작성, 모든 계획 승인, PR 검수·병합, HIGHLIGHTS 문구 확정
- **클로드**: 실패 원인 진단, 인증·취소 버그 수정, 리뷰 기준 초안 평가·정리, 문서 작성, 브랜치·커밋·PR·이슈 작성, 실행 결과 확인
- 클로드의 잘못: `Enable debug logging`으로 오류 문구를 볼 수 있다고 확인 없이 안내해 사용자가 불필요하게 재실행했다.

## 새 세션 시작 프롬프트

```markdown
청년정책 RAG 리빌딩을 이어서 진행해.
GitHub 저장소 inhohwang-dev/youth-policy-rebuild(공개)를 연결하고 docs/handoff/에서 번호가 가장 큰 HANDOFF 파일과 docs/HIGHLIGHTS.md 3장을 먼저 읽어.
Git 자동화는 끝났어. 이제 RAG 베이스라인 계획을 세우자. 결정할 것은 한 번에 하나씩, 쉽게 설명해 줘.

로더 평가 설계는 보류 중이니 내가 말하기 전까지 꺼내지 마.
```
