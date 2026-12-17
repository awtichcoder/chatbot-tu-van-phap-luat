"""Giao diện chatbot tư vấn pháp luật (Streamlit).

Chạy:
    streamlit run app.py                      # dữ liệu thật nếu đã build, chưa có thì dùng dữ liệu mẫu
    streamlit run app.py -- --sample          # luôn dùng DỮ LIỆU MẪU (demo)
    streamlit run app.py -- --dry-run         # không gọi LLM, chỉ hiện ngữ cảnh
    streamlit run app.py -- --method hybrid   # chọn sẵn phương pháp truy xuất (bm25|dense|hybrid|hybrid_rerank)

Dữ liệu thật cần `python -m src.data.build` và `python -m src.retrieval.build_bm25` trước.
Chưa có khoá LLM trong `.env` thì app chỉ hiện các điều luật tìm được (như --dry-run).
Logic nằm ở src/ui/logic.py (có test); file này chỉ là giao diện.
"""
from __future__ import annotations

import sys

import streamlit as st

from src.ui import logic

args = logic.parse_app_args(sys.argv[1:])
st.set_page_config(page_title="Chatbot tư vấn pháp luật", page_icon="⚖️", layout="wide")


@st.cache_resource(show_spinner="Đang nạp kho luật và chỉ mục BM25...")
def get_retriever(mode: str):
    return logic.load_retriever(mode)


# ---------------------------------------------------------------- thanh bên
with st.sidebar:
    st.header("Cài đặt")
    prefer_sample = st.toggle("Dùng dữ liệu mẫu", value=args.sample,
                              help="8 điều luật rút gọn, chỉ để demo khi chưa build dữ liệu thật.")
    mode, mode_note = logic.detect_mode(prefer_sample)
    llm_ok, llm_note = logic.llm_status()
    use_llm = st.toggle("Gọi LLM để trả lời", value=llm_ok and not args.dry_run, disabled=not llm_ok,
                        help="Tắt thì chỉ hiện các điều luật tìm được (như --dry-run).")
    options = logic.method_options(mode)
    names = [o.method for o in options]
    default = args.method or logic.resolve_method(None, options)[0]
    picked = st.selectbox(
        "Phương pháp truy xuất", names, index=names.index(default) if default in names else 0,
        format_func=lambda m: next(o.label + ("" if o.available else " (chưa dùng được)")
                                   for o in options if o.method == m),
        help="Dense, hybrid và rerank cần indexes/faiss.index và thư viện sentence-transformers, faiss-cpu.")
    method, method_note = logic.resolve_method(picked, options)
    if method_note:
        st.info(method_note)
    st.caption(mode_note)
    st.caption(llm_note)
    if mode == logic.SAMPLE:
        st.subheader("Câu hỏi mẫu")
        for i, q in enumerate(logic.sample_questions()):
            if st.button(q, key=f"mau-{i}", use_container_width=True):
                st.session_state["question"] = q

# ---------------------------------------------------------------- nội dung chính
st.title("⚖️ Chatbot tư vấn pháp luật")
if mode == logic.SAMPLE:
    st.warning("Đang dùng DỮ LIỆU MẪU: nội dung điều luật đã rút gọn, không phải văn bản chính thức.")
st.caption("Thông tin chỉ mang tính tham khảo, không thay thế tư vấn của luật sư.")

with st.form("hoi"):
    question = st.text_area("Câu hỏi của bạn", key="question", height=100,
                            placeholder="Ví dụ: Tôi nghỉ việc không báo trước thì có phải bồi thường không?")
    submitted = st.form_submit_button("Hỏi", type="primary")

if submitted:
    try:
        retriever = get_retriever(mode)
    except Exception as e:  # noqa: BLE001
        st.error(f"Không nạp được dữ liệu ({type(e).__name__}): {e}")
        st.stop()
    with st.spinner("Đang tìm điều luật" + (" và soạn câu trả lời..." if use_llm else "...")):
        res = logic.ask(question, retriever, use_llm=use_llm, method=method)

    if res.error and not res.articles:
        st.error(res.error)
        st.stop()

    st.subheader("Trả lời")
    if res.answer:
        st.markdown(res.answer)
        warns = logic.citation_warnings(res)
        if warns:
            st.warning("Trích dẫn không khớp các điều luật trong ngữ cảnh:\n\n"
                       + "\n".join(f"- {w}" for w in warns))
        if res.usage:
            u = res.usage
            st.caption(f"Model {u.get('model')}, {u.get('input_tokens')} token vào, "
                       f"{u.get('output_tokens')} token ra" + (", lấy từ cache" if u.get("cached") else ""))
    elif res.error:
        st.error(res.error)
    else:
        st.info("Chưa gọi LLM. Dưới đây là các điều luật sẽ được đưa vào ngữ cảnh.")

    st.subheader(f"Điều luật trong ngữ cảnh ({len(res.articles)})")
    st.caption(f"Phương pháp truy xuất: {logic.METHOD_LABELS.get(res.method, res.method)}")
    if not res.articles:
        st.write("Không tìm thấy điều luật nào phù hợp.")
    for i, a in enumerate(res.articles, 1):
        with st.expander(f"{i}. {logic.article_label(a)}"):
            st.text(a["text"])
    if not res.answer:
        with st.expander("Prompt sẽ gửi cho LLM"):
            st.code(res.user_input, language=None)
