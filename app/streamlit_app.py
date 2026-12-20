"""청년정책 RAG 테스트 화면.

실행: streamlit run app/streamlit_app.py
화면은 표시만 맡고, 처리는 scripts/와 같은 youth_rag.pipelines를 부른다.
→ 화면에서 본 결과와 평가 스크립트 결과가 같은 코드에서 나온다.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

import streamlit as st  # noqa: E402
from pydantic import ValidationError  # noqa: E402

from youth_rag.config import ConfigError, dump_config, list_configs, load_config  # noqa: E402
from youth_rag.pipelines import PipelineNotReady, check_ready  # noqa: E402
from youth_rag.pipelines.readiness import INDEX_PARTS, QUERY_PARTS  # noqa: E402

st.set_page_config(page_title="청년정책 RAG 테스트", layout="wide")


@st.cache_resource(show_spinner="파이프라인 준비 중…")
def get_pipeline(config_path: str):
    from youth_rag.pipelines.rag import RAGPipeline

    return RAGPipeline(load_config(config_path))


# ---------- 사이드바: 설정 선택 ----------
with st.sidebar:
    st.header("설정")
    paths = list_configs()
    if not paths:
        st.error("configs/ 아래에 설정 파일이 없습니다.")
        st.stop()
    labels = {str(p.relative_to(ROOT)).replace("\\", "/"): p for p in paths}
    choice = st.selectbox("설정 파일", list(labels))
    try:
        cfg = load_config(labels[choice])
    except (ConfigError, ValidationError) as e:
        st.error(f"설정 오류\n\n{e}")
        st.stop()

    st.caption(cfg.description or cfg.name)
    st.markdown(
        f"- chunk_id: `{cfg.chunk_id()}`\n- index_id: `{cfg.index_id()}`\n"
        f"- 검색 기준일: `{cfg.filters.as_of}` · 버전: `{cfg.filters.version_status}`"
    )
    problems = check_ready(cfg, tuple(dict.fromkeys(INDEX_PARTS + QUERY_PARTS)))
    if problems:
        st.warning("파이프라인 준비 안 됨\n\n" + "\n".join(f"- {p}" for p in problems))
    else:
        st.success("부품 준비 완료")
    with st.expander("병합된 최종 설정"):
        st.code(dump_config(cfg), language="yaml")

# ---------- 본문: 질문 → 답변 ----------
st.title("청년정책 RAG 테스트")
question = st.text_area(
    "질문", placeholder="예: 서울 사는 27살 미취업자인데 월세 지원 받을 수 있는 정책 있어?"
)

if st.button("질문하기", type="primary", disabled=not question.strip()):
    try:
        ans = get_pipeline(str(labels[choice])).answer(question.strip())
    except PipelineNotReady as e:
        st.error("파이프라인 미구현 — 아래 부품이 정해지거나 구현되면 답변이 나옵니다.")
        st.markdown("\n".join(f"- {p}" for p in e.problems))
        st.stop()

    st.subheader("답변")
    st.write(ans.text)

    total = sum(ans.timings.values())
    st.caption(f"총 {total:.2f}초 · " + " · ".join(f"{k} {v:.2f}s" for k, v in ans.timings.items()))

    col1, col2 = st.columns(2)
    with col1:
        with st.expander("추출한 질문 조건", expanded=True):
            st.json(ans.conditions)
    with col2:
        with st.expander("적용한 필터 (hard / soft)", expanded=True):
            st.json(ans.filters)

    with st.expander(f"검색된 청크 {len(ans.contexts)}개", expanded=True):
        for i, sc in enumerate(ans.contexts, 1):
            m = sc.chunk.metadata
            st.markdown(
                f"**{i}. {m.get('doc_id', sc.chunk.doc_id)}** · {m.get('page', '?')}쪽 · "
                f"버전 {m.get('version', '?')}({m.get('version_status', '')}) · "
                f"점수 {sc.score:.4f} ({sc.stage})"
                + (" · ⚠ meta_conflict" if m.get("meta_conflict") == "Y" else "")
            )
            st.text(sc.chunk.text[:800])
            st.divider()
