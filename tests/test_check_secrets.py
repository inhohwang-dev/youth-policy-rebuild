"""H1 비밀값 검사기 테스트.

가짜 키는 실행 중에 조립한다. 이 파일 자체가 비밀값 검사에 걸리지 않게 하기 위해서다.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "hooks"))

from check_secrets import ALLOW_MARK, load_env_secrets, main, scan_text  # noqa: E402

FAKE_OPENAI = "sk-" + "proj" + "A1b2C3d4E5f6G7h8I9j0K1l2"
FAKE_AWS = "AKIA" + "ABCDEFGHIJKLMNOP"
FAKE_ENV_VALUE = "zx81" + "qwerty" + "7788"


def _env(tmp_path, body):
    p = tmp_path / ".env"
    p.write_text(body, encoding="utf-8")
    return p


def test_env_값_읽기(tmp_path):
    env = _env(
        tmp_path,
        f"# 주석\nYOUTH_API_KEY={FAKE_ENV_VALUE}\nSHORT=abc\nEMPTY=\n"
        f'export QUOTED="{FAKE_ENV_VALUE}x"\n',
    )
    secrets = load_env_secrets(env)
    assert secrets == {"YOUTH_API_KEY": FAKE_ENV_VALUE, "QUOTED": FAKE_ENV_VALUE + "x"}


def test_env_없으면_빈_목록(tmp_path):
    assert load_env_secrets(tmp_path / ".env") == {}


def test_env_실제_값_탐지():
    hits = scan_text(f'KEY = "{FAKE_ENV_VALUE}"\n', {"YOUTH_API_KEY": FAKE_ENV_VALUE})
    assert any("YOUTH_API_KEY" in what for _, what in hits)


def test_패턴_탐지():
    assert scan_text(f"client = OpenAI(api_key='{FAKE_OPENAI}')", {})
    assert scan_text(f"aws = '{FAKE_AWS}'", {})
    assert scan_text("-----BEGIN " + "PRIVATE KEY-----", {})
    assert scan_text('naver_client_secret = "' + "a1B2" * 5 + '"', {})


def test_정상_코드는_통과():
    ok = [
        'api_key = os.getenv("OPENAI_API_KEY")',
        "token_count = len(tokens)",
        "password = None",
        "# sk- 로 시작하는 키는 .env에 둔다",
    ]
    assert scan_text("\n".join(ok), {}) == []


def test_허용_표시는_건너뜀():
    assert scan_text(f"x = '{FAKE_OPENAI}'  # {ALLOW_MARK}", {}) == []


def test_main_결과와_값_비노출(tmp_path, capsys):
    env = _env(tmp_path, f"YOUTH_API_KEY={FAKE_ENV_VALUE}\n")
    leak = tmp_path / "leak.py"
    leak.write_text(f'KEY = "{FAKE_ENV_VALUE}"\n', encoding="utf-8")
    clean = tmp_path / "clean.py"
    clean.write_text('KEY = os.getenv("YOUTH_API_KEY")\n', encoding="utf-8")
    binary = tmp_path / "x.bin"
    binary.write_bytes(b"\0\1" + FAKE_ENV_VALUE.encode())

    assert main([str(clean), str(binary)], env_path=env) == 0
    assert main([str(leak)], env_path=env) == 1
    out = capsys.readouterr().out
    assert "leak.py:1" in out
    assert FAKE_ENV_VALUE not in out  # 키 값은 출력하지 않는다
