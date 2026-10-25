
import os

import requests
import streamlit as st


API_URL = os.getenv(
    "PAPERPILOT_API_URL",
    "http://127.0.0.1:8000",
)

TIMEOUT = 180



def api_request(method, endpoint, **kwargs):
    kwargs.setdefault("timeout", TIMEOUT)

    response = requests.request(
        method,
        f"{API_URL}{endpoint}",
        **kwargs,
    )

    try:
        response.raise_for_status()
    except requests.HTTPError:
        try:
            detail = response.json().get(
                "detail", response.text
            )
        except ValueError:
            detail = response.text

        raise RuntimeError(str(detail)) from None

    return response.json()


    try:
        response.raise_for_status()
    except requests.HTTPError:
        try:
            detail = response.json().get(
                "detail", response.text
            )
        except ValueError:
            detail = response.text

        raise RuntimeError(str(detail)) from None

    return response.json()


st.set_page_config(
    page_title="PaperPilot",
    page_icon="📚",
    layout="wide",
)

st.title("📚 PaperPilot")
st.caption(
    "AI research assistant with hybrid retrieval, "
    "cross-encoder reranking, and source citations"
)


# Check backend connectivity.
try:
    api_request("GET", "/health", timeout=10)
except (requests.RequestException, RuntimeError) as error:
    st.error(
        "Cannot connect to the PaperPilot FastAPI backend. "
        "Start the backend on port 8000."
    )
    st.code(
        "python -m uvicorn paperpilot.api:app "
        "--reload --port 8000"
    )
    st.stop()


# Load the research library.
try:
    library = api_request("GET", "/papers")
    papers = library["papers"]
except (requests.RequestException, RuntimeError) as error:
    st.error(f"Could not load papers: {error}")
    st.stop()


with st.sidebar:
    st.header("Research Library")

    uploaded_files = st.file_uploader(
        "Upload research papers",
        type=["pdf"],
        accept_multiple_files=True,
    )

    if st.button("Index uploaded papers"):
        if not uploaded_files:
            st.warning("Select at least one PDF.")
        else:
            for uploaded_file in uploaded_files:
                with st.spinner(
                    f"Indexing {uploaded_file.name}..."
                ):
                    try:
                        result = api_request(
                            "POST",
                            "/papers/upload",
                            files={
                                "file": (
                                    uploaded_file.name,
                                    uploaded_file.getvalue(),
                                    "application/pdf",
                                )
                            },
                        )

                        st.success(
                            f"Indexed: {result['title']} "
                            f"({result['chunks']} chunks)"
                        )

                    except (
                        requests.RequestException,
                        RuntimeError,
                    ) as error:
                        st.error(
                            f"{uploaded_file.name}: {error}"
                        )

            st.rerun()

    st.divider()

    if papers:
        paper_options = {
            f"{paper['title']} ({paper['paper_id']})":
                paper["paper_id"]
            for paper in papers
        }

        selected_label = st.selectbox(
            "Choose a research paper",
            options=list(paper_options.keys()),
        )

        selected_paper_id = paper_options[selected_label]

        st.caption(f"{len(papers)} indexed paper(s)")

        with st.expander("Manage selected paper"):
            st.warning(
                "Deleting a paper removes its indexed "
                "content from the research library."
            )

            confirm_delete = st.checkbox(
                "I want to delete this paper"
            )

            if st.button(
                "Delete selected paper",
                disabled=not confirm_delete,
            ):
                try:
                    api_request(
                        "DELETE",
                        f"/papers/{selected_paper_id}",
                    )
                    st.rerun()
                except (
                    requests.RequestException,
                    RuntimeError,
                ) as error:
                    st.error(str(error))

    else:
        selected_paper_id = None
        st.info("Upload a PDF to get started.")



tab1, tab2, tab3 = st.tabs([
    "💬 Ask Questions",
    "📝 Summarize Paper",
    "📊 Compare Papers",
])


# =====================================
# TAB 1 — QUESTION ANSWERING
# =====================================

