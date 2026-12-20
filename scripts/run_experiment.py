"""여러 설정을 차례로 평가해 비교표를 만든다 (평가 실행은 4번 작업에서 구현).
지금 동작: --check 로 설정 파일들의 상속 병합·검증과 중간 결과 id만 확인한다.
사용: python scripts/run_experiment.py --check            (configs 전부)
      python scripts/run_experiment.py --check a.yaml b.yaml
"""

import argparse
import sys

import _bootstrap  # noqa: F401

from youth_rag.config import list_configs, load_config

ap = argparse.ArgumentParser()
ap.add_argument("configs", nargs="*")
ap.add_argument("--check", action="store_true")
a = ap.parse_args()
paths = a.configs or list_configs()
for p in paths:
    cfg = load_config(p)
    print(
        f"OK  {cfg.name:<20} chunk_id={cfg.chunk_id()}  index_id={cfg.index_id()}  미정={cfg.unset_components()}"
    )
if not a.check:
    sys.exit("[미구현] 실험 실행은 4번 작업에서 구현한다. 지금은 --check만 사용할 수 있다.")
