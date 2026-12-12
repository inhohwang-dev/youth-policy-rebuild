"""4단계 준비: 시행 중 정책 목록 고정 (오프라인, API·네트워크 호출 없음).

시행 중 판정 (기준일 = 실행일, --date로 바꿀 수 있음)
- 상시(aplyPrdSeCd=0057002): 시행 중. 단 사업 종료일(bizPrdEndYmd)이 기준일보다 앞이면 제외
- 특정기간(0057001): 신청 기간(aplyYmd 첫 날짜 ~ 마지막 날짜) 안에 기준일이 있으면 시행 중
- 마감(0057003)·그 밖: 제외
  ※ 코드 의미는 데이터로 추정한 것이다. 아래 '코드 근거' 출력으로 확인한다.

정부 내부 과제형 제외 (청년이 신청·참여하는 사업이 아니라 공고문이 없고, '지금 신청할 수 있는 정책' 목적과 맞지 않음)
- 중분류 '정책인프라구축': 일괄 제외 (222건 중 13건 모두 내부 과제임을 확인, 2026-11-26)
- 그 밖에 사람이 확인한 내부 과제: EXCLUDE_MANUAL (정책번호 + 사유)

개인 대상이 아닌 정책 제외 (서비스 목적: 청년 개인이 직접 신청·이용하고 혜택을 받는 정책만)
- 기관 대상(대학·기업·사업주 지원)과 신청 절차 없는 일반 공공서비스: EXCLUDE_NOT_PERSONAL
- 시범 표본 26건: EXCLUDE_NOT_PERSONAL (2026-11-26, AI 분류 → 사용자 확정)
- 나머지 대상: 12번 검토표 data/collection/02_targets/personal_review.csv (2026-11-30, 규칙 1차 분류 → 클로드 판정, 사람 검토 생략)
  사람_판정이 있으면 그것을, 없으면 AI_판정을 쓴다. '개인'이 아니면(기관·일반서비스·내부과제·시행전) 제외
  ※ 검토표는 현재 대상(pilot=0)으로 만든 것이므로, 12를 다시 실행하기 전에 이 스크립트를 먼저 돌리면 안 된다(아래 순서)
     순서: 10 → 12 → (판정) → 10 다시 실행. 판정된 정책은 대상에서 빠져도 검토표에 판정이 남는다

시범 표본: 이전 active_targets.csv의 pilot=1을 그대로 유지한다 (시범 결과와 이어지게).
           이전 파일이 없거나 --resample이면 seed로 새로 뽑는다.

입력: data/collection/01_api/policies_scoped.jsonl, data/collection/archive/s2_attachments/doc_policies.csv, data/collection/archive/s1_link_survey/link_classified.csv, (있으면) data/collection/02_targets/active_targets.csv
출력: data/collection/02_targets/active_targets.csv    (대상 정책 1행, pilot=1 은 시범 탐색 대상)
      data/collection/02_targets/excluded_targets.csv  (시행 중이지만 내부 과제형이라 뺀 정책과 사유)
"""
import argparse, csv, json, random, re
from collections import Counter
from datetime import date
from common import DATA

ap = argparse.ArgumentParser()
ap.add_argument("--date", default=date.today().strftime("%Y%m%d"), help="기준일 YYYYMMDD")
ap.add_argument("--pilot", type=int, default=30, help="시범 탐색 표본 수")
ap.add_argument("--seed", type=int, default=42)
ap.add_argument("--resample", action="store_true", help="이전 시범 표본을 버리고 새로 뽑기")
args = ap.parse_args()
T = args.date

EXCLUDE_MCLSF = {"정책인프라구축"}
EXCLUDE_MANUAL = {   # 중분류 '청년참여' 중 내부 과제 (사용자 확정 2026-11-26)
    "20260918005400113455": "국무총리 간담회·관계장관회의 개최 — 정부 소통 과제",
    "20261016005400113974": "정책·제도 개선 활성화 — 부처 내부 개선 과제",
    "20260918005400113432": "조정위원회 내 전문위원회 설치 — 정부 조직 과제",
}


