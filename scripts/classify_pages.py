"""쪽 자동 분류 (로더 평가 표본 추출 전 단계).

2,012쪽 전부에 6가지 종류 중 하나(또는 '제외')를 붙이고, 사람이 기준을 검토할 수 있게
종류별 예시 이미지 모음(HTML)을 만든다. 표본을 뽑지는 않는다.

사용: python scripts/classify_pages.py [--only P01-1 P13-1] [--no-preview]
입력: data/raw/metadata/documents.csv, data/raw/pdf/*.pdf
출력: artifacts/analysis/page_types.csv          쪽마다 종류·근거 수치 1행
      artifacts/analysis/page_types_summary.md   종류별 쪽 수·문서 수·뽑을 수 있는 최대 쪽 수
      artifacts/analysis/page_types_preview.html 종류별 전형 4장 + 경계 4장 (이미지 내장, 파일 하나)
시간: 표 감지(find_tables) 때문에 전체 약 13~15분. 실제 소요 시간은 터미널 끝과 요약 파일 맨 위에 남는다.

종류 (위에서부터 먼저 걸리는 것):
  excluded        빈 쪽, 목차, 표지·간지 (글자가 거의 없음)
  scan            글자 정보는 거의 없는데 쪽에 내용(그림)이 있음
  complex_table   표가 있고 합쳐진 칸이 하나라도 있음 (가로·세로 병합 모두)
  simple_table    표가 있고 합쳐진 칸이 없음
  complex_layout  가로형, 다단, 본문 속 큰 그림
  hierarchy       개조식 줄(□ ○ - ※ 번호) 3줄 이상 + 기호 종류 2개 이상
  plain           나머지
표가 있으면 가로형이어도 표 층으로 간다(가로형 쪽 대부분이 넓은 표). 대신 tags에 landscape를 남긴다.
'큰 그림'에서 장식은 뺀다: 문서 여러 쪽에 같은 자리로 반복되는 그림, 가장자리 띠, 글 밑에 깔린 배경,
머리말·바닥글 자리 그림, 폭이 넓고 낮은 제목 띠, 쪽 위쪽에 붙은 장 제목 띠,
글자가 얹힌 글 상자 배경(그림 안에서 글자가 추출됨). 스캔 판정은 장식을 빼기 전 면적(image_raw)으로 한다.
이 분류는 후보일 뿐이다. 최종 종류는 정답 전사 때 두 전사자의 의견이 같을 때 확정한다.
"""

import argparse
import base64
import collections
import csv
import html
import random
import re
import time
from datetime import datetime
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
SEED = 42

