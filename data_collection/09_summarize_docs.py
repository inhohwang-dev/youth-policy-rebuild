"""3단계-3 문서 정리 — 받은 첨부를 문서 단위로 풀고(zip), PDF 텍스트 층을 검사해 정책별 문서 보유를 정리한다.
네트워크 요청 없음. 몇 번이고 다시 돌려도 된다.

입력: data/collection/archive/s2_attachments/attach_queue.csv (07), data/collection/archive/s2_attachments/attach_log.csv (08), data/collection/archive/s2_attachments/docs/files/, data/collection/01_api/policies_scoped.jsonl
출력: data/collection/archive/s2_attachments/docs/unzipped/<att_id>/<n>.<형식>  zip 안의 pdf·hwp·hwpx
      data/collection/archive/s2_attachments/doc_inventory.csv   문서 1행 (zip 안의 파일도 1행)
      data/collection/archive/s2_attachments/doc_policies.csv    정책 1행 → 메인 RAG에서 API JSON(메타데이터)과 붙이는 기준
      data/collection/archive/s2_attachments/docs_summary.md     요약 (화면에도 출력)

판정
  PDF 텍스트 층 : 쪽당 글자 수 < SCAN_CPP 이면 scan(스캔본, OCR 필요). 암호·손상은 따로 표시
  관련도(rel)   : 정책명 핵심 단어가 '파일명 + 문서 앞부분'에 나온 비율(05의 name_match). REL 이상이면 관련
                 hwp(5.0)는 본문을 읽지 않으므로 파일명으로만 판정한다
  정책 분류     : A PDF(텍스트·관련) > B PDF(텍스트·관련 낮음) > C PDF(스캔만) > D HWP만 > E 문서 없음

실행 (프로젝트 루트, venv 켠 상태):
  python data_collection/09_summarize_docs.py
"""
import argparse
import csv
import json
import re
import zipfile
from collections import Counter, defaultdict
from pathlib import Path
import importlib

import pymupdf as fitz

import common

_s = importlib.import_module("05_survey_links")
name_match = _s.name_match

SCAN_CPP = 100          # 쪽당 글자 수 기준
REL = 0.5               # 06과 같은 기준
HEAD_PAGES = 3          # 관련도 계산에 쓰는 앞쪽 페이지 수
HEAD_CHARS = 5000
MAX_MEMBER = 50 * 2**20
DOC_EXT = ("pdf", "hwp", "hwpx")
SCOPES = ("seoul_city", "seoul_gu", "central")
CATS = {"A": "PDF·텍스트·관련", "B": "PDF·텍스트·관련 낮음", "C": "PDF 스캔만", "D": "HWP만", "E": "문서 없음"}


def zip_name(info):
    """zip 안 파일명. UTF-8 표시가 없으면 cp437로 읽힌 것이므로 cp949로 되살린다."""
    if info.flag_bits & 0x800:
        return info.filename
    try:
        return info.filename.encode("cp437").decode("cp949")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return info.filename


def unzip(path, out_dir):
    """zip → [(안쪽 이름, 저장 경로 or None, 형식)]. 문서 형식만 풀고 나머지는 이름만 기록."""
    res = []
    try:
        with zipfile.ZipFile(path) as z:
            for i, info in enumerate(z.infolist()):
                if info.is_dir():
                    continue
                name = zip_name(info)
                ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
                if ext not in DOC_EXT or info.file_size > MAX_MEMBER:
                    res.append((name, None, ext or "other"))
                    continue
                out_dir.mkdir(parents=True, exist_ok=True)
                dst = out_dir / f"{i}.{ext}"
                dst.write_bytes(z.read(info))
                res.append((name, dst, ext))
    except (zipfile.BadZipFile, OSError, RuntimeError) as e:
        res.append((f"!zip_error {type(e).__name__}", None, "zip_error"))
    return res