EXCLUDE_NOT_PERSONAL = {   # 시범 26건 분류 결과 (사용자 확정 2026-11-26)
    "20260930005400113745": "기관 대상: 대학 AI·SW 교육체계 지원 (AI·SW중심대학)",
    "20260406005400112497": "기관 대상: 지원대상이 전문대학 (직업계고-전문대학 연계)",
    "20260918005400113444": "기관 대상: 대학 R&D 센터 지원 (수산업 전문인력양성)",
    "20261010005400113932": "기관 대상: 사업주 장려금 (유연근무 확대)",
    "20261019005400114057": "기관 대상: 중소기업 맞춤 교육과정 운영, 청년 대상 아님 (재직자 AI 특화과정)",
    "20260930005400113730": "일반 공공서비스: 전 국민 상담전화, 신청 절차 없음 (자살예방상담전화)",
    "20260921005400113466": "일반 공공서비스: 주거정보 포털, 신청 절차 없음 (마이홈포털)",
    "20250518005400110849": "기관 대상: 자격시험 운영 사업, 청년 지원 내용 없음 (맞춤형화장품조제관리사)",
    # T3 변경(2026-11-30, 사용자 확정): 신청 주체가 기업·기관뿐이거나 청년 창업기업·기관 채용형 정책 제외. docs/COLLECTION_CRITERIA.md
    "20261021005400214166": "T3 기업·기관 신청 제외 — 기업만 (2026 서울형 강소기업 육성 지원)",
    "20261001005400113794": "T3 기업·기관 신청 제외 — 기업만 (게임사 프로젝트 현장교육 프로그램)",
    "20260922005400113543": "T3 기업·기관 신청 제외 — 기업만 (식품·외식기업 청년 인턴십)",
    "20260921005400113480": "T3 기업·기관 신청 제외 — 기업만 (직장인 든든한 한끼)",
    "20260911005400113406": "T3 기업·기관 신청 제외 — 기관(대학)만 (대학생 천원의 아침밥 지원 확대)",
    "20261001005400113753": "T3 기업·기관 신청 제외 — 청년 창업기업 대상(신청 주체가 사업자) (청년 창업기업 정기 세무조사 유예 우대)",
    "20260923005400113580": "T3 기업·기관 신청 제외 — 청년 창업기업 대상(신청 주체가 사업자) (신산업 분야 청년창업기업 세제 지원)",
    "20260923005400113570": "T3 기업·기관 신청 제외 — 청년 창업기업 대상(신청 주체가 사업자) (유망청년창업기업 보증 지원)",
    "20261011005400113933": "T3 기업·기관 신청 제외 — 기관 선정 후 청년은 채용으로 참여 (프로스포츠 인턴십 지원)",
    "20260922005400113520": "T3 기업·기관 신청 제외 — 기관 선정 후 청년은 채용으로 참여 (공예청년 인턴십 지원사업)",
    "20260930005400113733": "T3 기업·기관 신청 제외 — 기관 선정 후 청년은 채용으로 참여 (청년 신체건강관리 지원(지역사회서비스 청년사업단))",
    "20260317005400112169": "T3 기업·기관 신청 제외 — 기관 선정 후 청년은 채용으로 참여 (2026년 매장유산 미정리유물 보존 및 활용사업)",
}


