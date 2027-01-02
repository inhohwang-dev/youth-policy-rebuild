"""모든 로더에 똑같이 적용하는 공통 정리 (docs/BASELINE_DESIGN.md 4장).

PDF에 원래 있는 특징만 정리한다. 로더가 만든 문제(사라진 띄어쓰기, 잘못 읽은 글자, 바뀐 기호)는
고치지 않는다. 로더 이름을 모르고, 글자만 보고 판단한다.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, replace

from youth_rag.preprocessing.base import BasePreprocessor
from youth_rag.registry import register
from youth_rag.schema import Document

# ---------- 규칙 1: 깨진 문자 ----------

# 글꼴 전용 기호 → 원본 쪽 이미지로 확인한 기호 (2027-01-03). 여기 없는 것은 공백으로 둔다
SYMBOLS = str.maketrans(
    {
        "\uf0a3": "○", "\uf06d": "○", "\uf09f": "•", "\uf076": "❖", "\uf0e8": "→",
        "\uf081": "①", "\uf082": "②", "\uf083": "③",
        "\U000f02ea": "□", "\U000f080f": "-", "\U000f0032": "↳",
        "\U000f02b1": "①", "\U000f02b2": "②", "\U000f02b3": "③",
        "\U000f0854": "『", "\U000f0855": "』",
    }
)  # fmt: skip
UNREADABLE = re.compile(
    "[\x00-\x08\x0b-\x1f\x7f-\x9f\u2028\u2029\ufffd\ue000-\uf8ff\U000f0000-\U0010ffff]"
)
INVISIBLE = re.compile("[\u200b\u2060\ufeff]")

# ---------- 규칙 2·4: 쪽 번호와 머리말 ----------

DASH_NUMBER = re.compile(r"\s*(?:[-–—]\s*\d{1,3}\s*[-–—]\s*)+")
NUMBER = re.compile(r"[1-9]\d{0,2}")
EDGE = 3  # 쪽의 처음·끝에서 살펴볼 줄 수
HEADER_MIN_PAGES, HEADER_MIN_RATIO, HEADER_MIN_CHARS = 20, 0.25, 8
NUMBER_MIN_PAGES, NUMBER_MIN_RATIO = 3, 0.25

# ---------- 규칙 5: 줄 앞 기호 ----------

BULLETS = {
    c: to
    for to, chars in {"□": "□◻▢❑", "○": "○ㅇ◦∘⚪◯", "•": "•∙▪￭‧․⦁⚫･ㆍ‣▸", "-": "-–‑—―"}.items()
    for c in chars
}
# 로더가 원문 기호 앞에 덧붙인 목록 표시. 제목 표시(#)는 로더가 찾아낸 구조라 남긴다
ADDED_MARK = re.compile(
    r"^(\s*(?:#{1,6}\s+)?)(?:[-*+]\s+)+(?=[□◻▢❑○ㅇ◦∘⚪◯•∙▪￭‧․⦁⚫･ㆍ‣▸※▶❖➊-➓①-⑳■●◆◇])"
)
LINE_START = re.compile(r"^(\s*(?:#{1,6}\s+)?)(\S)(.*)$")
RULER = re.compile(r"\s*([-*_])\1{2,}\s*")

# ---------- 규칙 6: 꾸밈 표시 ----------

TABLE = re.compile(r"<table\b.*?</table>", re.S | re.I)
STYLE_TAG = re.compile(r"</?(?:u|sup|sub|b|strong|i|em)>", re.I)
# 짝이 맞는 굵게 표시만 지운다. 원문의 각주 표시(상담**)는 남는다
BOLD = re.compile(r"\*\*(?=\S)([^\n]+?)(?<=\S)\*\*")
FOOTNOTE = re.compile(r"<su[bp]>(\*+)</su[bp]>", re.I)
TABLE_TAG = re.compile(r"<(table|tr|t[dh])\b([^>]*)>", re.I)
SPAN = re.compile(r'(?:row|col)span="\d+"')


@dataclass
class Removed:
    """지운 줄의 기록. 보존 검사와 보고에 쓴다."""

    doc_id: str
    page: int
    rule: str
    text: str


@register("preprocessor", "common_v1")
class CommonPreprocessor(BasePreprocessor):
    def __init__(self) -> None:
        self.removed: list[Removed] = []  # 마지막 process 호출에서 지운 줄

    def process(self, docs: list[Document]) -> list[Document]:
        """문서 1개의 모든 쪽을 받는다. 반복되는 머리말과 쪽 번호를 찾으려면 전체 쪽이 필요하다."""
        self.removed = []
        pages = [tidy_markup(fix_characters(d.text)).split("\n") for d in docs]
        drops = find_page_furniture(pages)
        out = []
        for doc, lines, drop in zip(docs, pages, drops, strict=True):
            self.removed += [
                Removed(doc.doc_id, doc.page, rule, lines[i]) for i, rule in sorted(drop.items())
            ]
            kept = [unify_bullet(line) for i, line in enumerate(lines) if i not in drop]
            out.append(replace(doc, text=tidy_spaces(kept)))
        return out


def fix_characters(text: str) -> str:
    return UNREADABLE.sub(" ", INVISIBLE.sub("", text.translate(SYMBOLS)))


def tidy_markup(text: str) -> str:
    """꾸밈 표시만 지운다. HTML 표는 병합 칸·제목 칸을 그대로 두고 행마다 줄을 바꾼다."""
    text = FOOTNOTE.sub(lambda m: "\x00" * len(m[1]), text)  # 각주 표시를 굵게와 헷갈리지 않게
    text = BOLD.sub(r"\1", text)
    text = STYLE_TAG.sub("", text).replace("\\*", "*").replace("\x00", "*")
    return TABLE.sub(lambda m: _tidy_table(m[0]), text)


def _tidy_table(table: str) -> str:
    def keep_spans(m: re.Match) -> str:
        return f"<{' '.join([m[1].lower(), *SPAN.findall(m[2])])}>"

    table = TABLE_TAG.sub(keep_spans, re.sub(r"\s+", " ", table))
    return re.sub(r"\s*</tr>\s*", "</tr>\n", table)


# ---------- 쪽 번호와 머리말 ----------


def _plain(line: str) -> str:
    return line.strip(" \t#|•·")


def _without_number(text: str) -> str:
    """머리말에 붙은 쪽 번호를 뗀다: '96 사업 안내', '사업 안내96', '96 | 사업 안내'."""
    text = re.sub(r"^\d{1,3}(?![\d년])[\s|•]*", "", text)
    text = re.sub(r"[\s|•]*(?<!\d)\d{1,3}$", "", text)
    return re.sub(r"\s", "", text)


def _edge_lines(lines: list[str], dropped: dict[int, str]) -> list[tuple[int, str]]:
    """쪽의 처음·끝 줄. 한 글자짜리 줄(옆면의 세로 글자)은 세지 않는다. 숫자는 센다."""
    body = [
        (i, _plain(line))
        for i, line in enumerate(lines)
        if i not in dropped and line.strip() and (len(line.strip()) > 1 or line.strip().isdigit())
    ]
    picked = body[:EDGE] + [x for x in body[-EDGE:] if x not in body[:EDGE]]
    return [(i, t) for i, t in picked if t and not lines[i].lstrip().startswith(("|", "<"))]


def find_page_furniture(pages: list[list[str]]) -> list[dict[int, str]]:
    """쪽마다 지울 줄: {줄 번호: 규칙}"""
    drops = [
        {i: "쪽 번호(- n -)" for i, line in enumerate(lines) if DASH_NUMBER.fullmatch(line)}
        for lines in pages
    ]
    # '- 2 -'가 있는 문서의 숫자 줄은 항목 번호('2 신청 자격')일 수 있어 건드리지 않는다
    has_dash_number = sum(bool(d) for d in drops) >= 0.5 * len(pages)
    edges = [_edge_lines(lines, drop) for lines, drop in zip(pages, drops, strict=True)]

    repeats, offsets = Counter(), Counter()
    for n, edge in enumerate(edges):
        repeats.update(
            {
                k
                for _, t in edge
                if t[0] not in "※*□○ㅇ-[" and len(k := _without_number(t)) >= HEADER_MIN_CHARS
            }
        )
        offsets.update({int(t) - n for _, t in edge if NUMBER.fullmatch(t)})
    headers = {
        k
        for k, c in repeats.items()
        if c >= HEADER_MIN_PAGES and c >= HEADER_MIN_RATIO * len(pages)
    }
    offset, count = offsets.most_common(1)[0] if offsets else (0, 0)
    numbered = not has_dash_number and count >= max(NUMBER_MIN_PAGES, NUMBER_MIN_RATIO * len(pages))

    for n, (edge, drop) in enumerate(zip(edges, drops, strict=True)):
        drop.update({i: "머리말" for i, t in edge if _without_number(t) in headers})
        same = [i for i, t in edge if numbered and NUMBER.fullmatch(t) and int(t) - n == offset]
        if same:  # 한 쪽에 1개만. 쪽의 처음이나 끝에 가장 가까운 것
            last = len(pages[n]) - 1
            drop[min(same, key=lambda i: min(i, last - i))] = "쪽 번호(숫자)"
    return drops


# ---------- 줄 앞 기호와 공백 ----------


def unify_bullet(line: str) -> str:
    if line.lstrip().startswith(("|", "<")) or RULER.fullmatch(line):
        return line
    m = LINE_START.match(ADDED_MARK.sub(r"\1", line))
    if not m:
        return line
    indent, mark, rest = m.groups()
    if mark not in BULLETS:
        return indent + mark + rest
    is_placeholder = mark in "ㅇ○" and re.match(r"\s?[ㅇ○]", rest)  # ㅇㅇ은행
    is_minus = BULLETS[mark] == "-" and re.match(r"\s*\d", rest)  # -23명
    if is_placeholder or is_minus:
        return line
    return f"{indent}{BULLETS[mark]} {rest.lstrip()}"


def tidy_spaces(lines: list[str]) -> str:
    """줄 안의 이어진 공백은 하나로, 이어진 빈 줄은 한 줄로. 들여쓰기는 목록의 단계라 남긴다."""
    out = []
    for line in lines:
        line = re.sub(r"[\t\u00a0\u2000-\u200a\u3000]", " ", line).rstrip()
        line = re.sub(r"(?<=\S) {2,}", " ", line)
        if line.startswith("|"):
            line = re.sub(r"-{4,}", "---", line)  # 표 구분선
        if line or (out and out[-1]):
            out.append(line)
    return "\n".join(out).strip("\n")
