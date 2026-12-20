"""H1 비밀값 검사 (pre-commit 훅).

두 가지를 확인한다.
  1. .env에 들어 있는 실제 키 값이 커밋할 파일에 그대로 들어 있는지 (오탐이 거의 없음)
  2. 흔한 키 형태(OpenAI sk-…, AWS AKIA…, 개인키, api_key = "…")가 있는지

키 값은 절대 출력하지 않는다. 어떤 파일 몇 번째 줄에 어떤 이름의 키가 있는지만 알려 준다.
일부러 남겨야 하는 줄은 줄 끝에 'pragma: allowlist secret'을 붙이면 건너뛴다.

사용: python scripts/hooks/check_secrets.py <파일> [<파일> ...]
반환: 0 = 통과, 1 = 비밀값 발견
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

MIN_SECRET_LEN = 8  # 이보다 짧은 .env 값은 대조하지 않는다 (오탐 방지)
ALLOW_MARK = "pragma: allowlist secret"

PATTERNS: dict[str, re.Pattern[str]] = {
    "OpenAI 키 형태(sk-…)": re.compile(r"\bsk-[A-Za-z0-9_\-]{20,}"),
    "AWS 액세스 키 형태(AKIA…)": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "개인키 블록": re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH )?PRIVATE KEY-----"),
    "키·비밀번호 대입": re.compile(
        r"(?i)\b\w*(?:api[_-]?key|secret|token|password)\w*\s*[:=]\s*"
        r"[\"'][A-Za-z0-9_\-./+=]{16,}[\"']"
    ),
}


def load_env_secrets(env_path: Path) -> dict[str, str]:
    """.env에서 {이름: 값}을 읽는다. 짧거나 빈 값은 제외."""
    secrets: dict[str, str] = {}
    if not env_path.is_file():
        return secrets
    for line in env_path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        name = name.removeprefix("export ").strip()
        value = value.split(" #", 1)[0].strip().strip("\"'")
        if len(value) >= MIN_SECRET_LEN:
            secrets[name] = value
    return secrets


def read_text(path: Path) -> str | None:
    """텍스트 파일만 읽는다. 바이너리(널 바이트 포함)는 None."""
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if b"\0" in data[:8000]:
        return None
    return data.decode("utf-8", errors="replace")


def scan_text(text: str, env_secrets: dict[str, str]) -> list[tuple[int, str]]:
    """(줄 번호, 발견 내용) 목록을 돌려준다. 값 자체는 담지 않는다."""
    findings = []
    for no, line in enumerate(text.splitlines(), start=1):
        if ALLOW_MARK in line:
            continue
        for name, value in env_secrets.items():
            if value in line:
                findings.append((no, f".env의 {name} 실제 값"))
        for label, pattern in PATTERNS.items():
            if pattern.search(line):
                findings.append((no, label))
    return findings


def main(argv: list[str], env_path: Path = Path(".env")) -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="replace")
    env_secrets = load_env_secrets(env_path)
    found = False
    for name in argv:
        path = Path(name)
        if path.name == ".env":
            continue  # .env 자체는 H2(금지 경로)가 막는다
        text = read_text(path)
        if text is None:
            continue
        for no, what in scan_text(text, env_secrets):
            if not found:
                print("[오류] 비밀값으로 보이는 내용이 있어 커밋을 멈췄습니다.")
                found = True
            print(f"  - {name}:{no}  {what}")
    if found:
        print("  키를 지우고 .env에서 읽도록 고친 뒤 다시 'git add' 해 주세요.")
        print(f"  오탐이면 그 줄 끝에 '# {ALLOW_MARK}'를 붙이세요.")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
