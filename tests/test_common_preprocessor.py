"""공통 정리: 로더마다 다른 모양을 같게 만들고, 본문은 지우지 않는다."""

import pytest

from youth_rag.preprocessing.common import CommonPreprocessor, tidy_markup, unify_bullet
from youth_rag.schema import Document


def clean(*pages):
    pre = CommonPreprocessor()
    docs = [Document("T01-1", i, t, {"year": 2026}) for i, t in enumerate(pages, 1)]
    return [d.text for d in pre.process(docs)], pre.removed


# ---------- 규칙 1 ----------


def test_unreadable_characters():
    (text,), _ = clean("\uf0a3신청\x01방법\uf0e8접수 \uf000기타\ufeff")
    assert text == "○ 신청 방법→접수 기타"


# ---------- 규칙 2·4 ----------


@pytest.mark.parametrize("line", ["- 2 -", " – 12 – ", "- 7 - - 8 -"])
def test_dash_page_number_removed(line):
    (text,), removed = clean(f"{line}\n본문")
    assert text == "본문"
    assert removed[0].rule == "쪽 번호(- n -)"


@pytest.mark.parametrize(
    "make",
    [
        lambda n: f"2026년 사업 시행 안내서\n{n}\n본문 {n}번째",  # 줄이 나뉨
        lambda n: f"2026년 사업 시행 안내서{n}\n본문 {n}번째",  # 붙어 있음
        lambda n: f"본문 {n}번째\n{n} 2026년 사업 시행 안내서",  # 번호가 앞
        lambda n: f"본문 {n}번째\n**{n}** | 2026년 사업 시행 안내서",  # 마크다운
    ],
)
def test_header_removed_in_every_loader_shape(make):
    texts, _ = clean(*[make(n) for n in range(11, 41)])
    assert texts == [f"본문 {n}번째" for n in range(11, 41)]


def test_number_behind_vertical_side_tab():
    """옆면의 세로 글자가 먼저 나와도 쪽 번호를 찾는다. 세로 글자는 지우지 않는다."""
    texts, _ = clean(*[f"수\n급\n자\n격\n{n}\n본문" for n in range(5, 15)])
    assert texts == ["수\n급\n자\n격\n본문"] * 10


def test_section_number_kept_when_document_has_dash_numbers():
    texts, _ = clean(*[f"- {n} -\n{n}\n신청 자격" for n in range(1, 6)])
    assert texts[1] == "2\n신청 자격"


def test_repeated_table_title_below_20_pages_kept():
    texts, _ = clean(*["대상주택 공급호수 유형 주차장\n값"] * 16)
    assert texts[0].startswith("대상주택")


def test_numbers_inside_body_kept():
    texts, _ = clean(*[f"가\n나다\n라마\n바사\n{n}\n아자\n차카\n타파" for n in range(1, 11)])
    assert "3" in texts[2].split("\n")


# ---------- 규칙 5 ----------


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("ㅇ 비과세 한도", "○ 비과세 한도"),
        ("□지원내용", "□ 지원내용"),
        ("  ∙ 대상", "  • 대상"),
        ("– 서비스", "- 서비스"),
        ("- ※ 행정처분", "※ 행정처분"),
        ("- ㅇ 병무청", "○ 병무청"),
        ("## □ 시상 규모", "## □ 시상 규모"),  # 제목 표시는 남긴다
        ("## ㅇ 비과세 한도", "## ○ 비과세 한도"),
        ("ㅇㅇ은행", "ㅇㅇ은행"),
        ("○○구 거주", "○○구 거주"),
        ("-23명", "-23명"),
        ("·이용", "·이용"),
        ("---", "---"),
        ("| ㅇ | 값 |", "| ㅇ | 값 |"),
        ("* 각주", "* 각주"),
    ],
)
def test_bullets(line, expected):
    assert unify_bullet(line) == expected


# ---------- 규칙 6 ----------


def test_style_removed_but_footnotes_kept():
    text = "**(대상)** <u>최대 3회</u> 법<sup>*</sup>에서 상담<sup>**</sup> 등\n심리검사*, 상담** 등\n\\* 설명"
    assert tidy_markup(text) == "(대상) 최대 3회 법*에서 상담** 등\n심리검사*, 상담** 등\n* 설명"


def test_html_table_structure_kept_with_row_per_line():
    table = (
        '<table class="x"><thead><tr><th rowspan="2" style="a">구분</th><th colspan="2"><u>금액</u></th></tr>'
        "</thead><tbody><tr><td>1인<br>가구</td><td>20만원</td></tr></tbody></table>"
    )
    assert tidy_markup(table).split("\n") == [
        '<table><thead><tr><th rowspan="2">구분</th><th colspan="2">금액</th></tr>',
        "</thead><tbody><tr><td>1인<br>가구</td><td>20만원</td></tr>",
        "</tbody></table>",
    ]


# ---------- 공통 ----------


def test_loader_made_content_is_not_touched():
    """그림 설명·순서도는 로더의 결과다. 고치거나 지우지 않는다."""
    page = "icon: 참고\n\n```mermaid\nflowchart LR\n    A --> B\n```"
    assert clean(page)[0] == [page]


def test_spaces_and_metadata():
    pre = CommonPreprocessor()
    (doc,) = pre.process([Document("T", 1, "가   나\u3000다\n\n\n\n  - 라  마  ", {"year": 2026})])
    assert doc.text == "가 나 다\n\n  - 라 마"
    assert (doc.doc_id, doc.page, doc.metadata) == ("T", 1, {"year": 2026})


def test_running_twice_changes_nothing():
    page = "□지원내용\n- ㅇ 대상\n| 가     | 나 |\n|--------|----|"
    once, _ = clean(page)
    assert clean(*once)[0] == once