# ── 기준값 (검토 후 여기만 고치면 된다) ─────────────────────────────
INK_BLANK = 0.003  # 잉크 비율이 이보다 작으면 빈 쪽
INK_THRESHOLD = 200  # 회색조 0~255 중 이 값보다 어두우면 잉크로 센다
SCAN_MAX_CHARS = 50  # 글자(공백 제외)가 이보다 적고 내용이 있으면 스캔
SCAN_MIN_IMAGE = 0.5  #   └ 그림이 쪽의 이 비율 이상을 덮거나
SCAN_MIN_INK = 0.02  #   └ 잉크 비율이 이 이상이면 내용 있음
COVER_MAX_CHARS = 60  # 표 없이 글자가 이보다 적으면 표지·간지
TABLE_MIN_ROWS = 2  # 이보다 작은 표(안내 상자 등)는 표로 보지 않는다
TABLE_MIN_COLS = 2
IMAGE_MIN_AREA = 0.10  # 쪽 면적의 이 비율 이상인 그림만 '큰 그림'
IMAGE_EDGE = 0.10  # 그림 중심이 위·아래 이 비율 안쪽이면 머리말·바닥글 장식으로 본다
DECOR_REPEAT = 0.3  # 같은 자리 그림이 문서 쪽의 이 비율 이상에 나오면 반복 장식
DECOR_MIN_PAGES = 5  #   └ 이 쪽 수 미만 문서는 반복 장식 판정을 하지 않는다
DECOR_GRID = 10  #   └ 그림 자리를 비교할 때 좌표를 이 pt 단위로 반올림
EDGE_STRIP = 0.15  # 폭(또는 높이)이 쪽의 이 비율 미만이고
EDGE_TOUCH = 0.05  #   └ 가장자리에서 이 비율 안에 붙은 그림은 띠 장식
BG_MIN_AREA = 0.5  # 쪽의 이 비율 이상을 덮는 그림 위에
BG_MIN_CHARS = 300  #   └ 글자가 이 수 이상 있으면 배경으로 본다
BANNER_MIN_W = 0.8  # 폭이 쪽의 이 비율 이상이고
BANNER_MAX_H = 0.2  #   └ 높이가 이 비율 미만인 그림은 제목 띠 장식
TOP_BANNER_MAX_H = 0.3  # 폭 BANNER_MIN_W 이상이고 위쪽 가장자리(EDGE_TOUCH)에 붙은 그림은 이 높이 미만까지 장 제목 띠
TEXTBOX_MIN_CHARS = (
    50  # 그림 안에서 추출되는 글자가 이 수 이상이면 글 상자 배경 (그림 위에 진짜 글자가 얹힘)
)
TOC_MIN_ROWS = 4  # 목차: 쪽 번호로 끝나는 줄이 이 수 이상이고
TOC_MIN_SHARE = 0.6  #   └ 전체 줄의 이 비율 이상이며
TOC_MIN_ORDER = 0.8  #   └ 쪽 번호가 이 비율 이상 커지는 순서이고
TOC_STRONG_ROWS = 8  #   └ '목차' 글자나 점선이 없으면 이 줄 수 이상이어야 한다
MULTICOL_MIN_CHARS = 150  # 다단: 왼쪽·오른쪽 각각 이 글자 수 이상
MULTICOL_MIN_OVERLAP = 0.3  #   └ 두 단이 세로로 쪽 높이의 이 비율 이상 겹침
HIER_MIN_LINES = 3  # 개조식 줄 최소 수
HIER_MIN_KINDS = 2  # 개조식 기호 종류 최소 수
DOC_CAP = 5  # 표본 추출 때 문서당 최대 쪽 수 (요약표의 '뽑을 수 있는 최대' 계산용)
N_TYPICAL, N_BORDER = 4, 4
PREVIEW_DPI = 70

TYPES = [
    "plain",
    "hierarchy",
    "simple_table",
    "complex_table",
    "complex_layout",
    "scan",
    "excluded",
]
TYPE_KO = {
    "plain": "일반 텍스트",
    "hierarchy": "계층 구조",
    "simple_table": "단순 표",
    "complex_table": "복합 표",
    "complex_layout": "복합 레이아웃",
    "scan": "스캔 이미지",
    "excluded": "제외(빈 쪽·목차·표지)",
}

# 개조식 기호 종류. 한 줄의 맨 앞 글자로 판단한다.
# 특수 글꼴(Wingdings 계열) 기호는 글자를 꺼내면 라틴 문자로 나온다: q·n → □·■, l·m → ●·○
# (예: P22-1의 '□ (지원대상)'이 'q (지원대상)'으로 추출됨). 뒤에 공백이 올 때만 기호로 본다.
# P01은 ●가 그림으로 그려져 있어 글자로 잡히지 않는다(이 규칙으로도 못 잡음). 대신 ➊~➓ 번호와 * 표시는 잡는다.
MARKERS = {
    "□": re.compile(r"^(?:[□■▣]|[qn]\s)"),
    "○": re.compile(r"^(?:[○◦●]|ㅇ\s|[lm]\s)"),
    "-": re.compile(r"^[-–—‐−·•∙]\s?\S"),
    "※": re.compile(r"^(?:※|\*(?!\*))"),  # *도 ※처럼 쓰는 문서가 있다(P01)
    "번호": re.compile(r"^(?:\d{1,2}\.\s|[가-하]\.\s|[Ⅰ-Ⅻ]|[①-⑳]|[➊-➓]|\(\d{1,2}\)|[가-하]\))"),
}


def ink_ratio(page):
    pix = page.get_pixmap(dpi=36, colorspace=pymupdf.csGRAY, alpha=False)
    s = pix.samples
    dark = len(s) - len(s.translate(None, delete=bytes(range(INK_THRESHOLD))))
    return dark / max(len(s), 1)


def _img_rects(page):
    for info in page.get_image_info():
        r = pymupdf.Rect(info["bbox"]) & page.rect
        if not r.is_empty:
            yield r


def _bbox_key(r):
    return tuple(round(v / DECOR_GRID) for v in (r.x0, r.y0, r.x1, r.y1))


