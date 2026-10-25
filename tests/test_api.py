
"""
AXIOM - PHASE 9
Automated FastAPI Endpoint Testing

Run:
    python -m pytest tests/test_api.py -v

All AI and document operations are mocked.
No Gemini requests or ChromaDB changes are made.
"""

import pytest
from fastapi.testclient import TestClient

import paperpilot.api as api_module


client = TestClient(api_module.app)


# --------------------------------------
# TEST DATA
# --------------------------------------

MOCK_PAPERS = [
    {
        "paper_id": "paper_001",
        "title": "Attention Is All You Need",
        "chunks": 27,
    },
    {
        "paper_id": "paper_002",
        "title": "Retrieval-Augmented Generation",
        "chunks": 35,
    },
]


@pytest.fixture(autouse=True)
def mock_paper_library(monkeypatch):
    """
    Replace the real paper library with test data.
    This prevents tests from accessing stored PDFs.
    """
    monkeypatch.setattr(
        api_module,
        "list_papers",
        lambda: [paper.copy() for paper in MOCK_PAPERS],
    )


# --------------------------------------
# PART 1 - HEALTH CHECK
# --------------------------------------

def test_health_endpoint():
    response = client.get("/health")

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "ok"
    assert data["service"] == "PaperPilot API"


# --------------------------------------
# PART 2 - LIST PAPERS
# --------------------------------------

def test_list_papers():
    response = client.get("/papers")

    assert response.status_code == 200

    data = response.json()

    assert "papers" in data
    assert len(data["papers"]) == 2

    assert data["papers"][0]["paper_id"] == "paper_001"


# --------------------------------------
# PART 3 - SUCCESSFUL PDF UPLOAD
# --------------------------------------

def test_pdf_upload(monkeypatch):
    def fake_add_paper(file_bytes, filename):
        assert filename == "test_paper.pdf"
        assert file_bytes == b"%PDF-1.4 test content"

        return {
            "paper_id": "new_paper",
            "title": "Test Paper",
            "filename": filename,
            "chunks": 5,
        }

    monkeypatch.setattr(
        api_module,
        "add_paper",
        fake_add_paper,
    )

    response = client.post(
        "/papers/upload",
        files={
            "file": (
                "test_paper.pdf",
                b"%PDF-1.4 test content",
                "application/pdf",
            )
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["paper_id"] == "new_paper"
    assert data["chunks"] == 5


# --------------------------------------
# PART 4 - INVALID FILE TYPE
# --------------------------------------

def test_reject_non_pdf():
    response = client.post(
        "/papers/upload",
        files={
            "file": (
                "notes.txt",
                b"this is not a PDF",
                "text/plain",
            )
        },
    )

    assert response.status_code == 400
    assert "PDF" in response.json()["detail"]


# --------------------------------------
# PART 5 - EMPTY PDF
# --------------------------------------

def test_reject_empty_pdf():
    response = client.post(
        "/papers/upload",
        files={
            "file": (
                "empty.pdf",
                b"",
                "application/pdf",
            )
        },
    )

    assert response.status_code == 400
    assert "empty" in response.json()["detail"].lower()


# --------------------------------------
# PART 6 - SUCCESSFUL PAPER DELETION
# --------------------------------------

def test_delete_paper(monkeypatch):
    deleted_ids = []

    def fake_delete(paper_id):
        deleted_ids.append(paper_id)

    monkeypatch.setattr(
        api_module,
        "delete_paper",
        fake_delete,
    )

    response = client.delete("/papers/paper_001")

    assert response.status_code == 200
    assert response.json()["paper_id"] == "paper_001"
    assert deleted_ids == ["paper_001"]


# --------------------------------------
# PART 7 - UNKNOWN PAPER DELETION
# --------------------------------------

def test_delete_nonexistent_paper():
    response = client.delete("/papers/unknown_paper")

    assert response.status_code == 404


# --------------------------------------
# PART 8 - AI QUESTION ANSWERING
# --------------------------------------

def test_ask_question(monkeypatch):
    def fake_answer_question(question, paper_id, top_k):
        assert question == "What is self-attention?"
        assert paper_id == "paper_001"
        assert top_k == 5

        return {
            "answer": "Self-attention relates positions in a sequence.",
            "sources": [
                {
                    "paper_id": "paper_001",
                    "title": "Attention Is All You Need",
                    "page": 3,
                    "text": "Self-attention connects different positions.",
                }
            ],
        }

    monkeypatch.setattr(
        api_module,
        "answer_question",
        fake_answer_question,
    )

    response = client.post(
        "/ask",
        json={
            "question": "What is self-attention?",
            "paper_id": "paper_001",
            "top_k": 5,
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert "answer" in data
    assert len(data["sources"]) == 1


# --------------------------------------
# PART 9 - EMPTY QUESTION
# --------------------------------------

def test_reject_empty_question():
    response = client.post(
        "/ask",
        json={
            "question": "",
            "paper_id": "paper_001",
        },
    )

    # Pydantic rejects empty strings via min_length=1.
    assert response.status_code == 422


# --------------------------------------
# PART 10 - INVALID PAPER SELECTION
# --------------------------------------

def test_reject_unknown_paper_question():
    response = client.post(
        "/ask",
        json={
            "question": "Explain the methodology.",
            "paper_id": "unknown_paper",
        },
    )

    assert response.status_code == 404


# --------------------------------------
# PART 11 - PAPER SUMMARIZATION
# --------------------------------------

def test_summarize_paper(monkeypatch):
    def fake_summary(paper_id):
        assert paper_id == "paper_001"
        return "This paper introduces the Transformer."

    monkeypatch.setattr(
        api_module,
        "summarize_paper",
        fake_summary,
    )

    response = client.get(
        "/papers/paper_001/summary"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["paper_id"] == "paper_001"
    assert data["title"] == "Attention Is All You Need"
    assert "Transformer" in data["summary"]


# --------------------------------------
# PART 12 - INVALID PAPER SUMMARY
# --------------------------------------

def test_summarize_unknown_paper():
    response = client.get(
        "/papers/unknown_paper/summary"
    )

    assert response.status_code == 404


# --------------------------------------
# PART 13 - COMPARE TWO PAPERS
# --------------------------------------

def test_compare_papers(monkeypatch):
    def fake_compare(paper_id_1, paper_id_2):
        assert paper_id_1 == "paper_001"
        assert paper_id_2 == "paper_002"
        return "Transformer and RAG use attention differently."

    monkeypatch.setattr(
        api_module,
        "compare_papers",
        fake_compare,
    )

    response = client.post(
        "/papers/compare",
        json={
            "paper_id_1": "paper_001",
            "paper_id_2": "paper_002",
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert "comparison" in data
    assert data["paper_a"] == "paper_001"
    assert data["paper_b"] == "paper_002"


# --------------------------------------
# PART 14 - INVALID PAPER COMPARISON
# --------------------------------------

def test_compare_unknown_paper():
    response = client.post(
        "/papers/compare",
        json={
            "paper_id_1": "paper_001",
            "paper_id_2": "unknown_paper",
        },
    )

    assert response.status_code == 404


# --------------------------------------
# PART 15 - CORS PREFLIGHT
# --------------------------------------

def test_cors_preflight():
    response = client.options(
        "/papers/upload",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "POST",
        },
    )

    assert response.status_code == 200

    assert (
        response.headers.get("access-control-allow-origin")
        == "http://localhost:3000"
    )
