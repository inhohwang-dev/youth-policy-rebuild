"""최종 코퍼스(36개 정책 / PDF 53개)를 data/raw/로 만든다. 여러 번 실행해도 같은 결과.

입력
  data/collection/03_corpus_review/review_list.csv      확정 목록의 단일 출처 (최종확정=Y)
  data/collection/03_corpus_review/review_to_plcyno.csv  검토번호 -> 정책번호·사본 여부 (일상돌봄 공유 문서는 2행)
  data/collection/03_corpus_review/*.pdf                 확정 PDF (건드리지 않고 복사만)
  data/collection/01_api/policies_scoped.jsonl           온통청년 API 원본 (서울 범위 669건)
출력
  data/raw/pdf/                  새 번호로 이름을 바꾼 PDF 53개
  data/raw/metadata/policies.csv 정책 36행 (API 필드 40 + 계산 필드 8 + policy_id)
  data/raw/metadata/documents.csv 문서 x 정책 54행
  data/collection/01_api/policies_final_corpus.jsonl        36개 정책 API 원본 (검토 번호 순)
  data/collection/01_api/policies_final_corpus_readable.json 읽기용 (코드 -> 한글 이름) + 확정 문서 목록
스키마·필드 근거: docs/METADATA_SCHEMA.md / 코드표: docs/API_CODE_TABLE.md
실행: python data_collection/18_build_corpus.py
"""
import csv
import hashlib
import json
import re
import shutil
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import API, CORPUS_REVIEW, DATA, RAW, SRC  # noqa: E402
sys.path.insert(0, str(SRC))
from youth_rag.metadata.code_table import to_name  # noqa: E402
from export_readable_json import readable  # noqa: E402

OUT = RAW / "metadata"
PDF_OUT = RAW / "pdf"
AS_OF = "20260630"          # 검색 기준일 (COLLECTION_CRITERIA T4)
API_COLLECTED = "20261115"  # 온통청년 API 수집일

# 분야 순서 (정책 번호 매김용)
CATEGORY_ORDER = ["일자리", "교육･직업훈련", "금융･복지･문화", "주거"]
CORE_KINDS = {"공고", "정정공고", "안내문", "지침", "매뉴얼", "지침·매뉴얼"}
SUB_KINDS = {"보도자료", "FAQ", "Q&A"}

# JSON-PDF 불일치가 현재 코퍼스 문서로 확인된 정책 (HANDOFF_13·14)
META_CONFLICT = {
    "20260930005400113743": "기상기후: JSON 신청기간 1/1~12/31, 공고 PDF는 4~5월 모집",
}

# 사본(D8)의 원 작성기관 — review_list.csv 'AI판정·사유' 칸의 원본 조사 기록
COPY_AUTHOR = {
    "25-1": "한국산업인력공단",
    "28-1": "외교부",
    "29-1": "한국장학재단",
    "43-1": "과학기술정보통신부·한국인터넷진흥원",
    "44-1": "국토교통과학기술진흥원",
    "45-1": "서울미래인재재단",
    "46-1": "서울미래인재재단",
    "47-1": "서울특별시",
}

# policies.csv 열: 앞 40개는 API 필드(역할은 METADATA_SCHEMA.md), 코드 필드는 한글 이름으로 바꿈
API_FIELDS = [
    # hard
    "plcyNo", "lclsfNm", "scope",
    # soft
    "mclsfNm", "plcyKywdNm", "aplyPrdSeCd", "aplyYmd", "bizPrdSeCd", "bizPrdBgngYmd", "bizPrdEndYmd",
    "sprtTrgtMinAge", "sprtTrgtMaxAge", "sprtTrgtAgeLmtYn", "earnCndSeCd", "sprtArvlSeqYn",
    "mrgSttsCd", "jobCd", "schoolCd", "plcyMajorCd", "sbizCd", "plcyPvsnMthdCd",
    # 답변·카드
    "plcyNm", "plcyExplnCn", "plcySprtCn", "sprvsnInstCdNm", "operInstCdNm", "aplyUrlAddr",
    "refUrlAddr1", "refUrlAddr2", "bizPrdEtcCn", "plcyAplyMthdCn", "srngMthdCn", "sbmsnDcmntCn",
    "etcMttrCn", "addAplyQlfcCndCn", "ptcpPrpTrgtCn", "earnEtcCn", "sprtSclCnt",
    # 추적
    "frstRegDt", "lastMdfcnDt",
]
CODE_FIELDS = ["aplyPrdSeCd", "bizPrdSeCd", "earnCndSeCd", "mrgSttsCd", "jobCd", "schoolCd",
               "plcyMajorCd", "sbizCd", "plcyPvsnMthdCd"]
