
import streamlit as st

from paperpilot.documents import (
    add_paper,
    list_papers,
    delete_paper,
)
from paperpilot.llm import answer_question


st.set_page_config(
    page_title="PaperPilot",
    page_icon="📚",
    layout="wide",
)

st.title("📚 PaperPilot")
st.caption(
    "AI-powered research paper assistant "
    "with retrieval-augmented generation"
)

with st.sidebar:
    st.header("Research Library")

    uploaded_files = st.file_uploader(
        "Upload research papers",
        type=["pdf"],
        accept_multiple_files=True,
    )

    if st.button("Index uploaded papers"):
        if not uploaded_files:
            st.warning("Please select at least one PDF.")
        else:
            for uploaded_file in uploaded_files:
                with st.spinner(
                    f"Indexing {uploaded_file.name}..."
                ):
                    try:
                        result = add_paper(
                            uploaded_file.getvalue(),
                            uploaded_file.name,
                        )
                        st.success(
                            f"Indexed: {result['title']} "
                            f"({result['chunks']} chunks)"
                        )
                    except Exception as error:
                        st.error(
                            f"{uploaded_file.name}: {error}"
                        )

    st.divider()

    papers = list_papers()

    if papers:
        paper_options = {
            f"{paper['title']} ({paper['paper_id']})": paper["paper_id"]
            for paper in papers
        }

        selected_label = st.selectbox(
            "Choose a research paper",
            options=list(paper_options.keys()),
        )

        selected_paper_id = paper_options[selected_label]

        st.caption(f"{len(papers)} indexed paper(s)")

        if st.button("Delete selected paper"):
            delete_paper(selected_paper_id)
            st.rerun()

    else:
        selected_paper_id = None
        st.info("Upload a PDF to get started.")


st.subheader("Ask your research paper")

if selected_paper_id:
    question = st.text_area(
        "Your question",
        placeholder=(
            "What methodology does this paper use?"
        ),
        height=100,
    )

    if st.button("Generate Answer", type="primary"):
        if not question.strip():
            st.warning("Please enter a question.")
        else:
            with st.spinner("Retrieving evidence and generating answer..."):
                try:
                    result = answer_question(
                        question=question,
                        paper_id=selected_paper_id,
                        top_k=5,
                    )

                    st.markdown("### AI Answer")
                    st.markdown(result["answer"])

                    st.markdown("### Supporting Evidence")

                    for index, source in enumerate(
                        result["sources"], start=1
                    ):
                        with st.expander(
                            f"Source {index} — "
                            f"Page {source['page']} | "
                            f"{source['section']}"
                        ):
                            st.write(source["text"])
                            st.caption(
                                f"Paper: {source['title']}"
                            )

                except Exception as error:
                    st.error(str(error))
else:
    st.info(
        "Select an indexed paper to begin asking questions."
    )
