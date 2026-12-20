"""색인 만들기. 사용: python scripts/build_index.py --config configs/baseline.yaml"""

import argparse
import sys

import _bootstrap  # noqa: F401

from youth_rag.config import load_config
from youth_rag.pipelines import PipelineNotReady
from youth_rag.pipelines.indexing import build_index

ap = argparse.ArgumentParser()
ap.add_argument("--config", default="configs/baseline.yaml")
cfg = load_config(ap.parse_args().config)
print(f"[설정] {cfg.name}  chunk_id={cfg.chunk_id()}  index_id={cfg.index_id()}")
try:
    print(build_index(cfg))
except PipelineNotReady as e:
    sys.exit(str(e))
