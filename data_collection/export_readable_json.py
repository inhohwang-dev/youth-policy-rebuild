"""온통청년 정책 JSON을 사람이 읽기 쉬운 형태로 내보낸다 (원본은 건드리지 않음).

입력: data/collection/01_api/policies_scoped.jsonl (서울 범위 정책), data/collection/archive/s6_old_corpus/corpus/manifest.csv
출력: data/collection/01_api/policies_scoped_readable.json  (전체)
      data/collection/01_api/policies_corpus_readable.json  (코퍼스 정책만, corpus 순서 + 연결 문서 목록)

- 필드명을 한글로 바꾸고 묶음(기본/신청기간/사업기간/대상·자격/지원/신청방법/기관/링크/기타)으로 정리
- 신청·사업기간 코드는 뜻을 붙임. 뜻은 공식 코드표가 아니라 데이터로 추정한 값 (HANDOFF_04)
- 그 밖의 코드(혼인·소득·전공 등)는 뜻을 확인하지 못해 원래 값 그대로 둠
실행: python data_collection/export_readable_json.py
※ policies_corpus_readable.json은 옛 코퍼스(정책 41 / PDF 68, archive/s6_old_corpus) 기준이라 사용하지 않는다(2026-12-13 삭제 결정).
  최종 36개 정책의 읽기용 파일은 18번이 만드는 policies_final_corpus_readable.json이다.
"""
import csv
import json
from datetime import date
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data" / "collection"  # 2026-12-13 구조 재설계로 이동
SRC = DATA / "01_api" / "policies_scoped.jsonl"
MANIFEST = DATA / "archive" / "s6_old_corpus" / "corpus" / "manifest.csv"

APLY = {"0057001": "특정기간", "0057002": "상시", "0057003": "마감"}
BIZ = {"0056001": "특정기간", "0056002": "기타"}
NOTE = "신청기간·사업기간 코드의 뜻은 공식 코드표가 아니라 데이터로 추정한 값 (HANDOFF_04)"


def s(v):
    return v.strip() if isinstance(v, str) else v


def code(v, table):
    v = s(v)
    return f"{table[v]} ({v})" if v in table else v


def readable(d):
    return {
        "기본정보": {
            "정책번호": d["plcyNo"], "정책명": s(d["plcyNm"]), "키워드": s(d["plcyKywdNm"]),
            "분류": f"{s(d['lclsfNm'])} > {s(d['mclsfNm'])}", "범위(scope)": d.get("scope"),
            "설명": s(d["plcyExplnCn"]),
        },
        "신청기간": {"구분": code(d["aplyPrdSeCd"], APLY), "기간": s(d["aplyYmd"])},
        "사업기간": {"구분": code(d["bizPrdSeCd"], BIZ), "시작": s(d["bizPrdBgngYmd"]),
                  "종료": s(d["bizPrdEndYmd"]), "기타": s(d["bizPrdEtcCn"])},
        "대상·자격": {
            "최소나이": d["sprtTrgtMinAge"], "최대나이": d["sprtTrgtMaxAge"], "나이제한여부": d["sprtTrgtAgeLmtYn"],
            "소득조건코드": d["earnCndSeCd"], "소득최소": d["earnMinAmt"], "소득최대": d["earnMaxAmt"],
            "소득기타": s(d["earnEtcCn"]), "추가자격": s(d["addAplyQlfcCndCn"]),
            "참여제한대상": s(d["ptcpPrpTrgtCn"]), "혼인상태코드": d["mrgSttsCd"],
            "학력코드": d["schoolCd"], "전공코드": d["plcyMajorCd"], "취업상태코드": d["jobCd"],
            "특화분야코드": d["sbizCd"], "지역코드(zipCd)": d["zipCd"],
        },
        "지원": {"지원내용": s(d["plcySprtCn"]), "지원규모제한여부": d["sprtSclLmtYn"],
               "지원규모(명)": d["sprtSclCnt"], "선착순여부": d["sprtArvlSeqYn"]},
        "신청방법": {"신청방법": s(d["plcyAplyMthdCn"]), "심사방법": s(d["srngMthdCn"]),
                 "제출서류": s(d["sbmsnDcmntCn"])},
        "기관": {"주관기관": s(d["sprvsnInstCdNm"]), "주관담당": s(d["sprvsnInstPicNm"]),
               "운영기관": s(d["operInstCdNm"]), "운영담당": s(d["operInstPicNm"]),
               "등록기관": s(d["rgtrInstCdNm"]), "등록상위기관": s(d["rgtrUpInstCdNm"]),
               "등록최상위기관": s(d["rgtrHghrkInstCdNm"])},
        "링크": {"신청URL": s(d["aplyUrlAddr"]), "참고URL1": s(d["refUrlAddr1"]), "참고URL2": s(d["refUrlAddr2"])},
        "기타": {"기타사항": s(d["etcMttrCn"]), "최초등록": d["frstRegDt"], "최종수정": d["lastMdfcnDt"],
               "조회수": d["inqCnt"]},
    }


def dump(path, policies, desc):
    out = {"설명": desc, "주의": NOTE, "생성일": date.today().isoformat(), "정책수": len(policies), "정책": policies}
    path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[출력] {path.relative_to(DATA.parent)}  정책 {len(policies)}개  {path.stat().st_size/1e6:.1f}MB")


def main():
    rows = [json.loads(l) for l in SRC.read_text(encoding="utf-8").splitlines() if l.strip()]
    by_no = {r["plcyNo"]: r for r in rows}
    dump(DATA / "01_api" / "policies_scoped_readable.json", [readable(r) for r in rows],
         "서울 범위 온통청년 정책 전체 (policies_scoped.jsonl)")

    with open(MANIFEST, encoding="utf-8-sig", newline="") as f:
        man = list(csv.DictReader(f))
    corpus, order = {}, []
    for m in man:
        k = m["policy_seq"]
        if k not in corpus:
            r = readable(by_no[m["plcyNo"]])
            corpus[k] = {"corpus_정책번호": int(k), **r, "코퍼스_문서": []}
            order.append(k)
        corpus[k]["코퍼스_문서"].append({"파일": m["corpus_file"], "종류": m["doc_kind"],
                                      "연도": m["doc_year"], "doc_period": m["doc_period"]})
    dump(DATA / "01_api" / "policies_corpus_readable.json", [corpus[k] for k in order],
         "코퍼스(data/corpus) 정책만, corpus 번호 순 + 연결된 문서 목록")


if __name__ == "__main__":
    main()
