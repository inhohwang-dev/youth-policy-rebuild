"""PDF 추출 결과 저장소: data/parsed/{parsed_id}/

- {doc_id}.jsonl : 한 줄 = 한 쪽
- _meta.json     : 로더·라이브러리 버전, 문서별 쪽수와 추출 시간, 읽지 못한 문서와 이유

설정이 다르면 폴더가 다르다(config.parsed_id). 설정은 같지만 로더 버전이 다르면
자동으로 덮어쓰지 않고 멈춘다.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import asdict, replace
from pathlib import Path

from youth_rag import registry
from youth_rag.config import RAGConfig
from youth_rag.loaders.base import BaseLoader
from youth_rag.schema import Document

META = "_meta.json"


class StaleParsedError(RuntimeError):
    """저장된 추출 결과가 지금 로더와 다른 버전으로 만들어졌을 때."""


class ParsedStore:
    def __init__(self, loader: BaseLoader, directory: Path, force: bool = False) -> None:
        """force=True면 폴더에 있던 추출 결과를 지우고 새로 시작한다."""
        self.loader = loader
        self.dir = directory
        self.dir.mkdir(parents=True, exist_ok=True)
        meta_path = self.dir / META
        if force:
            meta_path.unlink(missing_ok=True)
            for p in self.dir.glob("*.jsonl"):
                p.unlink()

        current = loader.fingerprint()
        if meta_path.exists():
            self.meta = json.loads(meta_path.read_text(encoding="utf-8"))
            saved = self.meta["fingerprint"]
        else:
            self.meta = {"fingerprint": current, "docs": {}, "errors": {}}
            # 기록 없이 결과만 있으면 무엇으로 만들었는지 알 수 없다
            saved = None if any(self.dir.glob("*.jsonl")) else current
        if saved != current:
            raise StaleParsedError(
                f"저장된 추출 결과의 로더 버전이 지금과 다릅니다: {self.dir}\n"
                f"  저장됨: {saved or '기록 없음'}\n  현재:   {current}\n"
                "다시 추출하려면: python scripts/parse_corpus.py --config <설정 파일> --force"
            )
        self._write_meta()

    @classmethod
    def from_config(cls, cfg: RAGConfig, force: bool = False) -> ParsedStore:
        loader = registry.build("loader", cfg.loader.name, cfg.loader.params)
        return cls(loader, cfg.data.resolve("parsed") / cfg.parsed_id(), force)

    def get(self, doc_id: str, pdf_path: Path) -> list[Document]:
        """저장된 결과가 있으면 읽고, 없으면 추출해 저장한다. 실패하면 이유를 남기고 오류를 낸다."""
        path = self.dir / f"{doc_id}.jsonl"
        # 기록까지 남아야 완료된 문서다. 기록 전에 멈췄으면 다시 추출한다
        if path.exists() and doc_id in self.meta["docs"]:
            return read_pages(path)
        t0 = time.perf_counter()
        errors = self.meta.setdefault("errors", {})
        try:
            pages = [replace(p, doc_id=doc_id) for p in self.loader.load(pdf_path)]
        except Exception as e:
            errors[doc_id] = f"{type(e).__name__}: {e}"
            self._write_meta()
            raise
        seconds = round(time.perf_counter() - t0, 3)
        write_pages(path, pages)
        self.meta["docs"][doc_id] = {"pages": len(pages), "seconds": seconds}
        errors.pop(doc_id, None)
        self._write_meta()
        return pages

    def _write_meta(self) -> None:
        _atomic_write(self.dir / META, json.dumps(self.meta, ensure_ascii=False, indent=2))


def write_pages(path: Path, pages: list[Document]) -> None:
    _atomic_write(path, "\n".join(json.dumps(asdict(p), ensure_ascii=False) for p in pages))


def read_pages(path: Path) -> list[Document]:
    # splitlines()는 본문 속 U+0085·U+2028·U+2029에서도 줄을 나눠 JSON이 깨진다
    lines = path.read_text(encoding="utf-8").split("\n")
    return [Document(**json.loads(line)) for line in lines if line]


def _atomic_write(path: Path, text: str) -> None:
    """임시 파일에 다 쓴 뒤 이름을 바꾼다. 중간에 멈춰도 반쪽 파일이 남지 않는다."""
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8", newline="\n")
    os.replace(tmp, path)
