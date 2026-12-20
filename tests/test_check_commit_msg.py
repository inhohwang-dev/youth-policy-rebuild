"""H7 커밋 메시지 검사기 테스트 — 규칙: docs/COMMIT_CONVENTION.md"""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "hooks"))

from check_commit_msg import clean_message, load_rules, main, validate  # noqa: E402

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
