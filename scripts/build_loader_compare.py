"""같은 쪽을 원본 이미지와 로더별 결과로 나란히 보는 화면을 만든다.

사용: python scripts/build_loader_compare.py
결과: artifacts/loader_compare/index.html (브라우저로 연다. 인터넷 연결 없이 열린다)
data/parsed/에 있는 로더 결과를 모두 넣는다. 로더를 추가한 뒤 다시 실행하면 새 로더만 더해지고,
이미 만든 쪽 이미지는 다시 만들지 않는다.
"""

import argparse
import json
import re
import shutil
from collections import Counter
from pathlib import Path

import _bootstrap  # noqa: F401
import pymupdf

from youth_rag.metadata.corpus import load_tables
from youth_rag.pipelines.parsing import META, read_pages
from youth_rag.utils.paths import ROOT

ORDER = ["pymupdf", "pypdf", "pdfplumber", "docling", "llamaparse", "upstage"]
BASE = "pymupdf"  # 빠진 글자를 세는 기준
TEMPLATE = Path(__file__).with_name("loader_compare_template.html")


def letters(text: str) -> Counter:
    return Counter(re.findall(r"[가-힣0-9]", text))


def find_loaders(parsed: Path) -> dict[str, Path]:
    """로더 이름 → 결과 폴더. 같은 로더의 설정이 여러 개면 가장 최근 것."""
    found = {}
    for meta in sorted(parsed.glob(f"*/{META}"), key=lambda p: p.stat().st_mtime):
        found[meta.parent.name.rsplit("_", 1)[0]] = meta.parent
    return {n: found[n] for n in sorted(found, key=lambda n: (ORDER + [n]).index(n))}


def render_pages(pdf_path: Path, out: Path, prefix: str, width: int) -> None:
    with pymupdf.open(pdf_path) as pdf:
        for i, page in enumerate(pdf, start=1):
            target = out / f"{prefix}_{i}.jpg"
            if not target.exists():
                zoom = width / page.rect.width
                image = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom))
                tmp = target.with_suffix(".tmp")  # 중간에 멈춰도 깨진 이미지가 남지 않게 한다
                tmp.write_bytes(image.tobytes("jpg", jpg_quality=70))
                tmp.replace(target)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=ROOT / "data")
    ap.add_argument("--out", type=Path, default=ROOT / "artifacts" / "loader_compare")
    ap.add_argument("--width", type=int, default=1000, help="쪽 이미지 너비(픽셀)")
    args = ap.parse_args()

    loaders = find_loaders(args.data / "parsed")
    _, rows = load_tables(args.data / "raw" / "metadata")
    docs = {r["doc_id"]: r for r in rows}
    for sub in ("pages", "text"):
        (args.out / sub).mkdir(parents=True, exist_ok=True)

    index = []
    for n, (doc_id, row) in enumerate(docs.items()):
        key = f"d{n:02}"  # 파일 이름에 한글·가운뎃점을 쓰지 않는다
        render_pages(args.data / "raw" / "pdf" / row["file"], args.out / "pages", key, args.width)
        texts = {}
        for name, folder in loaders.items():
            path = folder / f"{doc_id}.jsonl"
            texts[name] = [p.text for p in read_pages(path)] if path.exists() else None
        base = [letters(t) for t in texts[BASE]]
        lost = {
            name: [sum((b - letters(t)).values()) for b, t in zip(base, pages, strict=True)]
            for name, pages in texts.items()
            if pages is not None and name != BASE
        }
        # <script>로 읽는다. file://로 연 화면에서는 fetch가 막히기 때문이다
        body = json.dumps({"texts": texts, "lost": lost}, ensure_ascii=False).replace("</", "<\\/")
        (args.out / "text" / f"{key}.js").write_text(f'DOC("{key}",{body})', encoding="utf-8")
        title = Path(row["file"]).stem.replace("_", " ")
        index.append(
            {"key": key, "id": doc_id, "title": title, "pages": int(row["pages"]), "lost": lost}
        )
        print(f"{doc_id:<12} {row['pages']:>4}쪽", flush=True)

    head = json.dumps({"loaders": list(loaders), "base": BASE, "docs": index}, ensure_ascii=False)
    (args.out / "index.js").write_text(f"const INDEX={head};", encoding="utf-8")
    shutil.copyfile(TEMPLATE, args.out / "index.html")
    print(f"[로더] {', '.join(loaders)}\n[저장] {args.out / 'index.html'}")


if __name__ == "__main__":
    main()
