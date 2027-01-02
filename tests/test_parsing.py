"""추출 결과 저장소: 재사용, 버전 확인, 특수 줄바꿈 문자, 중간에 멈춘 경우."""

import json

import pytest

from youth_rag.loaders.base import BaseLoader
from youth_rag.pipelines.parsing import META, ParsedStore, StaleParsedError, read_pages, write_pages
from youth_rag.schema import Document


class FakeLoader(BaseLoader):
    def __init__(self, version=1):
        self.version = version
        self.calls = 0

    def load(self, path):
        self.calls += 1
        return [Document(path.stem, 1, f"v{self.version}"), Document(path.stem, 2, "")]


def test_saved_result_is_reused(tmp_path):
    loader = FakeLoader()
    first = ParsedStore(loader, tmp_path).get("T01-1", tmp_path / "T01-1_공고.pdf")
    again = ParsedStore(loader, tmp_path).get("T01-1", tmp_path / "T01-1_공고.pdf")
    assert first == again
    assert loader.calls == 1
    assert {p.doc_id for p in again} == {"T01-1"}  # 파일 이름이 아니라 문서 번호


def test_meta_records_version_pages_and_time(tmp_path):
    ParsedStore(FakeLoader(), tmp_path).get("T01-1", tmp_path / "a.pdf")
    meta = json.loads((tmp_path / META).read_text(encoding="utf-8"))
    assert meta["fingerprint"]["version"] == 1
    assert meta["docs"]["T01-1"]["pages"] == 2
    assert meta["docs"]["T01-1"]["seconds"] >= 0


def test_other_version_stops_without_touching_files(tmp_path):
    ParsedStore(FakeLoader(1), tmp_path).get("T01-1", tmp_path / "a.pdf")
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    with pytest.raises(StaleParsedError, match="--force"):
        ParsedStore(FakeLoader(2), tmp_path)
    assert {p.name: p.read_bytes() for p in tmp_path.iterdir()} == before


def test_result_without_meta_stops(tmp_path):
    write_pages(tmp_path / "T01-1.jsonl", [Document("T01-1", 1, "출처 모름")])
    for _ in range(2):  # 다시 실행해도 계속 막혀야 한다
        with pytest.raises(StaleParsedError, match="기록 없음"):
            ParsedStore(FakeLoader(), tmp_path)


def test_force_extracts_again(tmp_path):
    ParsedStore(FakeLoader(1), tmp_path).get("T01-1", tmp_path / "a.pdf")
    pages = ParsedStore(FakeLoader(2), tmp_path, force=True).get("T01-1", tmp_path / "a.pdf")
    assert pages[0].text == "v2"


@pytest.mark.parametrize("ch", ["\x01", "\x0b", "\r", "\x85", "\u2028", "\u2029"])
def test_special_characters_survive_roundtrip(tmp_path, ch):
    pages = [Document("T01-1", 1, f"가{ch}나\n다"), Document("T01-1", 2, "")]
    write_pages(tmp_path / "x.jsonl", pages)
    assert read_pages(tmp_path / "x.jsonl") == pages


def test_failure_reason_is_kept_until_success(tmp_path):
    class Broken(FakeLoader):
        def load(self, path):
            raise ValueError("깨진 PDF")

    with pytest.raises(ValueError, match="깨진 PDF"):
        ParsedStore(Broken(), tmp_path).get("T01-1", tmp_path / "a.pdf")
    store = ParsedStore(FakeLoader(), tmp_path)  # 다시 읽어도 이유가 남아 있다
    assert store.meta["errors"] == {"T01-1": "ValueError: 깨진 PDF"}
    assert not (tmp_path / "T01-1.jsonl").exists()

    store.get("T01-1", tmp_path / "a.pdf")
    assert store.meta["errors"] == {}


def test_interrupted_write_leaves_no_result(tmp_path, monkeypatch):
    store = ParsedStore(FakeLoader(), tmp_path)

    def crash(*_):
        raise OSError("중단")

    monkeypatch.setattr("youth_rag.pipelines.parsing.os.replace", crash)
    with pytest.raises(OSError, match="중단"):
        store.get("T01-1", tmp_path / "a.pdf")
    assert not (tmp_path / "T01-1.jsonl").exists()


def test_result_without_doc_record_is_extracted_again(tmp_path, monkeypatch):
    """결과 파일을 쓴 뒤 기록을 남기기 전에 멈춘 경우."""
    loader = FakeLoader()
    store = ParsedStore(loader, tmp_path)
    with monkeypatch.context() as m:
        m.setattr(ParsedStore, "_write_meta", lambda self: (_ for _ in ()).throw(OSError("중단")))
        with pytest.raises(OSError, match="중단"):
            store.get("T01-1", tmp_path / "a.pdf")
    assert (tmp_path / "T01-1.jsonl").exists()

    store = ParsedStore(loader, tmp_path)
    store.get("T01-1", tmp_path / "a.pdf")
    assert loader.calls == 2
    assert store.meta["docs"]["T01-1"]["pages"] == 2