def load_review():
    """12번 검토표(personal_review.csv)의 판정. 사람_판정이 있으면 사람, 없으면 AI_판정을 쓴다.
    반환: {정책번호: (판정, 사유, 출처)}. 파일이 없으면 빈 dict (시범 분류만 적용)"""
    p = DATA / "02_targets" / "personal_review.csv"
    if not p.exists():
        return {}
    out = {}
    with open(p, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            human = (r.get("사람_판정(개인/기관/일반서비스)") or "").strip()
            if human:
                out[r["plcyNo"]] = (human, (r.get("사람_사유") or "").strip(), "사람")
            elif (r.get("AI_판정") or "").strip():
                out[r["plcyNo"]] = (r["AI_판정"].strip(), (r.get("AI_사유") or "").strip(), "AI")
    return out


REVIEW = load_review()


def internal(r):
    """대상에서 뺄 정책이면 사유, 아니면 빈 문자열 (내부 과제형 + 개인 대상 아님)"""
    if r["plcyNo"] in EXCLUDE_NOT_PERSONAL:
        return "개인 대상 아님: " + EXCLUDE_NOT_PERSONAL[r["plcyNo"]]
    v = REVIEW.get(r["plcyNo"])
    if v and v[0] != "개인":
        return f"검토표({v[2]}): {v[0]} — {v[1]}"
    if r["plcyNo"] in EXCLUDE_MANUAL:
        return "수동: " + EXCLUDE_MANUAL[r["plcyNo"]]
    m = {x.strip() for x in (r.get("mclsfNm") or "").split(",")}
    if m & EXCLUDE_MCLSF:
        return "중분류: " + ",".join(sorted(m & EXCLUDE_MCLSF))
    return ""


pol = [json.loads(l) for l in (DATA / "01_api" / "policies_scoped.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]


def dates(s):
    return re.findall(r"\d{8}", s or "")


def status(r):
    code = r.get("aplyPrdSeCd")
    end = (r.get("bizPrdEndYmd") or "").strip()
    if code == "0057002":
        return "상시" if not end or end >= T else "상시_종료일지남"
    if code == "0057001":
        d = dates(r.get("aplyYmd"))
        if len(d) < 2:
            return "기간_날짜없음"
        return "신청중" if d[0] <= T <= d[-1] else "기간_지남"
    if code == "0057003":
        return "마감"
    return f"기타_{code}"


# 코드 근거: 코드별로 aplyYmd에 날짜가 있는 비율. 0057001만 날짜가 있어야 추정이 맞다
print(f"기준일 {T} / 전체 {len(pol)}건\n\n코드 근거 (aplyYmd 날짜 있음 비율)")
by_code = Counter(r.get("aplyPrdSeCd") for r in pol)
for code, n in sorted(by_code.items()):
    k = sum(1 for r in pol if r.get("aplyPrdSeCd") == code and len(dates(r.get("aplyYmd"))) >= 2)
    print(f"  {code}  {n:4d}건  날짜 있음 {k:4d} ({k / n:.0%})")

st = {r["plcyNo"]: status(r) for r in pol}
print("\n판정 결과")
for s, n in Counter(st.values()).most_common():
    print(f"  {s:14s} {n:4d}")

# 기존 수집 결과(09) 연결
cat = {}
with open(DATA / "archive" / "s2_attachments" / "doc_policies.csv", encoding="utf-8-sig") as f:
    for r in csv.DictReader(f):
        cat[r["plcyNo"]] = r["category"]

# 정책 링크의 페이지 유형(06 결과). 여러 링크 중 가장 좋은 것
RANK = {"정책전용": 3, "공용": 2, "무관": 1}
url_type = {}
with open(DATA / "archive" / "s1_link_survey" / "link_classified.csv", encoding="utf-8-sig") as f:
    for r in csv.DictReader(f):
        url_type[r["url"]] = r["page_type"] if r["status"] == "ok" else r["status"]


def best_link(r):
    urls = [(r.get(k) or "").strip() for k in ("aplyUrlAddr", "refUrlAddr1", "refUrlAddr2")]
    types = [url_type.get(u, "미조사") for u in urls if u]
    if not types:
        return "링크없음"
    return max(types, key=lambda t: RANK.get(t, 0))


live = [r for r in pol if st[r["plcyNo"]] in ("상시", "신청중")]
excluded = [r for r in live if internal(r)]
active = [r for r in live if not internal(r)]
print(f"\n시행 중 {len(live)}건 중 제외 {len(excluded)}건 (내부 과제형·개인 대상 아님) → 대상 {len(active)}건")
for r in excluded:
    print(f"  - {r.get('plcyNm', '')[:30]:30s} {internal(r)}")
with open(DATA / "02_targets" / "excluded_targets.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["plcyNo", "plcyNm", "scope", "status", "mclsfNm", "사유"])
    for r in excluded:
        w.writerow([r["plcyNo"], r.get("plcyNm", ""), r.get("scope", ""), st[r["plcyNo"]], r.get("mclsfNm", ""), internal(r)])

# 시범 표본: 이전 표본 유지 (빠진 정책은 표본에서도 빠짐)
prev = DATA / "02_targets" / "active_targets.csv"
old_pilot = set()
if prev.exists() and not args.resample:
    with open(prev, encoding="utf-8-sig") as f:
        old_pilot = {r["plcyNo"] for r in csv.DictReader(f) if r.get("pilot") == "1"}
if old_pilot:
    ids = {r["plcyNo"] for r in active}
    pilot = old_pilot & ids
    gone = {r["plcyNo"]: r for r in pol if r["plcyNo"] in old_pilot - ids}
    print(f"\n이전 시범 표본 {len(old_pilot)}건 유지 → 대상에 남은 {len(pilot)}건")
    for no, r in gone.items():
        why = internal(r) or st[no]
        print(f"  - 표본에서 빠짐: {r.get('plcyNm', '')[:30]:30s} ({why})")
else:
    rng = random.Random(args.seed)
    pilot = set(rng.sample([r["plcyNo"] for r in active], min(args.pilot, len(active))))

cols = ["plcyNo", "plcyNm", "scope", "status", "aplyYmd", "bizPrdEndYmd", "기관", "lclsfNm", "mclsfNm",
        "frstRegDt", "doc_category", "best_link", "pilot"]
with open(DATA / "02_targets" / "active_targets.csv", "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(cols)
    for r in active:
        inst = r.get("sprvsnInstCdNm") or r.get("operInstCdNm") or r.get("rgtrInstCdNm") or ""
        w.writerow([r["plcyNo"], r.get("plcyNm", ""), r.get("scope", ""), st[r["plcyNo"]],
                    r.get("aplyYmd", ""), r.get("bizPrdEndYmd", ""), inst,
                    r.get("lclsfNm", ""), r.get("mclsfNm", ""), (r.get("frstRegDt") or "")[:10],
                    cat.get(r["plcyNo"], "첨부후보없음"), best_link(r), int(r["plcyNo"] in pilot)])

print(f"\n대상 {len(active)}건 → data/active_targets.csv (제외 {len(excluded)}건 → data/excluded_targets.csv)")
for name, key in (("scope", lambda r: r.get("scope")),
                  ("기존 문서 분류", lambda r: cat.get(r["plcyNo"], "첨부후보없음")),
                  ("링크 상태", best_link)):
    c = Counter(key(r) for r in active)
    print(f"  {name}: " + ", ".join(f"{k} {v}" for k, v in c.most_common()))
pc = Counter(r.get("scope") for r in active if r["plcyNo"] in pilot)
print(f"\n시범 표본 {len(pilot)}건 ({'이전 표본 유지' if old_pilot else f'seed {args.seed}'}): " + ", ".join(f"{k} {v}" for k, v in pc.most_common()))