def pdf_check(path):
    """(상태, 쪽수, 글자 수, 앞부분 텍스트). 상태: text / scan / encrypted / broken"""
    try:
        with fitz.open(path) as d:
            if d.needs_pass:
                return "encrypted", d.page_count, 0, ""
            n, total, head = d.page_count, 0, []
            for i, page in enumerate(d):
                t = page.get_text()
                total += len(re.sub(r"\s+", "", t))
                if i < HEAD_PAGES:
                    head.append(t)
            state = "text" if n and total / n >= SCAN_CPP else "scan"
            return state, n, total, " ".join(head)[:HEAD_CHARS]
    except Exception:
        return "broken", 0, 0, ""


def hwpx_text(path):
    """hwpx(zip+XML) 본문 앞부분. 태그만 걷어낸다."""
    try:
        with zipfile.ZipFile(path) as z:
            secs = sorted(n for n in z.namelist() if re.match(r"Contents/section\d+\.xml", n))
            txt = " ".join(re.sub(r"<[^>]+>", " ", z.read(s).decode("utf-8", "ignore")) for s in secs[:2])
            return re.sub(r"\s+", " ", txt)[:HEAD_CHARS]
    except Exception:
        return ""


def main():
    ap = argparse.ArgumentParser(description="3단계-3 문서 정리")
    ap.add_argument("--data", type=Path, default=common.DATA, help="테스트용 data 경로")
    D = ap.parse_args().data
    files, unz = D / "archive" / "s2_attachments" / "docs" / "files", D / "archive" / "s2_attachments" / "docs" / "unzipped"

    pol = {}
    with open(D / "01_api" / "policies_scoped.jsonl", encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            pol[d["plcyNo"]] = d
    with open(D / "archive" / "s2_attachments" / "attach_queue.csv", encoding="utf-8") as f:
        queue = {r["att_id"]: r for r in csv.DictReader(f)}
    log = {}
    with open(D / "archive" / "s2_attachments" / "attach_log.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            log[r["att_id"]] = r                      # 마지막 기록이 최신

    # ── 문서 목록 만들기 ──
    docs = []
    for att, lg in log.items():
        if lg["status"] != "ok":
            continue
        q = queue[att]
        path = D / lg["saved"]
        kind = lg["real_type"]
        if kind == "ole":                             # 08 초기 규칙으로 저장된 것: 파일명으로 다시 판정
            kind = "hwp" if ".hwp" in lg["filename"].lower() else "ole"
        if kind == "zip":
            for name, dst, ext in unzip(path, unz / att):
                docs.append({"att_id": att, "member": name, "type": ext, "path": dst, "filename": name, "q": q})
        else:
            docs.append({"att_id": att, "member": "", "type": kind, "path": path, "filename": lg["filename"], "q": q})

    inv, by_pol = [], defaultdict(list)
    for i, d in enumerate(docs):
        pages = chars = ""
        state, head = "", ""
        if d["type"] == "pdf" and d["path"]:
            state, pages, chars, head = pdf_check(d["path"])
        elif d["type"] == "hwpx" and d["path"]:
            head = hwpx_text(d["path"])
            state = "text" if head else "unreadable"
        elif d["type"] == "hwp":
            state = "name_only"
        plcy = [p for p in d["q"]["plcyNos"].split("|") if p in pol]
        rels = {p: name_match([pol[p]["plcyNm"]], f"{d['filename']} {head}") for p in plcy}
        row = {"doc_id": f"{d['att_id']}-{i}", "att_id": d["att_id"], "member": d["member"], "type": d["type"],
               "state": state, "pages": pages, "chars": chars, "filename": d["filename"][:120],
               "path": (d["path"].relative_to(D).as_posix() if d["path"] else ""),
               "plcyNos": "|".join(plcy), "rel_max": max(rels.values(), default=0)}
        inv.append(row)
        for p in plcy:
            by_pol[p].append((row, rels[p]))

    # ── 정책 분류 ──
    base = {p for q in queue.values() for p in q["plcyNos"].split("|") if p in pol}   # 첨부 후보가 있던 정책
    prow = []
    for p in sorted(base):
        ds = by_pol.get(p, [])
        n_a = sum(r["type"] == "pdf" and r["state"] == "text" and rel >= REL for r, rel in ds)
        n_b = sum(r["type"] == "pdf" and r["state"] == "text" and rel < REL for r, rel in ds)
        n_c = sum(r["type"] == "pdf" and r["state"] in ("scan", "encrypted", "broken") for r, rel in ds)
        n_h = sum(r["type"] in ("hwp", "hwpx") for r, rel in ds)
        n_hr = sum(r["type"] in ("hwp", "hwpx") and rel >= REL for r, rel in ds)
        cat = "A" if n_a else "B" if n_b else "C" if n_c else "D" if n_h else "E"
        prow.append({"plcyNo": p, "plcyNm": pol[p]["plcyNm"], "scope": pol[p].get("scope", ""), "category": cat,
                     "n_pdf_rel": n_a, "n_pdf_lowrel": n_b, "n_pdf_scan": n_c, "n_hwp": n_h, "n_hwp_rel": n_hr,
                     "doc_ids": "|".join(r["doc_id"] for r, _ in ds)})

    for name, rows in (("doc_inventory.csv", inv), ("doc_policies.csv", prow)):
        with open(D / "archive" / "s2_attachments" / name, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()) if rows else ["empty"])
            w.writeheader()
            w.writerows(rows)

    # ── 요약 ──
    L = []
    L.append("# 3단계 문서 정리 요약 (09)\n")
    n_doc = sum(r["type"] in DOC_EXT for r in inv)
    L.append(f"- 받은 첨부(ok) {sum(l['status'] == 'ok' for l in log.values())}개 → 문서(pdf·hwp·hwpx) {n_doc}개 "
             f"(zip 풀기 포함, 문서 아닌 zip 내용 {len(inv) - n_doc}개 제외)")
    L.append("- 문서 형식·상태: " + ", ".join(f"{k} {v}" for k, v in
                                        Counter(f"{r['type']}:{r['state'] or '-'}" for r in inv).most_common()))
    pdf_rel = [r for r in inv if r["type"] == "pdf" and r["state"] == "text"]
    L.append(f"- 텍스트 PDF {len(pdf_rel)}개 중 정책 관련(rel≥{REL}) {sum(r['rel_max'] >= REL for r in pdf_rel)}개\n")
    L.append("## 정책 분류 (첨부 후보가 있던 정책 기준)\n")
    L.append("| 분류 | " + " | ".join(SCOPES) + " | 합계 |")
    L.append("|---|" + "---|" * (len(SCOPES) + 1))
    for c, label in CATS.items():
        cnt = Counter(r["scope"] for r in prow if r["category"] == c)
        L.append(f"| {c} {label} | " + " | ".join(str(cnt[s]) for s in SCOPES) + f" | {sum(cnt.values())} |")
    tot = Counter(r["scope"] for r in prow)
    L.append("| 합계 | " + " | ".join(str(tot[s]) for s in SCOPES) + f" | {len(prow)} |\n")
    hw = [r for r in prow if r["category"] in ("B", "C", "D", "E") and r["n_hwp_rel"]]
    L.append(f"- HWP를 추가하면 A에 더해지는 정책(관련 HWP 보유, A 아님): {len(hw)}개 "
             f"→ PDF(A) {sum(r['category'] == 'A' for r in prow)} + HWP {len(hw)}")
    text = "\n".join(L)
    (D / "archive" / "s2_attachments" / "docs_summary.md").write_text(text + "\n", encoding="utf-8")
    print(text)
    print(f"\n저장: doc_inventory.csv, doc_policies.csv, docs_summary.md")


if __name__ == "__main__":
    main()