CALC_FIELDS = ["age_min", "age_max", "apply_start", "apply_end", "apply_status_asof",
               "meta_conflict", "as_of", "api_collected"]
DOC_FIELDS = ["doc_id", "policy_id", "plcyNo", "review_no", "version", "version_status", "doc_role",
              "doc_kind", "file", "original_title", "pages", "source_url", "is_copy", "author_org",
              "host_site", "md5"]


def s(v):
    return v.strip() if isinstance(v, str) else ("" if v is None else str(v))


def dedup_list(v):
    """'교육･직업훈련,교육･직업훈련' -> '교육･직업훈련', 'A ,B' -> 'A,B'"""
    out = []
    for x in s(v).split(","):
        x = x.strip()
        if x and x not in out:
            out.append(x)
    return ",".join(out)


def md5(path):
    return hashlib.md5(path.read_bytes()).hexdigest()


def page_count(path):
    try:
        import fitz  # pymupdf (requirements.txt)
        with fitz.open(path) as d:
            return d.page_count
    except ImportError:
        from pypdf import PdfReader
        return len(PdfReader(str(path)).pages)


def sort_name(name):
    """정책명 가나다 정렬용: 앞의 '(부처)'와 연도 숫자는 무시"""
    return re.sub(r"^(\([^)]*\)\s*|\d{4}\s*)+", "", name)


def age(v):
    v = s(v)
    return "" if v in ("", "0") else v


def calc(d):
    lo, hi = s(d["sprtTrgtMinAge"]), s(d["sprtTrgtMaxAge"])
    m = re.match(r"(\d{8})\s*~\s*(\d{8})", s(d["aplyYmd"]))
    start, end = (m.group(1), m.group(2)) if m else ("", "")
    seg = s(d["aplyPrdSeCd"])
    if d["plcyNo"] in META_CONFLICT:
        status = "불확실"
    elif seg == "0057002":
        status = "가능"
    elif seg == "0057003":
        status = "마감"
    elif start and end:
        status = "가능" if start <= AS_OF <= end else ("마감" if AS_OF > end else "예정")
    else:
        status = "불확실"
    return {
        # 0~0은 '제한 없음'으로 보고 빈 값 (원값은 sprtTrgtMinAge/MaxAge에 남음)
        "age_min": "" if (lo in ("", "0") and hi in ("", "0")) else age(lo),
        "age_max": "" if (lo in ("", "0") and hi in ("", "0")) else age(hi),
        "apply_start": start, "apply_end": end, "apply_status_asof": status,
        "meta_conflict": "Y" if d["plcyNo"] in META_CONFLICT else "N",
        "as_of": AS_OF, "api_collected": API_COLLECTED,
    }


def write_csv(path, fields, rows):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    print(f"[출력] {path.relative_to(DATA.parent)}  {len(rows)}행")


