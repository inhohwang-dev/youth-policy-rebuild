"""H7 커밋 메시지 검사기 테스트 — 규칙: docs/COMMIT_CONVENTION.md"""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "hooks"))

import check_commit_msg  # noqa: E402
from check_commit_msg import (  # noqa: E402
    check_pr_link,
    clean_message,
    issue_from_branch,
    load_rules,
    main,
    validate,
)


@pytest.fixture(autouse=True)
def _브랜치_없음(monkeypatch):
    # 테스트가 어느 브랜치에서 돌든 결과가 같도록, 기본은 '번호 없는 브랜치'로 고정한다
    monkeypatch.setattr(check_commit_msg, "current_branch", lambda: None)


RULES = load_rules(ROOT / "pyproject.toml")


@pytest.mark.parametrize(
    "msg",
    [
        "docs(handoff): HANDOFF_22 추가",
        "feat(loader): pymupdf 로더 구현",
        "fix(retriever): 연도 필터 누락 수정",
        "exp(chunker): 청크 크기 3종 비교 실험",
        "chore(config): pre-commit 도입",
        "eval: 평가셋 시범 30문항 추가",
        "data(collect): 코퍼스 기준 문서 갱신",
        "refactor: 레지스트리 함수 분리",
        "test: 필터 변환 테스트 추가",
        "docs: HANDOFF_17~20 추가, HIGHLIGHTS 갱신",
        "feat: 코퍼스 측정·쪽 자동 분류 스크립트 추가",
        "feat(loader): pymupdf 로더 구현\n\n쪽 번호를 메타데이터에 보존.\n\nRefs: HANDOFF_22",
        "Merge branch 'feat/12-loader'",
        'Revert "feat(loader): pymupdf 로더 구현"',
        "fixup! feat(loader): pymupdf 로더 구현",
        "feat(app): 화면 추가\n\n# 주석 줄은 무시된다\n",
    ],
)
def test_통과하는_메시지(msg):
    res = validate(msg, RULES)
    assert res.ok, res.errors


@pytest.mark.parametrize(
    ("msg", "hint"),
    [
        ("수정함", "콜론"),
        ("fixx: 수정", "허용된 타입"),
        ("Feat: 기능 추가", "소문자"),
        ("feat(abc): 추가", "허용된 범위"),
        ("feat(): 추가", "비어"),
        ("feat:추가", "공백"),
        ("feat:  추가", "공백"),
        ("feat: ", "비어"),
        ("docs: 문서 추가.", "마침표"),
        ("docs: 문서 추가。", "마침표"),
        ("docs: " + "가" * 51, "최대 50자"),
        ("feat(generator): " + "가" * 50 + " 그리고 덧붙임", "최대"),
        ("feat: 기능 추가\n본문이 바로 붙음", "빈 줄"),
        ("", "비어"),
        ("# 주석만 있음\n", "비어"),
    ],
)
def test_막히는_메시지(msg, hint):
    res = validate(msg, RULES)
    assert not res.ok
    assert any(hint in e for e in res.errors), res.errors


def test_40자_초과는_경고만():
    res = validate("docs: " + "가" * 45, RULES)
    assert res.ok
    assert res.warnings and "권장" in res.warnings[0]


def test_40자_이하는_경고_없음():
    res = validate("docs: " + "가" * 40, RULES)
    assert res.ok and not res.warnings


def test_헤더_72자_초과():
    # 제목 50자 이하라도 타입+범위를 더해 72자를 넘으면 막힌다
    rules = load_rules(ROOT / "pyproject.toml")
    rules.scopes = [*rules.scopes, "x" * 20]
    res = validate(f"refactor({'x' * 20}): " + "가" * 45, rules)
    assert any("첫 줄 전체" in e for e in res.errors)


def test_가위선_아래는_무시():
    msg = "docs: 문서 추가\n# ------------------------ >8 ------------------------\ndiff --git a b"
    assert clean_message(msg) == ["docs: 문서 추가"]
    assert validate(msg, RULES).ok


def test_목록은_pyproject_한곳에서():
    assert len(RULES.types) == 9
    assert len(RULES.scopes) == 10
    assert (RULES.subject_max, RULES.subject_recommended, RULES.header_max) == (50, 40, 72)