with tab1:
    st.subheader("Ask your research paper")

    if selected_paper_id:
        question = st.text_area(
            "Your question",
            placeholder=(
                "What methodology does this paper use?"
            ),
            height=100,
        )

        if st.button(
            "Generate Answer",
            type="primary",
        ):
            if not question.strip():
                st.warning("Please enter a question.")

            else:
                with st.spinner("Generating answer..."):
                    try:
                        result = api_request(
                            "POST",
                            "/ask",
                            json={
                                "question": question,
                                "paper_id": selected_paper_id,
                                "top_k": 5,
                            },
                        )

                        st.session_state["last_result"] = result
                        st.session_state["last_paper_id"] = (
                            selected_paper_id
                        )

                    except (
                        requests.RequestException,
                        RuntimeError,
                    ) as error:
                        st.error(str(error))

        if (
            st.session_state.get("last_result")
            and st.session_state.get("last_paper_id")
            == selected_paper_id
        ):
            result = st.session_state["last_result"]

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

    else:
        st.info("Upload a research paper first.")


# =====================================
# TAB 2 — PAPER SUMMARIZATION
# =====================================

with tab2:
    st.subheader("AI Research Paper Summarizer")

    if selected_paper_id:
        selected_paper = next(
            (
                paper for paper in papers
                if paper["paper_id"] == selected_paper_id
            ),
            None,
        )

        if selected_paper:
            st.write(
                f"**Selected Paper:** "
                f"{selected_paper['title']}"
            )

        if st.button(
            "Generate Summary",
            type="primary",
        ):
            with st.spinner(
                "Analyzing the research paper..."
            ):
                try:
                    result = api_request(
                        "GET",
                        f"/papers/{selected_paper_id}/summary",
                    )

                    st.session_state["summary_result"] = (
                        result
                    )

                except (
                    requests.RequestException,
                    RuntimeError,
                ) as error:
                    st.error(str(error))

        summary_result = st.session_state.get(
            "summary_result"
        )

        if (
            summary_result
            and summary_result["paper_id"]
            == selected_paper_id
        ):
            st.markdown(
                summary_result["summary"]
            )

            st.download_button(
                "Download Summary",
                data=summary_result["summary"],
                file_name="paper_summary.md",
                mime="text/markdown",
            )

    else:
        st.info("Upload a paper to generate a summary.")


# =====================================
# TAB 3 — PAPER COMPARISON
# =====================================

with tab3:
    st.subheader("Compare Research Papers")

    if len(papers) >= 2:
        paper_labels = {
            f"{paper['title']} ({paper['paper_id']})":
                paper["paper_id"]
            for paper in papers
        }

        labels = list(paper_labels.keys())

        col1, col2 = st.columns(2)

        with col1:
            label_1 = st.selectbox(
                "Paper A",
                options=labels,
                index=0,
            )

        with col2:
            label_2 = st.selectbox(
                "Paper B",
                options=labels,
                index=1,
            )

        paper_id_1 = paper_labels[label_1]
        paper_id_2 = paper_labels[label_2]

        if st.button(
            "Compare Papers",
            type="primary",
        ):
            if paper_id_1 == paper_id_2:
                st.warning(
                    "Select two different papers."
                )

            else:
                with st.spinner(
                    "Comparing research papers..."
                ):
                    try:
                        result = api_request(
                            "POST",
                            "/papers/compare",
                            json={
                                "paper_id_1": paper_id_1,
                                "paper_id_2": paper_id_2,
                            },
                        )

                        st.session_state["comparison_result"] = (
                            result
                        )
                        st.session_state["comparison_ids"] = (
                            paper_id_1,
                            paper_id_2,
                        )

                    except (
                        requests.RequestException,
                        RuntimeError,
                    ) as error:
                        st.error(str(error))

        comparison_result = st.session_state.get(
            "comparison_result"
        )

        if (
            comparison_result
            and st.session_state.get("comparison_ids")
            == (paper_id_1, paper_id_2)
        ):
            st.markdown(
                comparison_result["comparison"]
            )

            st.download_button(
                "Download Comparison",
                data=comparison_result["comparison"],
                file_name="paper_comparison.md",
                mime="text/markdown",
            )

    else:
        st.info(
            "Upload at least two research papers "
            "to enable comparison."
        )
