"""H7 커밋 메시지 형식 검사 (commit-msg 훅).

규칙: docs/COMMIT_CONVENTION.md
타입·범위 목록과 길이 기준은 pyproject.toml의 [tool.commit-convention] 한 곳에서 읽는다.

사용: python scripts/hooks/check_commit_msg.py <커밋 메시지 파일>
      python scripts/hooks/check_commit_msg.py --title "<PR 제목>"   (CI의 pr-title 검사)
      PR_BODY="<본문>" python scripts/hooks/check_commit_msg.py --pr-link <브랜치>   (CI, C6-3)
반환: 0 = 통과(경고 포함), 1 = 형식 오류
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib

ROOT = Path(__file__).resolve().parents[2]

# git이 직접 만드는 메시지는 검사하지 않는다 (C8)
AUTO_MESSAGE = re.compile(r'^(Merge |Revert "|fixup! |squash! |amend! )')
HEADER = re.compile(r"^(?P<type>[^\s(:]+)(\((?P<scope>[^)]*)\))?(?P<colon>:)?(?P<rest>.*)$")
SCISSORS = "# ------------------------ >8 ------------------------"
# 이슈 번호가 있는 브랜치: <타입>/<번호>-<설명> (GIT_AUTOMATION_PLAN B1)
ISSUE_BRANCH = re.compile(r"^[a-z]+/(?P<num>\d+)-")


@dataclass
class Rules:
    types: list[str]
    scopes: list[str]
    subject_max: int = 50
    subject_recommended: int = 40
    header_max: int = 72


@dataclass
class Result:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


def load_rules(pyproject: Path = ROOT / "pyproject.toml") -> Rules:
    with pyproject.open("rb") as f:
        conf = tomllib.load(f)["tool"]["commit-convention"]
    return Rules(**conf)


def clean_message(raw: str) -> list[str]:
    """주석(#) 줄과 가위선 아래(git commit -v)를 지우고, 끝의 빈 줄을 정리한다."""
    lines = []
    for line in raw.splitlines():
        if line.startswith(SCISSORS):
            break
        if line.startswith("#"):
            continue
        lines.append(line.rstrip())
    while lines and not lines[0]:
        lines.pop(0)
    while lines and not lines[-1]:
        lines.pop()
    return lines


def issue_from_branch(branch: str | None) -> int | None:
    """브랜치 이름에서 이슈 번호를 꺼낸다. 번호가 없으면 None (C6-2)."""
    if not branch:
        return None
    m = ISSUE_BRANCH.match(branch)
    return int(m.group("num")) if m else None


def current_branch() -> str | None:
    """지금 브랜치 이름. 리베이스 중처럼 브랜치가 없으면 None (C6-4)."""
    try:
        out = subprocess.run(
            ["git", "symbolic-ref", "--short", "-q", "HEAD"],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError:
        return None
    return out.stdout.strip() or None


def has_issue_ref(text: str, issue: int, keywords: str) -> bool:
    pattern = rf"^\s*(?:{keywords}):?\s.*#{issue}\b"
    return re.search(pattern, text, re.IGNORECASE | re.MULTILINE) is not None


def check_pr_link(branch: str | None, body: str) -> str | None:
    """번호 브랜치의 PR 본문에 Closes/Refs #번호가 있는지 (C6-3). 문제가 있으면 오류 문장."""
    issue = issue_from_branch(branch)
    if issue is None or has_issue_ref(body or "", issue, "closes|fixes|resolves|refs"):
        return None
    return f"브랜치가 이슈 #{issue} 작업인데 PR 본문에 'Closes #{issue}' 또는 'Refs #{issue}'가 없습니다."


def validate(raw: str, rules: Rules, issue: int | None = None) -> Result:
    res = Result()
    lines = clean_message(raw)
    if not lines:
        res.errors.append("커밋 메시지가 비어 있습니다.")
        return res

    header = lines[0]
    if AUTO_MESSAGE.match(header):
        return res

    m = HEADER.match(header)
    if not m or not m.group("colon"):
        res.errors.append("형식이 '<타입>(<범위>): <제목>'이 아닙니다. 콜론(:)이 없습니다.")
        return res

    ctype, scope, rest = m.group("type"), m.group("scope"), m.group("rest")

    if ctype != ctype.lower():
        res.errors.append(f"타입 '{ctype}'은(는) 영어 소문자로 써야 합니다.")
    elif ctype not in rules.types:
        res.errors.append(f"'{ctype}'은(는) 허용된 타입이 아닙니다.")
    if res.errors:
        res.errors.append("허용 타입: " + " ".join(rules.types))

    if scope is not None:
        if scope == "":
            res.errors.append("범위 괄호가 비어 있습니다. 범위를 쓰지 않으려면 괄호째 지워 주세요.")
        elif scope not in rules.scopes:
            res.errors.append(f"'{scope}'은(는) 허용된 범위가 아닙니다.")
            res.errors.append("허용 범위: " + " ".join(rules.scopes) + "  (생략 가능)")
            res.errors.append(
                "새 범위가 필요하면 먼저 pyproject.toml 목록에 추가하는 커밋을 만드세요."
            )

    if not rest.startswith(" ") or rest.startswith("  "):
        res.errors.append("콜론(:) 뒤에는 공백을 정확히 1칸 두어야 합니다.")
    subject = rest[1:] if rest.startswith(" ") else rest
    subject_stripped = subject.strip()

    if not subject_stripped:
        res.errors.append("제목이 비어 있습니다.")
    else:
        if subject != subject.rstrip():
            res.errors.append("제목 끝에 공백이 있습니다.")
        if subject_stripped[-1] in ".。":
            res.errors.append("제목 끝에 마침표를 붙이지 않습니다.")
        n = len(subject_stripped)
        if n > rules.subject_max:
            res.errors.append(f"제목이 {n}자입니다. 최대 {rules.subject_max}자까지 허용됩니다.")
        elif n > rules.subject_recommended:
            res.warnings.append(
                f"제목이 {n}자입니다. 권장은 20~{rules.subject_recommended}자입니다 (커밋은 진행)."
            )

    if len(header) > rules.header_max:
        res.errors.append(
            f"첫 줄 전체가 {len(header)}자입니다. 최대 {rules.header_max}자까지 허용됩니다."
        )

    if len(lines) > 1 and lines[1].strip():
        res.errors.append("제목과 본문 사이에 빈 줄 1개가 필요합니다.")

    if issue is not None and not has_issue_ref("\n".join(lines[1:]), issue, "refs|closes|fixes"):
        res.errors.append(
            f"이슈 #{issue} 브랜치입니다. 꼬리말에 'Refs: #{issue}'를 적어 주세요 (C6)."
        )

    return res


def main(argv: list[str]) -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="replace")
    issue = None
    if len(argv) == 2 and argv[0] == "--pr-link":
        err = check_pr_link(argv[1], os.environ.get("PR_BODY", ""))
        if err is None:
            return 0
        print(f"[오류] {err}")
        print("  PR 본문 끝에 이슈 연결 줄을 넣어 주세요. 규칙: docs/COMMIT_CONVENTION.md (C6)")
        return 1
    if len(argv) == 2 and argv[0] == "--title":
        # PR 제목은 Squash 병합 때 main 커밋 메시지가 된다 (GIT_AUTOMATION_PLAN P2)
        raw, what = argv[1].strip() + "\n", "PR 제목"
    elif len(argv) == 1 and not argv[0].startswith("--"):
        raw = Path(argv[0]).read_text(encoding="utf-8", errors="replace")
        what = "커밋 메시지"
        issue = issue_from_branch(current_branch())
    else:
        print("사용법: check_commit_msg.py <커밋 메시지 파일>", file=sys.stderr)
        print('        check_commit_msg.py --title "<PR 제목>"', file=sys.stderr)
        print(
            "        check_commit_msg.py --pr-link <브랜치>  (본문은 PR_BODY 환경 변수)",
            file=sys.stderr,
        )
        return 2

    res = validate(raw, load_rules(), issue)
    header = (clean_message(raw) or [""])[0]

    for w in res.warnings:
        print(f"[경고] {w}")
    if res.ok:
        return 0

    if what == "PR 제목":
        print("[오류] PR 제목이 커밋 규칙에 맞지 않습니다. PR 화면에서 제목을 고쳐 주세요.")
    else:
        print("[오류] 커밋 메시지 형식이 맞지 않아 커밋을 멈췄습니다.")
    print(f"  입력: {header}")
    for e in res.errors:
        print(f"  - {e}")
    print("  예시: feat(loader): pymupdf 로더 구현")
    print("  규칙: docs/COMMIT_CONVENTION.md")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
