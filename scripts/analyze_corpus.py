"""코퍼스 특징 측정 (HIGHLIGHTS 3.1절 F1~F10, 청크 크기 근거의 □/○ 길이 분포).

사용: python scripts/analyze_corpus.py [--no-tables] [--only P01-1 P13-1]
입력: data/raw/metadata/documents.csv, data/raw/pdf/*.pdf (pymupdf 텍스트 기준)
출력: artifacts/analysis/corpus_profile.json (문서별 수치), corpus_profile.md (요약)
주의: 표 감지(find_tables)가 느리다(53개 전체 약 13분). --no-tables로 건너뛸 수 있다.
"""

import argparse
import collections
import csv
import json
import re
import statistics as st
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
HANG = re.compile(r"[가-힣]")
HANJA = re.compile(r"[一-鿿]")
LAT = re.compile(r"[A-Za-z]")
DIG = re.compile(r"[0-9]")
PAGE_NO = re.compile(r"(?m)^\s*-\s*\d+\s*-\s*$")  # "- 2 -" 형태의 쪽 번호 줄
BULLETS = {
    "□": r"□",
    "○": r"○",
    "◦/ㅇ": r"(?m)^\s*[◦ㅇ]\s",
    "-": r"(?m)^\s*-\s",
    "※": r"※",
    "①": r"[①-⑳]",
    "가.": r"(?m)^\s*[가-하]\.\s",
    "1.": r"(?m)^\s*\d{1,2}\.\s",
    "Ⅰ": r"[Ⅰ-Ⅻ]",
    "▶/■": r"[▶■●◆▣]",
}
SIZES = (500, 800, 1000, 1200, 1500)


def ngrams(text, n=10):
    t = re.sub(r"\s", "", text)
    return {t[i : i + n] for i in range(len(t) - n)}


def section_lengths(text, sym):
    """sym(□ 또는 ○)으로 시작하는 제목 줄 사이의 길이(공백 포함, splitter 기준).
    체크박스(□ 예 □ 아니오)처럼 한 줄에 기호가 여러 개거나 한글이 2자 미만인 줄은 제목으로 보지 않는다."""
    heads, pos = [], 0
    for line in text.splitlines(keepends=True):
        s = line.strip()
        if (
            s.startswith(sym)
            and s.count(sym) == 1
            and "□" not in s[1:]
            and len(HANG.findall(s)) >= 2
        ):
            heads.append(pos)
        pos += len(line)
    return [len(text[a:b].strip()) for a, b in zip(heads, heads[1:], strict=False)]


def pct(v, ps=(25, 50, 75, 90)):
    v = sorted(v)
    return {p: v[min(len(v) - 1, int(len(v) * p / 100))] for p in ps} if v else {}


