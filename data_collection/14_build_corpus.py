"""채택 문서를 사람이 알아볼 수 있는 이름으로 data/collection/archive/s6_old_corpus/corpus/에 복사하고 manifest를 만든다.

배경: 수집 단계의 파일은 해시 이름(full/files/0ba3a9da3b4a.pdf)이고 full·pilot·docs 세 폴더에 흩어져 있다.
기존 CSV들이 이 경로를 가리키므로 원본은 그대로 두고 복사본만 만든다.

파일명 형식 (2026-11-30 사용자 결정, B안)
  {정책번호:02d}-{문서번호}_{정책명}_{doc_kind}_{연도}.pdf
  예) 01-1_국민취업지원제도_지침·매뉴얼_2026.pdf
  - 정책 순서: 카테고리(일자리 → 주거 → 교육·직업훈련 → 금융·복지·문화 → 기타) 다음 정책명
  - 문서 순서: 같은 정책 안에서 연도 내림차순(연도 없음은 맨 뒤), 같은 연도는 doc_kind 순
  - 현행/과거(doc_period)는 판정이 바뀔 수 있어 파일명에 넣지 않고 manifest에만 둔다
  - 윈도우에서 못 쓰는 문자 \\ / : * ? " < > | 는 지우고 정책명은 60자로 자른다

입력: data/collection/archive/s6_old_corpus/accepted_docs.csv (13번 출력), data/collection/01_api/policies_scoped.jsonl (카테고리)
출력: data/collection/archive/s6_old_corpus/corpus/*.pdf, data/collection/archive/s6_old_corpus/corpus/manifest.csv

실행 (프로젝트 루트, venv 켠 상태):
  python data_collection/14_build_corpus.py           # corpus 폴더가 비어 있을 때
  python data_collection/14_build_corpus.py --force   # 이전 결과(corpus의 pdf·manifest)를 지우고 다시 만듦
"""
import argparse
import csv
import hashlib
import json
import re
import shutil
import sys
from collections import Counter, defaultdict

from common import DATA

SRC = DATA / "archive" / "s6_old_corpus" / "accepted_docs.csv"
JSONL = DATA / "01_api" / "policies_scoped.jsonl"
OUT_DIR = DATA / "archive" / "s6_old_corpus" / "corpus"
MANIFEST = OUT_DIR / "manifest.csv"
CAT_ORDER = ["일자리", "주거", "교육･직업훈련", "금융･복지･문화"]
COLS = ["corpus_file", "policy_seq", "doc_seq", "category", "mclsfNm", "plcyNo", "plcyNm",
        "doc_kind", "doc_year", "doc_date", "doc_period", "origin", "source_file",
        "original_filename", "md5"]


def read(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def clean(text, limit=None):
    text = re.sub(r'[\\/:*?"<>|]', "", text)
    text = re.sub(r"\s+", " ", text).strip().rstrip(".")
    return text[:limit].strip() if limit else text


def md5(path):
    return hashlib.md5(path.read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="이전 corpus 결과를 지우고 다시 만듦")
    args = ap.parse_args()

    OUT_DIR.mkdir(exist_ok=True)
    old = list(OUT_DIR.glob("*.pdf"))
    if old and not args.force:
        sys.exit(f"{OUT_DIR}에 pdf {len(old)}개가 이미 있습니다. 다시 만들려면 --force")
    for p in old + ([MANIFEST] if MANIFEST.exists() else []):
        p.unlink()

    meta = {}
    with open(JSONL, encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            meta[d["plcyNo"]] = d

    docs = defaultdict(list)
    for r in read(SRC):
        docs[r["plcyNm"]].append(r)

    def cat(nm):
        return meta[docs[nm][0]["plcyNo"]].get("lclsfNm", "").split(",")[0]

    def cat_key(nm):
        c = cat(nm)
        return (CAT_ORDER.index(c) if c in CAT_ORDER else len(CAT_ORDER), nm)

    rows = []
    for pi, nm in enumerate(sorted(docs, key=cat_key), 1):
        items = sorted(docs[nm], key=lambda r: (-(int(r["doc_year"]) if r["doc_year"].isdigit() else -1), r["doc_kind"]))
        d = meta[items[0]["plcyNo"]]
        for di, r in enumerate(items, 1):
            name = f"{pi:02d}-{di}_{clean(nm, 60)}_{clean(r['doc_kind'])}_{r['doc_year'] or '연도없음'}.pdf"
            src = DATA / r["file"]
            dst = OUT_DIR / name
            shutil.copy2(src, dst)
            h = md5(dst)
            if h != r["md5"]:
                sys.exit(f"md5 불일치: {src} → {dst}")
            rows.append({"corpus_file": name, "policy_seq": pi, "doc_seq": di,
                         "category": d.get("lclsfNm", "").split(",")[0], "mclsfNm": d.get("mclsfNm", ""),
                         "plcyNo": r["plcyNo"], "plcyNm": nm, "doc_kind": r["doc_kind"],
                         "doc_year": r["doc_year"], "doc_date": r["doc_date"], "doc_period": r["doc_period"],
                         "origin": r["origin"], "source_file": r["file"],
                         "original_filename": r["original_filename"], "md5": h})

    with open(MANIFEST, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(rows)

    names = [r["corpus_file"] for r in rows]
    print(f"[출력] {OUT_DIR.relative_to(DATA.parent)}  pdf {len(rows)}개 + manifest.csv")
    print(f"정책 {len(docs)}개 / 문서 {len(rows)}개")
    pol_cat = Counter(cat(nm) for nm in docs)
    print("카테고리별 정책 수:", {c: pol_cat[c] for c in CAT_ORDER if pol_cat[c]},
          {c: n for c, n in pol_cat.items() if c not in CAT_ORDER} or "")
    print("파일명 중복:", len(names) - len(set(names)), "/ 원본 md5 불일치: 0 (불일치 시 중단됨)")


if __name__ == "__main__":
    main()
