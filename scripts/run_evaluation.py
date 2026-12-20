"""평가셋 전체 실행 → experiments/results/{날짜}_{설정이름}/ (4번 작업에서 구현)."""

import argparse
import sys

import _bootstrap  # noqa: F401

from youth_rag.config import load_config

ap = argparse.ArgumentParser()
ap.add_argument("--config", default="configs/baseline.yaml")
cfg = load_config(ap.parse_args().config)
sys.exit(
    f"[미구현] 평가 실행은 4번 작업(평가셋·지표 설계)에서 구현한다. 설정 검증은 통과: {cfg.name}"
)