def decor_keys(pdf):
    """문서 쪽의 DECOR_REPEAT 이상에 같은 자리로 나오는 그림 자리 (옆 목차 탭, 배경 등 반복 장식)."""
    n = len(pdf)
    if n < DECOR_MIN_PAGES:
        return set()
    cnt = collections.Counter()
    for page in pdf:
        cnt.update({_bbox_key(r) for r in _img_rects(page)})
    return {k for k, c in cnt.items() if c >= DECOR_REPEAT * n}


def image_cover(page, chars, decor=frozenset()):
    """(raw, content, n_decor, n_textbox).
    raw     = 가장 큰 그림의 면적 비율 (스캔 판정용, 장식을 빼기 전)
    content = 장식을 뺀 본문 그림의 최대 면적 비율 (복합 레이아웃 판정용)
    n_decor = 장식으로 빠진 그림 수 (글 상자 배경 포함)
    n_textbox = 그중 글 상자 배경으로 빠진 그림 수"""
    R = page.rect
    W, H, area = R.width, R.height, R.width * R.height
    raw = content = 0.0
    n_decor = n_textbox = 0
    words = page.get_text("words")
    for r in _img_rects(page):
        ratio = r.width * r.height / area
        raw = max(raw, ratio)
        cy = (r.y0 + r.y1) / 2 - R.y0
        header_footer = ratio < BG_MIN_AREA and not (IMAGE_EDGE * H < cy < (1 - IMAGE_EDGE) * H)
        side = r.width < EDGE_STRIP * W and (
            r.x0 - R.x0 < EDGE_TOUCH * W or R.x1 - r.x1 < EDGE_TOUCH * W
        )
        band = r.height < EDGE_STRIP * H and (
            r.y0 - R.y0 < EDGE_TOUCH * H or R.y1 - r.y1 < EDGE_TOUCH * H
        )
        background = ratio >= BG_MIN_AREA and chars >= BG_MIN_CHARS
        banner = r.width >= BANNER_MIN_W * W and r.height < BANNER_MAX_H * H
        top_banner = (
            r.width >= BANNER_MIN_W * W
            and r.height < TOP_BANNER_MAX_H * H
            and r.y0 - R.y0 < EDGE_TOUCH * H
        )
        if (
            _bbox_key(r) in decor
            or header_footer
            or side
            or band
            or background
            or banner
            or top_banner
        ):
            n_decor += 1
            continue
        inside = sum(len(w[4]) for w in words if r.contains(pymupdf.Point(w[0], w[1])))
        if inside >= TEXTBOX_MIN_CHARS:
            n_decor += 1
            n_textbox += 1
            continue
        content = max(content, ratio)
    return raw, content, n_decor, n_textbox


_PAGENO = re.compile(r"(?<![\w,])(\d{1,3})\s*$")  # 앞이 글자·숫자면 쪽 번호가 아님(예: 코드 V117)
_LEADER = re.compile(r"(?:…|·{3,}|\.{3,}|ㆍ{3,})")
_TOC_WORD = re.compile(r"목\s*차|차\s*례|contents", re.I)


def visual_lines(page):
    """같은 높이의 낱말을 한 줄로 묶는다 (목차의 제목과 쪽 번호가 따로 떨어진 경우 대비)."""
    rows = collections.defaultdict(list)
    for w in page.get_text("words"):
        rows[round((w[1] + w[3]) / 2 / 4)].append((w[0], w[4]))
    return [" ".join(t for _, t in sorted(v)) for _, v in sorted(rows.items())]


def toc_margin(page, text):
    """목차 쪽이면 0 이상(쪽 번호로 끝나는 줄 수 - 기준), 아니면 -1."""
    lines = [s for s in visual_lines(page) if len(s.strip()) >= 2]
    nums = [int(m.group(1)) for s in lines if (m := _PAGENO.search(s))]
    if len(nums) < TOC_MIN_ROWS or len(nums) < TOC_MIN_SHARE * len(lines):
        return -1
    pairs = list(zip(nums, nums[1:], strict=False))
    if sum(a <= b for a, b in pairs) < TOC_MIN_ORDER * len(pairs) or len(set(nums)) < 3:
        return -1
    strong = _TOC_WORD.search(text) or sum(bool(_LEADER.search(s)) for s in lines) >= 0.3 * len(
        lines
    )
    need = TOC_MIN_ROWS if strong else TOC_STRONG_ROWS
    return len(nums) - need if len(nums) >= need else -1


