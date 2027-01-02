"""설정: YAML 상속 병합 + pydantic 검증."""

import pytest
import yaml
from pydantic import ValidationError

from youth_rag.config import ConfigError, RAGConfig, deep_merge, load_config
from youth_rag.utils.paths import ROOT


def write(p, data):
    p.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    return p


@pytest.fixture
def base(tmp_path):
    return write(
        tmp_path / "base.yaml",
        {
            "name": "base",
            "chunker": {"name": "recursive", "size": 500, "overlap": 50, "sep": "\n"},
            "retriever": {"name": "dense", "top_k": 5},
        },
    )


def test_baseline_loads():
    cfg = load_config(ROOT / "configs" / "baseline.yaml")
    assert cfg.name == "baseline"
    assert cfg.filters.as_of == "20260630"
    assert cfg.loader.name == "pymupdf"
    assert "chunker" in cfg.unset_components()


def test_all_repo_configs_valid():
    from youth_rag.config import list_configs

    assert all(load_config(p).name for p in list_configs())


def test_inherit_overrides_only_given_keys(tmp_path, base):
    child = write(
        tmp_path / "child.yaml", {"base": "base.yaml", "name": "child", "chunker": {"size": 800}}
    )
    cfg = load_config(child)
    assert cfg.name == "child"
    assert cfg.chunker.size == 800  # 덮어쓴 값
    assert cfg.chunker.overlap == 50  # base 값 유지 (깊은 병합)
    assert cfg.chunker.params["sep"] == "\n"  # 구현체 전용 값도 유지
    assert cfg.retriever.top_k == 5


def test_multi_level_inherit(tmp_path, base):
    write(tmp_path / "mid.yaml", {"base": "base.yaml", "name": "mid", "retriever": {"top_k": 10}})
    cfg = load_config(write(tmp_path / "leaf.yaml", {"base": "mid.yaml", "name": "leaf"}))
    assert (cfg.name, cfg.retriever.top_k, cfg.chunker.size) == ("leaf", 10, 500)


def test_cycle_rejected(tmp_path):
    write(tmp_path / "a.yaml", {"base": "b.yaml", "name": "a"})
    write(tmp_path / "b.yaml", {"base": "a.yaml", "name": "b"})
    with pytest.raises(ConfigError, match="순환"):
        load_config(tmp_path / "a.yaml")


def test_missing_base_rejected(tmp_path):
    with pytest.raises(ConfigError, match="없음"):
        load_config(write(tmp_path / "x.yaml", {"base": "nope.yaml", "name": "x"}))


@pytest.mark.parametrize(
    "bad",
    [
        {"name": "x", "chunkr": {"size": 1}},  # 최상위 키 오타
        {"name": "x", "chunker": {"size": -1}},  # 범위 밖
        {"name": "x", "chunker": {"size": 100, "overlap": 100}},  # overlap >= size
        {"name": "x", "retriever": {"top_k": 0}},
        {"name": "x", "filters": {"as_of": "2026-06-30"}},  # 형식
        {"name": "x", "filters": {"version_status": "old"}},
        {"name": "x", "generator": {"prompt": "generation/없는파일.txt"}},
        {"chunker": {"size": 100}},  # name 없음
    ],
)
def test_invalid_rejected(tmp_path, bad):
    with pytest.raises(ValidationError):
        load_config(write(tmp_path / "bad.yaml", bad))


def test_ids_stable_and_sensitive(tmp_path, base):
    a = load_config(base)
    b = load_config(write(tmp_path / "b.yaml", {"base": "base.yaml", "name": "other"}))
    c = load_config(
        write(tmp_path / "c.yaml", {"base": "base.yaml", "name": "c", "chunker": {"size": 800}})
    )
    d = load_config(
        write(tmp_path / "d.yaml", {"base": "base.yaml", "name": "d", "retriever": {"top_k": 9}})
    )
    assert a.chunk_id() == b.chunk_id()  # 이름만 다르면 같은 청크 재사용
    assert a.chunk_id() != c.chunk_id()  # 청킹이 다르면 다른 폴더
    assert a.index_id() == d.index_id()  # 검색 설정은 인덱스에 영향 없음


def test_parsed_id_separates_loader_options():
    def pid(**loader):
        return RAGConfig(name="x", loader=loader).parsed_id()

    assert pid(name="a") == pid(name="a")
    assert pid(name="a") != pid(name="b")
    assert pid(name="a") != pid(name="a", dpi=300)  # 옵션만 달라도 다른 폴더


def test_deep_merge_replaces_lists():
    assert deep_merge({"a": [1, 2], "b": {"x": 1}}, {"a": [3], "b": {"y": 2}}) == {
        "a": [3],
        "b": {"x": 1, "y": 2},
    }
