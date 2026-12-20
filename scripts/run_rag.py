"""질문 하나에 답하기. 사용: python scripts/run_rag.py --config configs/baseline.yaml --q "질문" """

import argparse
import json
import sys
from dataclasses import asdict

import _bootstrap  # noqa: F401

from youth_rag.config import load_config
from youth_rag.pipelines import PipelineNotReady
from youth_rag.pipelines.rag import RAGPipeline

ap = argparse.ArgumentParser()
ap.add_argument("--config", default="configs/baseline.yaml")
ap.add_argument("--q", required=True)
a = ap.parse_args()
try:
    ans = RAGPipeline(load_config(a.config)).answer(a.q)
except PipelineNotReady as e:
    sys.exit(str(e))
print(json.dumps(asdict(ans), ensure_ascii=False, indent=2, default=str))
