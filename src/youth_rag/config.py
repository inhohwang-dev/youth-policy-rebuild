"""실험 설정: YAML 상속 + pydantic 검증.

- 설정 파일에 `base: ../baseline.yaml`을 적으면 base를 먼저 읽고, 이 파일의 값으로 덮어쓴다(중첩 dict는 깊게 병합).
- 병합한 결과를 RAGConfig로 검증한다. 최상위 키 오타·잘못된 값·빠진 값은 실행 전에 오류가 난다.
- 부품별 세부 값(예: chunking.size 외 구현체 전용 값)은 params로 모아 구현체 생성자에 넘긴다.
  구현체가 모르는 값이면 생성 시점(registry.build)에 TypeError가 난다.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from youth_rag.utils.hashing import stable_hash
from youth_rag.utils.paths import ROOT


class ConfigError(ValueError):
    """설정 파일을 읽거나 병합할 수 없을 때."""


# ---------- 모델 ----------


class Component(BaseModel):
    """부품 하나. name = registry 이름. None이면 아직 정하지 않음(파이프라인 실행 불가)."""

    model_config = ConfigDict(extra="allow")
    name: str | None = None

    @property
    def params(self) -> dict[str, Any]:
        """name을 뺀 나머지 값(구현체 생성자 인자)."""
        return dict(self.model_extra or {})


class ChunkingConfig(Component):
    size: int = Field(500, gt=0, description="청크 길이(글자 또는 토큰, 구현체 기준)")
    overlap: int = Field(50, ge=0)

    @property
    def params(self) -> dict[str, Any]:
        return {"size": self.size, "overlap": self.overlap, **(self.model_extra or {})}

    @model_validator(mode="after")
    def _overlap_lt_size(self) -> ChunkingConfig:
        if self.overlap >= self.size:
            raise ValueError(f"chunking.overlap({self.overlap})은 size({self.size})보다 작아야 함")
        return self


class RetrieverConfig(Component):
    top_k: int = Field(5, ge=1)

    @property
    def params(self) -> dict[str, Any]:
        return {"top_k": self.top_k, **(self.model_extra or {})}


class RerankerConfig(Component):
    name: str | None = "none"
    top_k: int | None = Field(None, ge=1, description="재정렬 후 남길 개수. None이면 그대로")

    @property
    def params(self) -> dict[str, Any]:
        return {"top_k": self.top_k, **(self.model_extra or {})}


class PromptComponent(Component):
    prompt: str | None = Field(None, description="prompts/ 아래 상대 경로")

    @model_validator(mode="after")
    def _prompt_exists(self) -> PromptComponent:
        if self.prompt and not (ROOT / "prompts" / self.prompt).is_file():
            raise ValueError(f"프롬프트 파일 없음: prompts/{self.prompt}")
        return self

    @property
    def params(self) -> dict[str, Any]:
        p = {**(self.model_extra or {})}
        if self.prompt:
            p["prompt_path"] = ROOT / "prompts" / self.prompt
        return p


class DataConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    raw_pdf: Path = Path("data/raw/pdf")
    metadata: Path = Path("data/raw/metadata")
    parsed: Path = Path("data/parsed")
    preprocessed: Path = Path("data/preprocessed")
    chunks: Path = Path("data/chunks")
    indexes: Path = Path("artifacts/indexes")
    eval_set: Path | None = None

    def resolve(self, key: str) -> Path:
        p = getattr(self, key)
        return p if p.is_absolute() else ROOT / p


class FilterConfig(BaseModel):
    """메타데이터 필터 기본값 (docs/METADATA_SCHEMA.md)."""

    model_config = ConfigDict(extra="forbid")
    as_of: str = Field(
        "20260630", pattern=r"^\d{8}$", description="검색 기준일 (신청 가능 여부 판정)"
    )
    version_status: Literal["latest", "all"] = "latest"
    use_hard: bool = True
    use_soft: bool = True


class RAGConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    description: str = ""
    seed: int = 42
    data: DataConfig = DataConfig()
    filters: FilterConfig = FilterConfig()

    loader: Component = Component()
    preprocessor: Component = Component(name="none")
    chunker: ChunkingConfig = ChunkingConfig()
    embedder: Component = Component()
    vectorstore: Component = Component()
    retriever: RetrieverConfig = RetrieverConfig()
    reranker: RerankerConfig = RerankerConfig()
    generator: PromptComponent = PromptComponent()
    query_extractor: PromptComponent = PromptComponent()

    source_path: Path | None = Field(None, exclude=True, description="읽어 온 설정 파일 (기록용)")

    # ----- 중간 결과 폴더 이름 -----
    def parsed_id(self) -> str:
        """로더 이름과 옵션이 같으면 같은 id → data/parsed/{id}/ 재사용."""
        return f"{self.loader.name or 'tbd'}_{stable_hash(self.loader.model_dump())}"

    def preprocessed_id(self) -> str:
        """로더 결과 + 전처리 설정 → data/preprocessed/{id}/."""
        return f"{self.parsed_id()}_{self.preprocessor.name or 'tbd'}"

    def chunk_id(self) -> str:
        """로더·전처리·청킹 설정이 같으면 같은 id → data/chunks/{id}/ 재사용."""
        key = {k: getattr(self, k).model_dump() for k in ("loader", "preprocessor", "chunker")}
        return f"{self.loader.name or 'tbd'}_{self.chunker.name or 'tbd'}{self.chunker.size}_{stable_hash(key)}"

    def index_id(self) -> str:
        """chunk_id + 임베딩·벡터 DB 설정 → artifacts/indexes/{id}/."""
        key = {
            "chunk": self.chunk_id(),
            **{k: getattr(self, k).model_dump() for k in ("embedder", "vectorstore")},
        }
        return f"{self.chunk_id()}_{self.embedder.name or 'tbd'}_{stable_hash(key)}"

    def unset_components(self) -> list[str]:
        """name이 정해지지 않은 부품 목록."""
        fields = (
            "loader",
            "preprocessor",
            "chunker",
            "embedder",
            "vectorstore",
            "retriever",
            "reranker",
            "generator",
            "query_extractor",
        )
        return [f for f in fields if getattr(self, f).name is None]


# ---------- 읽기·병합 ----------


def deep_merge(base: dict, override: dict) -> dict:
    """override 값이 이긴다. 둘 다 dict인 키만 재귀 병합하고, 리스트는 통째로 교체한다."""
    out = dict(base)
    for k, v in override.items():
        out[k] = (
            deep_merge(out[k], v) if isinstance(out.get(k), dict) and isinstance(v, dict) else v
        )
    return out


def _read_raw(path: Path, seen: tuple[Path, ...] = ()) -> dict:
    path = path.resolve()
    if path in seen:
        chain = " → ".join(p.name for p in (*seen, path))
        raise ConfigError(f"base 순환 참조: {chain}")
    if not path.is_file():
        raise ConfigError(f"설정 파일 없음: {path}")
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise ConfigError(f"설정 파일 최상위는 key: value 형식이어야 함: {path}")
    base = data.pop("base", None)
    if base is None:
        return data
    return deep_merge(_read_raw(path.parent / base, (*seen, path)), data)


def load_config(path: str | Path) -> RAGConfig:
    path = Path(path)
    if not path.is_absolute() and not path.exists():
        path = ROOT / path
    cfg = RAGConfig.model_validate(_read_raw(path))
    cfg.source_path = path.resolve()
    return cfg


def dump_config(cfg: RAGConfig) -> str:
    """병합된 최종 설정 (실험 결과 폴더에 사본으로 저장)."""
    return yaml.safe_dump(cfg.model_dump(mode="json"), allow_unicode=True, sort_keys=False)


def list_configs() -> list[Path]:
    """configs/baseline.yaml + configs/experiments/*.yaml"""
    root = ROOT / "configs"
    return [p for p in [root / "baseline.yaml"] if p.exists()] + sorted(
        (root / "experiments").glob("*.yaml")
    )
