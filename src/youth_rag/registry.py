"""부품 등록부.

구현체에 @register("loader", "pymupdf")를 붙여 등록하면, 설정 파일의 `loader: {name: pymupdf}`로 찾아 만든다.
파이프라인 코드는 구현체 이름을 모른다. 부품 교체 = 설정 파일의 name 한 줄 변경.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

KINDS = (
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

_REGISTRY: dict[str, dict[str, type]] = {k: {} for k in KINDS}


class ComponentNotFoundError(KeyError):
    """설정에 적힌 이름의 구현체가 등록되지 않았을 때."""


def register(kind: str, name: str) -> Callable[[type], type]:
    if kind not in _REGISTRY:
        raise ValueError(f"알 수 없는 부품 종류: {kind!r} (가능: {', '.join(KINDS)})")

    def deco(cls: type) -> type:
        if name in _REGISTRY[kind]:
            raise ValueError(
                f"{kind} '{name}'이(가) 이미 등록되어 있음: {_REGISTRY[kind][name].__name__}"
            )
        _REGISTRY[kind][name] = cls
        cls.registry_name = name
        return cls

    return deco


def available(kind: str) -> list[str]:
    return sorted(_REGISTRY[kind])


def get(kind: str, name: str) -> type:
    try:
        return _REGISTRY[kind][name]
    except KeyError:
        raise ComponentNotFoundError(
            f"{kind} '{name}'이(가) 등록되지 않음 (등록된 것: {available(kind) or '없음'})"
        ) from None


def build(kind: str, name: str, params: dict[str, Any] | None = None, **deps: Any) -> Any:
    """이름으로 구현체를 찾아 생성한다. params는 설정 파일의 나머지 값, deps는 다른 부품(예: embedder)."""
    return get(kind, name)(**(params or {}), **deps)


def load_builtins() -> None:
    """기본 구현체 모듈을 불러와 등록한다. 구현체를 추가하면 각 패키지 __init__.py에서 import한다."""
    from youth_rag import (  # noqa: F401
        chunking,
        embeddings,
        generation,
        loaders,
        preprocessing,
        query,
        rerankers,
        retrievers,
        vectorstores,
    )
