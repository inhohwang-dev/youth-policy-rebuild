"""설정 → 짧은 해시. 키 순서와 상관없이 같은 설정이면 같은 값."""

import hashlib
import json
from typing import Any


def stable_hash(obj: Any, length: int = 8) -> str:
    s = json.dumps(obj, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:length]
