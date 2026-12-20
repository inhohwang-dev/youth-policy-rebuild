"""pip install -e . 없이도 scripts/를 실행할 수 있게 src/를 경로에 넣는다."""

import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))