def main():
    with open(CORPUS_REVIEW / "review_list.csv", encoding="utf-8-sig", newline="") as f:
        review = {r["번호"]: r for r in csv.DictReader(f) if r["최종확정"].strip() == "Y"}
    with open(CORPUS_REVIEW / "review_to_plcyno.csv", encoding="utf-8-sig", newline="") as f:
        link = list(csv.DictReader(f))
    api = {}
    for line in (API / "policies_scoped.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            d = json.loads(line)
            api[d["plcyNo"]] = d

    # 1) 정책 순서: 검토 번호 순(대응표 순서) / 새 번호: 분야 -> 정책명
    review_order = list(dict.fromkeys(r["plcyNo"] for r in link))
    pol = {p: api[p] for p in review_order}
    cat = {p: dedup_list(pol[p]["lclsfNm"]) for p in pol}
    numbered = sorted(pol, key=lambda p: (CATEGORY_ORDER.index(cat[p]), sort_name(s(pol[p]["plcyNm"]))))
    pid = {p: f"P{i:02d}" for i, p in enumerate(numbered, 1)}

    # 2) 문서: 검토번호별 정책 묶기 (공유 문서는 정책 2개)
    doc_pols = defaultdict(list)
    for r in link:
        doc_pols[r["review_no"]].append(r)
    assert set(doc_pols) == set(review), "review_to_plcyno.csv와 확정 목록이 다름"

    PDF_OUT.mkdir(parents=True, exist_ok=True)
    # 재실행 시 같은 이름은 덮어쓴다(지우지 않음). 이름이 바뀌어 남은 파일은 verify()에서 '파일 53' 검사로 걸린다

    docs = []
    for no, rows in doc_pols.items():
        r = review[no]
        ids = sorted(pid[x["plcyNo"]] for x in rows)
        suffix = no.rsplit("-", 1)[1]
        doc_id = "·".join([ids[0]] + [i[1:] for i in ids[1:]]) + f"-{suffix}"  # P15·16-1
        kind = s(r["사람_종류"]) or s(r["종류(AI)"])
        short = r["파일명"].split("_")[2]
        new_name = f"{doc_id}_{short}_{kind}_{s(r['연도'])}.pdf"
        src = CORPUS_REVIEW / r["파일명"]
        dst = PDF_OUT / new_name
        shutil.copy2(src, dst)
        h = md5(dst)
        assert h.startswith(s(r["md5"])), f"md5 불일치: {no}"
        copy = rows[0]["is_copy"] == "Y"
        for x in rows:
            p = x["plcyNo"]
            docs.append({
                "doc_id": doc_id, "policy_id": pid[p], "plcyNo": p, "review_no": no,
                "version": s(r["연도"]), "version_status": "",
                "doc_role": "보조" if kind in SUB_KINDS else "핵심", "doc_kind": kind,
                "file": new_name, "original_title": s(r["원문제목"]), "pages": page_count(dst),
                "source_url": s(r["출처URL"]), "is_copy": "Y" if copy else "N",
                "author_org": COPY_AUTHOR[no] if copy else s(pol[p]["sprvsnInstCdNm"]),  # 사본 외에는 API 주관기관명(문서 작성기관 미검증)
                "host_site": urlparse(s(r["출처URL"])).hostname or "", "md5": h,
            })
    # 3) 버전: 정책 안 최대 연도 = latest
    top = defaultdict(str)
    for d in docs:
        top[d["plcyNo"]] = max(top[d["plcyNo"]], d["version"])
    for d in docs:
        d["version_status"] = "latest" if d["version"] == top[d["plcyNo"]] else "past"
    docs.sort(key=lambda d: (d["policy_id"], d["doc_id"]))

    # 4) 정책 표
    policies = []
    for p in numbered:
        d = pol[p]
        row = {"policy_id": pid[p]}
        for k in API_FIELDS:
            v = s(d.get(k))
            if k in CODE_FIELDS:
                v = to_name(k, v)
            elif k in ("lclsfNm", "mclsfNm"):
                v = dedup_list(v)
            row[k] = v
        row.update(calc(d))
        policies.append(row)

    write_csv(OUT / "policies.csv", ["policy_id"] + API_FIELDS + CALC_FIELDS, policies)
    write_csv(OUT / "documents.csv", DOC_FIELDS, docs)

    # 5) API 원본(검토 번호 순)과 읽기용
    with open(API / "policies_final_corpus.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for p in review_order:
            f.write(json.dumps(pol[p], ensure_ascii=False) + "\n")
    print(f"[출력] {(API / 'policies_final_corpus.jsonl').relative_to(DATA.parent)}  {len(review_order)}행")

    by_pol = defaultdict(list)
    for d in docs:
        by_pol[d["plcyNo"]].append(d)
    readable_list = []
    for p in review_order:
        d = pol[p]
        x = readable(d)
        x["신청기간"]["구분"] = to_name("aplyPrdSeCd", d["aplyPrdSeCd"])
        x["사업기간"]["구분"] = to_name("bizPrdSeCd", d["bizPrdSeCd"])
        q = x["대상·자격"]
        for label, k in [("소득조건", "earnCndSeCd"), ("혼인상태", "mrgSttsCd"), ("학력", "schoolCd"),
                         ("전공", "plcyMajorCd"), ("취업상태", "jobCd"), ("특화분야", "sbizCd")]:
            q.pop(label + "코드", None)
            q[label] = to_name(k, d[k])
        x["지원"]["제공방법"] = to_name("plcyPvsnMthdCd", d["plcyPvsnMthdCd"])
        readable_list.append({"policy_id": pid[p], "분야": cat[p], **x, "계산": calc(d),
                              "확정_문서": [{k: v for k, v in doc.items() if k not in ("plcyNo",)}
                                          for doc in by_pol[p]]})
    out = {
        "설명": "최종 코퍼스 36개 정책의 온통청년 API 정보(읽기용) + 정책별 확정 문서. 순서는 검토 번호 순",
        "주의": "코드 뜻은 docs/API_CODE_TABLE.md (공식 원문 아님, 837건 대조 검증) / 검색 기준일 2026-06-30 / API 수집일 2026-11-15",
        "생성": "data_collection/18_build_corpus.py", "생성일": date.today().isoformat(),
        "정책수": len(readable_list), "문서수": len({d["doc_id"] for d in docs}), "정책": readable_list,
    }
    rp = API / "policies_final_corpus_readable.json"
    rp.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[출력] {rp.relative_to(DATA.parent)}")

    verify(policies, docs, review)


def verify(policies, docs, review):
    files = {d["doc_id"] for d in docs}
    per_pol = defaultdict(int)
    for d in docs:
        per_pol[d["plcyNo"]] += 1
    cats = defaultdict(int)
    for p in policies:
        cats[p["lclsfNm"]] += 1
    checks = {
        "정책 36개": len(policies) == 36,
        "문서행 54 / 파일 53": len(docs) == 54 and len(files) == 53 == len(list(PDF_OUT.glob("*.pdf"))),
        "정책당 문서 <= 3": max(per_pol.values()) <= 3,
        "분야 10/10/10/6": sorted(cats.values()) == [6, 10, 10, 10],
        "past 8개": sum(d["version_status"] == "past" for d in docs) == 8,
        "신청상태 가능/불확실만": {p["apply_status_asof"] for p in policies} <= {"가능", "불확실"},
        "사본 8개": len({d["doc_id"] for d in docs if d["is_copy"] == "Y"}) == 8,
    }
    sub_human = {n for n, r in review.items() if r["사람_판정(채택/제외/보조)"].strip() == "보조"}
    sub_rule = {d["review_no"] for d in docs if d["doc_role"] == "보조"}
    checks["보조 문서 = 사람 판정 보조"] = sub_human == sub_rule
    page_diff = [(d["review_no"], review[d["review_no"]]["쪽수"], d["pages"]) for d in docs
                 if s(review[d["review_no"]]["쪽수"]) and int(review[d["review_no"]]["쪽수"]) != d["pages"]]
    checks["쪽수(검토표 기록분) 일치"] = not page_diff
    extra = sorted(f.name for f in PDF_OUT.glob("*.pdf") if f.name not in {d["file"] for d in docs})
    checks["pdf/에 목록 밖 파일 없음"] = not extra
    if extra:
        print("  목록 밖 파일(이전 실행 잔여, 직접 삭제 필요):", extra)
    for k, ok in checks.items():
        print(f"  {'OK ' if ok else 'NG '} {k}")
    if page_diff:
        print("  쪽수 차이:", page_diff)
    if sub_human != sub_rule:
        print("  보조 차이: 사람만", sub_human - sub_rule, "/ 규칙만", sub_rule - sub_human)
    print("  분야:", dict(cats))
    print("  신청상태:", {k: sum(p["apply_status_asof"] == k for p in policies) for k in ("가능", "불확실")})


if __name__ == "__main__":
    main()
