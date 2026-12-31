# 작업 흐름

`main`은 보호되어 있어 모든 변경은 PR로만 들어간다. 규칙의 근거와 설정값은 [GIT_AUTOMATION_PLAN.md](docs/GIT_AUTOMATION_PLAN.md)에 있다.

```
이슈(필요할 때) → 브랜치 → 커밋 → push → PR → CI·AI 리뷰 → 검수 → Squash 병합
```

## 처음 한 번

```powershell
pip install -e .[dev]
pre-commit install --hook-type pre-commit --hook-type commit-msg
git config commit.template .gitmessage
```

## 1. 이슈

- `feat`·`fix`·`exp`·`eval`·`data` 작업은 이슈를 만든다. 작은 `docs`·`chore`·`test`·`refactor`는 PR만 만든다.
- 실험은 **실행하기 전에** 가설과 판정 기준을 이슈에 적는다.

## 2. 브랜치

이름은 `타입/이슈번호-설명`이다. 이슈가 없으면 번호를 뺀다.

```powershell
git checkout main
git pull
git switch -c feat/12-recursive-chunker
```

## 3. 커밋

```
feat(chunker): recursive 청커 추가

Refs: #12
```

- 단위는 "한 문장으로 설명되는 완결된 작업 하나"다. 형식과 타입·범위 목록은 [COMMIT_CONVENTION.md](docs/COMMIT_CONVENTION.md)에 있다.
- 번호가 있는 브랜치는 `Refs: #번호`가 없으면 커밋이 막힌다.
- 커밋할 때 비밀값·금지 경로·큰 파일·ruff·메시지 형식을 자동으로 검사한다. 공백처럼 자동으로 고쳐진 경우에는 다시 `git add` 후 커밋한다.

## 4. PR

```powershell
git push -u origin feat/12-recursive-chunker
```

- PR 제목은 커밋 메시지 형식으로 쓴다. 병합하면 이 제목이 main의 커밋 제목이 된다.
- 본문에 `Closes #12`(병합하면 이슈 닫기) 또는 `Refs #12`(이어지는 작업)를 적는다.

| 자동 검사 | 내용 | 병합 조건 |
|---|---|---|
| `lint` | 커밋 전 검사를 바뀐 파일에 다시 실행 | 필수 |
| `test` | pytest (무거운 테스트 제외, 문서 PR은 생략) | 필수 |
| `pr-title` | PR 제목 형식, 이슈 연결 | 필수 |
| `secrets` | PR 커밋 전체에서 비밀값 검색 | 필수 |
| `ai-review` | 바뀐 코드 리뷰. PR에 `@claude` 댓글로 다시 요청 | 참고 |

## 5. 병합

- 변경 내용을 직접 읽고 **Squash and merge**를 누른다. 작업 브랜치는 자동으로 삭제된다.
- 검사가 실패하면 같은 브랜치에서 고쳐 다시 push한다.
- 관리자 우회 병합은 정말 급할 때만 쓴다.

## 데이터

`data/`는 git에 올리지 않는다. 데이터가 필요한 실험은 PC에서 실행하고 결과와 분석만 커밋한다.