def profile(row, pdf_dir, tables, enc):
    pdf = pymupdf.open(pdf_dir / row["file"])
    n = len(pdf)
    texts, low, land, n_tab, tab_pages, tab_chars = [], 0, 0, 0, 0, 0
    for p in pdf:
        t = p.get_text()
        texts.append(t)
        low += len(t.strip()) < 100
        land += p.rect.width > p.rect.height
        if tables:
            try:
                found = p.find_tables().tables
            except Exception:
                found = []
            n_tab += len(found)
            tab_pages += bool(found)
            tab_chars += sum(len(c or "") for tb in found for r in tb.extract() for c in r)
    text = "\n".join(texts)
    nz = re.sub(r"\s", "", text)
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    short_name = row["file"].split("_")[1][:6]
    clean = PAGE_NO.sub("", text)
    return dict(
        doc=row["doc_id"],
        kind=row["doc_kind"],
        version=row["version_status"],
        pages=n,
        chars=len(nz),
        tokens=len(enc.encode(text)) if enc else None,
        hangul=len(HANG.findall(nz)) / max(len(nz), 1),
        hanja=len(HANJA.findall(nz)),
        latin=len(LAT.findall(nz)) / max(len(nz), 1),
        digit=len(DIG.findall(nz)) / max(len(nz), 1),
        low_text_pages=low,
        landscape_pages=land,
        tables=n_tab if tables else None,
        table_pages=tab_pages if tables else None,
        table_char_ratio=tab_chars / max(len(nz), 1) if tables else None,
        bullets={k: len(re.findall(v, text)) for k, v in BULLETS.items()},
        avg_line=st.mean(len(ln) for ln in lines) if lines else 0,
        short_line_ratio=sum(len(ln) < 15 for ln in lines) / max(len(lines), 1),
        page_no_lines=len(PAGE_NO.findall(text)),
        dates=len(re.findall(r"20\d{2}\s*[.\-년]\s*\d{1,2}", text)),
        money=len(re.findall(r"\d[\d,]*\s*(만\s*원|천\s*원|원)", text)),
        age=len(re.findall(r"만\s*\d{2}\s*세", text)),
        law=len(re.findall(r"「[^」]{2,30}」", text)),
        policy_name_hits=text.replace(" ", "").count(short_name),
        sec_box=section_lengths(clean, "□"),
        sec_circle=section_lengths(clean, "○"),
    ), text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--no-tables", action="store_true", help="표 감지 생략(빠름)")
    ap.add_argument("--only", nargs="*", help="이 doc_id만 측정")
    a = ap.parse_args()
    root = Path(a.root)
    try:
        import tiktoken

        enc = tiktoken.get_encoding("cl100k_base")
    except ImportError:
        enc = None
    rows = list(
        csv.DictReader(open(root / "data/raw/metadata/documents.csv", encoding="utf-8-sig"))
    )
    seen, out, texts = set(), [], {}
    for r in rows:
        if r["file"] in seen or (a.only and r["doc_id"] not in a.only):
            continue  # 공유 문서(P25·26-1)는 한 번만
        seen.add(r["file"])
        rec, texts[r["doc_id"]] = profile(r, root / "data/raw/pdf", not a.no_tables, enc)
        out.append(rec)
        print(f"  {rec['doc']} {rec['pages']}쪽", flush=True)

    # 같은 정책의 버전 문서끼리 10자 조각 겹침률
    by_pol = collections.defaultdict(list)
    for r in out:
        by_pol[r["doc"].split("-")[0]].append(r["doc"])
    overlap = {}
    for docs in by_pol.values():
        for i in range(len(docs)):
            for j in range(i + 1, len(docs)):
                A, B = ngrams(texts[docs[i]]), ngrams(texts[docs[j]])
                overlap[f"{docs[i]}~{docs[j]}"] = round(len(A & B) / max(len(A | B), 1), 2)

    def S(k):
        return sum(r[k] for r in out)

    total = S("chars")
    big = [r for r in out if r["pages"] >= 60]
    box = [x for r in out for x in r["sec_box"]]
    circ = [x for r in out for x in r["sec_circle"]]
    summary = dict(
        docs=len(out),
        pages=S("pages"),
        chars=total,
        tokens=S("tokens") if enc else None,
        big_docs=[r["doc"] for r in big],
        big_char_share=round(sum(r["chars"] for r in big) / total, 3),
        pages_median=st.median(r["pages"] for r in out),
        hangul_median=round(st.median(r["hangul"] for r in out), 3),
        hanja_docs=sum(r["hanja"] > 0 for r in out),
        hanja_chars=S("hanja"),
        low_text_pages=S("low_text_pages"),
        landscape_pages=S("landscape_pages"),
        tables=None if a.no_tables else S("tables"),
        table_pages=None if a.no_tables else S("table_pages"),
        docs_with_tables=None if a.no_tables else sum(r["tables"] > 0 for r in out),
        table_char_ratio_median=None
        if a.no_tables
        else round(st.median(r["table_char_ratio"] for r in out), 3),
        bullet_docs={k: sum(r["bullets"][k] > 0 for r in out) for k in BULLETS},
        avg_line_median=round(st.median(r["avg_line"] for r in out), 1),
        short_line_ratio_median=round(st.median(r["short_line_ratio"] for r in out), 2),
        page_no_docs=sum(r["page_no_lines"] > 0 for r in out),
        digit_median=round(st.median(r["digit"] for r in out), 3),
        dates=S("dates"),
        money=S("money"),
        age=S("age"),
        law=S("law"),
        policy_name_hits_median=st.median(r["policy_name_hits"] for r in out),
        policy_name_zero=[r["doc"] for r in out if r["policy_name_hits"] == 0],
        version_overlap=overlap,
        sec_box=dict(
            n=len(box),
            pct=pct(box),
            within={s: round(sum(x <= s for x in box) / max(len(box), 1), 2) for s in SIZES},
        ),
        sec_circle=dict(
            n=len(circ),
            pct=pct(circ),
            within={s: round(sum(x <= s for x in circ) / max(len(circ), 1), 2) for s in SIZES},
        ),
    )
    dst = root / "artifacts/analysis"
    dst.mkdir(parents=True, exist_ok=True)
    json.dump(
        dict(summary=summary, docs=out),
        open(dst / "corpus_profile.json", "w", encoding="utf-8"),
        ensure_ascii=False,
        indent=1,
    )
    md = ["# 코퍼스 측정 요약 (scripts/analyze_corpus.py)", "", "| 항목 | 값 |", "|---|---|"]
    md += [f"| {k} | {v} |" for k, v in summary.items()]
    (dst / "corpus_profile.md").write_text("\n".join(md), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