def test_main_반환값(tmp_path, capsys):
    good = tmp_path / "good"
    good.write_text("docs(handoff): HANDOFF_22 추가\n", encoding="utf-8")
    bad = tmp_path / "bad"
    bad.write_text("fixx: 수정\n", encoding="utf-8")
    assert main([str(good)]) == 0
    assert main([str(bad)]) == 1
    assert "허용된 타입" in capsys.readouterr().out


def test_PR_제목_검사(capsys):
    assert main(["--title", "chore(config): CI 추가"]) == 0
    assert main(["--title", "수정함"]) == 1
    assert "PR 제목" in capsys.readouterr().out


def test_사용법_오류():
    assert main([]) == 2
    assert main(["--title"]) == 2
    assert main(["--unknown"]) == 2


# ── C6 이슈 번호 꼬리말 ──────────────────────────────────────────


@pytest.mark.parametrize(
    ("branch", "num"),
    [
        ("feat/12-pymupdf-loader", 12),
        ("chore/6-issue-footer-rule", 6),
        ("docs/git-plan-stage1", None),
        ("main", None),
        (None, None),
        ("feat/v2-loader", None),
    ],
)
def test_브랜치에서_이슈번호(branch, num):
    assert issue_from_branch(branch) == num


@pytest.mark.parametrize(
    "msg",
    [
        "feat(loader): pymupdf 로더 추가\n\nRefs: #12\n",
        "feat(loader): pymupdf 로더 추가\n\n본문\n\nRefs: #12, HANDOFF_24\n",
        "feat(loader): pymupdf 로더 추가\n\nCloses #12\n",
        "Merge branch 'main' into feat/12-pymupdf-loader\n",
    ],
)
def test_이슈_꼬리말_통과(msg):
    assert validate(msg, RULES, issue=12).ok


@pytest.mark.parametrize(
    "msg",
    [
        "feat(loader): pymupdf 로더 추가\n",
        "feat(loader): pymupdf 로더 추가\n\nRefs: HANDOFF_24\n",
        "feat(loader): pymupdf 로더 추가\n\nRefs: #120\n",  # 다른 번호
        "feat(loader): #12 로더 추가\n",  # 제목의 번호는 꼬리말이 아님
    ],
)
def test_이슈_꼬리말_없으면_막힘(msg):
    res = validate(msg, RULES, issue=12)
    assert not res.ok
    assert any("Refs: #12" in e for e in res.errors)


def test_번호없는_브랜치는_꼬리말_검사안함():
    assert validate("docs: 오타 수정\n", RULES, issue=None).ok


def test_main은_브랜치번호로_검사(tmp_path, monkeypatch):
    monkeypatch.setattr(check_commit_msg, "current_branch", lambda: "feat/12-x")
    no_ref = tmp_path / "a"
    no_ref.write_text("feat: 추가\n", encoding="utf-8")
    with_ref = tmp_path / "b"
    with_ref.write_text("feat: 추가\n\nRefs: #12\n", encoding="utf-8")
    assert main([str(no_ref)]) == 1
    assert main([str(with_ref)]) == 0


def test_PR_제목에는_꼬리말_검사안함(monkeypatch):
    monkeypatch.setattr(check_commit_msg, "current_branch", lambda: "feat/12-x")
    assert main(["--title", "feat: 추가"]) == 0


@pytest.mark.parametrize(
    ("branch", "body", "ok"),
    [
        ("feat/12-x", "본문\n\nCloses #12\n", True),
        ("feat/12-x", "Refs #12", True),
        ("feat/12-x", "closes #12", True),
        ("feat/12-x", "본문만 있음", False),
        ("feat/12-x", "Closes #\n", False),  # 양식의 빈 칸 그대로
        ("feat/12-x", "Closes #120", False),
        ("docs/no-issue", "본문만 있음", True),
        ("feat/12-x", "", False),
    ],
)
def test_PR_본문_이슈연결(branch, body, ok):
    assert (check_pr_link(branch, body) is None) == ok


def test_main_pr_link(monkeypatch):
    monkeypatch.setenv("PR_BODY", "Closes #12")
    assert main(["--pr-link", "feat/12-x"]) == 0
    monkeypatch.setenv("PR_BODY", "없음")
    assert main(["--pr-link", "feat/12-x"]) == 1