def table_stats(page):
    """유효한 표 수, 합쳐진 칸 수, 가장 작은 표의 min(행,열). 합쳐진 칸은 row.cells의 None 위치로 센다
    (pymupdf는 병합 셀이 덮은 자리를 None으로 둔다 → 가로·세로 병합을 모두 잡는다)."""
    try:
        found = page.find_tables().tables
    except Exception:
        return 0, 0, 0, []
    n, merged, smallest, boxes = 0, 0, 99, []
    for tb in found:
        if tb.row_count < TABLE_MIN_ROWS or tb.col_count < TABLE_MIN_COLS:
            continue
        n += 1
        boxes.append(pymupdf.Rect(tb.bbox))
        merged += sum(c is None for row in tb.rows for c in row.cells)
        smallest = min(smallest, min(tb.row_count, tb.col_count))
    return n, merged, (smallest if n else 0), boxes


def multicol_margin(page, table_boxes):
    """좌우 두 단에 글이 나란히 있는 정도. 다단이 아니면 음수."""
    W, H = page.rect.width, page.rect.height
    mid = page.rect.x0 + W / 2
    left, right = [], []
    for b in page.get_text("blocks"):
        if b[6] != 0 or len(b[4].strip()) < 20 or (b[2] - b[0]) > 0.5 * W:
            continue
        r = pymupdf.Rect(b[:4])
        if any(r.intersects(t) for t in table_boxes):
            continue
        if r.x1 < mid + 0.02 * W:
            left.append(b)
        elif r.x0 > mid - 0.02 * W:
            right.append(b)
    if not left or not right:
        return -1.0
    lc = sum(len(re.sub(r"\s", "", b[4])) for b in left)
    rc = sum(len(re.sub(r"\s", "", b[4])) for b in right)
    ov = min(max(b[3] for b in left), max(b[3] for b in right)) - max(
        min(b[1] for b in left), min(b[1] for b in right)
    )
    if ov < MULTICOL_MIN_OVERLAP * H:
        return -1.0
    return (min(lc, rc) - MULTICOL_MIN_CHARS) / MULTICOL_MIN_CHARS


def bullet_stats(text):
    lines, kinds = 0, set()
    for line in text.splitlines():
        s = line.strip()
        if not s or s.count("□") > 1:  # 체크박스(□ 예 □ 아니오)는 개조식이 아니다
            continue
        for k, pat in MARKERS.items():
            if pat.match(s):
                lines += 1
                kinds.add(k)
                break
    return lines, sorted(kinds)


def classify(page, decor=frozenset()):
    """종류, tags, 근거 문구, 경계까지 여유(margin, 작을수록 경계), 수치 dict."""
    text = page.get_text()
    chars = len(re.sub(r"\s", "", text))
    ink = ink_ratio(page)
    img_raw, img, n_decor, n_textbox = image_cover(page, chars, decor)
    toc = toc_margin(page, text)
    landscape = page.rect.width > page.rect.height
    n_tab, merged, smallest, tboxes = table_stats(page)
    mc = multicol_margin(page, tboxes)
    b_lines, b_kinds = bullet_stats(text)
    hier_margin = min(b_lines - HIER_MIN_LINES, len(b_kinds) - HIER_MIN_KINDS)

    tags = [
        t
        for t, on in (
            ("landscape", landscape),
            ("multicolumn", mc >= 0),
            ("image", img >= IMAGE_MIN_AREA),
            ("decor", n_decor > 0),
            ("textbox", n_textbox > 0),
            ("hierarchy", hier_margin >= 0),
        )
        if on
    ]
    f = dict(
        chars=chars,
        ink=round(ink, 4),
        image_cover=round(img, 3),
        image_raw=round(img_raw, 3),
        decor_images=n_decor,
        textbox_images=n_textbox,
        toc_margin=toc,
        landscape=int(landscape),
        tables=n_tab,
        merged_cells=merged,
        multicol_margin=round(mc, 2),
        bullet_lines=b_lines,
        bullet_kinds="/".join(b_kinds),
    )

    if ink < INK_BLANK:
        return "excluded", tags, f"빈 쪽(잉크 {ink:.3f})", 1.0, f
    if chars < SCAN_MAX_CHARS and (img_raw >= SCAN_MIN_IMAGE or ink >= SCAN_MIN_INK):
        return (
            "scan",
            tags,
            f"글자 {chars}자, 그림 {img_raw:.0%}, 잉크 {ink:.3f}",
            (SCAN_MAX_CHARS - chars) / SCAN_MAX_CHARS,
            f,
        )
    if toc >= 0:
        return "excluded", tags, "목차", toc / TOC_STRONG_ROWS, f
    if n_tab == 0 and chars < COVER_MAX_CHARS:
        return (
            "excluded",
            tags,
            f"표지·간지(글자 {chars}자)",
            (COVER_MAX_CHARS - chars) / COVER_MAX_CHARS,
            f,
        )
    if n_tab and merged:
        return "complex_table", tags, f"표 {n_tab}개, 합쳐진 칸 {merged}", merged - 1, f
    if n_tab:
        return (
            "simple_table",
            tags,
            f"표 {n_tab}개, 합쳐진 칸 없음, 최소 {smallest}행·열",
            smallest - TABLE_MIN_ROWS,
            f,
        )
    if landscape or mc >= 0 or img >= IMAGE_MIN_AREA:
        why = [
            w
            for w, on in (
                ("가로형", landscape),
                (f"다단(여유 {mc:.2f})", mc >= 0),
                (f"그림 {img:.0%}", img >= IMAGE_MIN_AREA),
            )
            if on
        ]
        margin = 1.0 if landscape else max(mc, (img - IMAGE_MIN_AREA) / (1 - IMAGE_MIN_AREA))
        return "complex_layout", tags, ", ".join(why), margin, f
    if hier_margin >= 0:
        return "hierarchy", tags, f"개조식 {b_lines}줄, 기호 {'/'.join(b_kinds)}", hier_margin, f
    return "plain", tags, f"개조식 {b_lines}줄, 기호 {'/'.join(b_kinds) or '없음'}", -hier_margin, f


def render_b64(pdf, pno):
    pix = pdf[pno].get_pixmap(dpi=PREVIEW_DPI, alpha=False)
    try:
        return "image/jpeg", base64.b64encode(pix.tobytes("jpg", jpg_quality=70)).decode()
    except Exception:
        return "image/png", base64.b64encode(pix.tobytes("png")).decode()


def write_preview(rows, pdf_dir, dst):
    rng = random.Random(SEED)
    by_type = collections.defaultdict(list)
    for r in rows:
        by_type[r["type"]].append(r)
    opened = {}
    parts = [
        "<!doctype html><meta charset='utf-8'><title>쪽 분류 예시</title><style>",
        "body{font-family:sans-serif;margin:16px;background:#fafafa}h2{margin-top:32px}",
        ".g{display:flex;flex-wrap:wrap;gap:12px}.c{background:#fff;border:1px solid #ddd;padding:8px;width:300px}",
        ".c img{width:100%;border:1px solid #eee}.b{border-color:#e08a00}.m{font-size:12px;color:#333}",
        "table{border-collapse:collapse}td,th{border:1px solid #ccc;padding:4px 8px}</style>",
        "<h1>쪽 자동 분류 예시</h1><p>주황 테두리 = 경계 사례(규칙에 아슬아슬하게 걸린 쪽). 쪽 번호는 1부터.</p>",
        "<table><tr><th>종류</th><th>쪽 수</th></tr>",
    ]
    parts += [f"<tr><td>{TYPE_KO[t]}</td><td>{len(by_type[t])}</td></tr>" for t in TYPES]
    parts.append("</table>")
    for t in TYPES:
        pages = by_type[t]
        if not pages:
            continue
        srt = sorted(pages, key=lambda r: r["margin"])
        border = srt[:N_BORDER]
        upper = [r for r in srt[len(srt) // 2 :] if r not in border]
        typical = rng.sample(upper, min(N_TYPICAL, len(upper)))
        parts.append(f"<h2>{TYPE_KO[t]} ({len(pages)}쪽)</h2><div class='g'>")
        for r, is_border in [(x, False) for x in typical] + [(x, True) for x in border]:
            f = r["file"]
            if f not in opened:
                opened[f] = pymupdf.open(pdf_dir / f)
            mime, b64 = render_b64(opened[f], r["page"] - 1)
            parts.append(
                f"<div class='c{' b' if is_border else ''}'><img src='data:{mime};base64,{b64}'>"
                f"<div class='m'><b>{html.escape(r['doc_id'])} p.{r['page']}</b> {'[경계]' if is_border else '[전형]'}<br>"
                f"{html.escape(r['title'][:40])}<br>근거: {html.escape(r['reason'])}<br>"
                f"tags: {html.escape(r['tags'] or '-')}</div></div>"
            )
        parts.append("</div>")
    (dst / "page_types_preview.html").write_text("".join(parts), encoding="utf-8")


def write_summary(rows, dst, timing=None):
    per_doc = collections.defaultdict(collections.Counter)
    for r in rows:
        per_doc[r["doc_id"]][r["type"]] += 1
    md = [
        "# 쪽 자동 분류 요약 (scripts/classify_pages.py)",
        "",
        f"전체 {len(rows)}쪽 · 문서 {len(per_doc)}개 · 문서당 최대 {DOC_CAP}쪽 규칙 적용 시 뽑을 수 있는 최대 쪽 수 포함",
        "",
    ]
    if timing:
        md += [timing, ""]
    md += ["| 종류 | 쪽 수 | 문서 수 | 뽑을 수 있는 최대 |", "|---|---:|---:|---:|"]
    for t in TYPES:
        n = sum(c[t] for c in per_doc.values())
        docs = sum(c[t] > 0 for c in per_doc.values())
        cap = sum(min(DOC_CAP, c[t]) for c in per_doc.values())
        md.append(f"| {TYPE_KO[t]} | {n} | {docs} | {cap} |")
    tag_count = collections.Counter(tg for r in rows for tg in r["tags"].split("|") if tg)
    md += ["", "## tags (종류와 별개로 붙은 꼬리표)", "", "| tag | 쪽 수 |", "|---|---:|"]
    md += [f"| {k} | {v} |" for k, v in tag_count.most_common()]
    md += [
        "",
        "## 문서별",
        "",
        "| doc_id | " + " | ".join(TYPE_KO[t] for t in TYPES) + " |",
        "|---|" + "---:|" * len(TYPES),
    ]
    md += [f"| {d} | " + " | ".join(str(c[t]) for t in TYPES) + " |" for d, c in per_doc.items()]
    (dst / "page_types_summary.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md[: 13 + (2 if timing else 0)]))


def fmt_dur(sec):
    m, s = divmod(int(round(sec)), 60)
    return f"{m}분 {s}초"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--only", nargs="*", help="이 doc_id만 분류")
    ap.add_argument("--no-preview", action="store_true", help="예시 HTML 생략")
    a = ap.parse_args()
    started = datetime.now()
    t0 = time.perf_counter()
    root = Path(a.root)
    pdf_dir = root / "data/raw/pdf"
    docs = list(
        csv.DictReader(open(root / "data/raw/metadata/documents.csv", encoding="utf-8-sig"))
    )
    shared = collections.defaultdict(list)
    for d in docs:
        shared[d["file"]].append(d["doc_id"])

    rows, seen = [], set()
    for d in docs:
        if d["file"] in seen or (a.only and d["doc_id"] not in a.only):
            continue  # 공유 문서(P25·26-1)는 한 번만
        seen.add(d["file"])
        pdf = pymupdf.open(pdf_dir / d["file"])
        decor = decor_keys(pdf)
        for pno in range(len(pdf)):
            try:
                t, tags, reason, margin, f = classify(pdf[pno], decor)
                err = ""
            except Exception as e:  # 한 쪽이 실패해도 전체는 계속
                t, tags, reason, margin, f, err = (
                    "excluded",
                    [],
                    "분류 오류",
                    0.0,
                    {},
                    repr(e)[:200],
                )
            rows.append(
                dict(
                    doc_id=d["doc_id"],
                    shared_with="|".join(shared[d["file"]][1:]),
                    file=d["file"],
                    title=d["original_title"],
                    page=pno + 1,
                    type=t,
                    tags="|".join(tags),
                    reason=reason,
                    margin=round(margin, 3),
                    error=err,
                    **f,
                )
            )
        print(f"  {d['doc_id']} {len(pdf)}쪽", flush=True)

    dst = root / "artifacts/analysis"
    dst.mkdir(parents=True, exist_ok=True)
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(dst / "page_types.csv", "w", encoding="utf-8-sig", newline="") as fp:
        w = csv.DictWriter(fp, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
    t_classify = time.perf_counter() - t0
    if not a.no_preview:
        write_preview(rows, pdf_dir, dst)
    t_total = time.perf_counter() - t0
    timing = (
        f"실행: {started:%Y-%m-%d %H:%M:%S} 시작 · 총 {fmt_dur(t_total)} "
        f"(분류 {fmt_dur(t_classify)} + 예시 HTML {fmt_dur(t_total - t_classify)})"
        + (f" · 대상 {' '.join(a.only)}" if a.only else "")
    )
    write_summary(rows, dst, timing)
    print(f"완료: {len(rows)}쪽 → {dst}")
    print(timing)


if __name__ == "__main__":
    main()
