
from fastapi import FastAPI, UploadFile, File, HTTPException
from pydantic import BaseModel, Field

from .documents import add_paper, list_papers, delete_paper
from .llm import answer_question
from fastapi.middleware.cors import CORSMiddleware
from .analysis import summarize_paper, compare_papers
app = FastAPI(
    title="PaperPilot API",
    description="Research paper assistant powered by RAG",
    version="1.0.0",
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)

class AskRequest(BaseModel):
    question: str = Field(min_length=1)
    paper_id: str | None = None
    top_k: int = Field(default=10, ge=1, le=20)


@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": "PaperPilot API",
    }


@app.get("/papers")
def get_papers():
    return {"papers": list_papers()}


@app.post("/papers/upload")
async def upload_paper(file: UploadFile = File(...)):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are supported.",
        )

    try:
        file_bytes = await file.read()

        if not file_bytes:
            raise HTTPException(
                status_code=400,
                detail="Uploaded file is empty.",
            )

        result = add_paper(
            file_bytes=file_bytes,
            filename=file.filename,
        )

        return result

    except HTTPException:
        raise

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"PDF processing failed: {error}",
        )

    finally:
        await file.close()


@app.delete("/papers/{paper_id}")
def remove_paper(paper_id: str):
    papers = list_papers()

    if not any(p["paper_id"] == paper_id for p in papers):
        raise HTTPException(
            status_code=404,
            detail="Paper not found.",
        )

    try:
        delete_paper(paper_id)
        return {
            "message": "Paper deleted successfully.",
            "paper_id": paper_id,
        }

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Delete failed: {error}",
        )


@app.post("/ask")
def ask_question(request: AskRequest):
    if not request.question.strip():
        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty.",
        )

    papers = list_papers()

    if request.paper_id and not any(
        p["paper_id"] == request.paper_id for p in papers
    ):
        raise HTTPException(
            status_code=404,
            detail="Selected paper not found.",
        )

    try:
        result = answer_question(
            question=request.question,
            paper_id=request.paper_id,
            top_k=request.top_k,
        )

        return result

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Answer generation failed: {error}",
        )

class CompareRequest(BaseModel):
    paper_id_1: str
    paper_id_2: str


@app.get("/papers/{paper_id}/summary")
def get_paper_summary(paper_id: str):
    papers = list_papers()

    if not any(p["paper_id"] == paper_id for p in papers):
        raise HTTPException(
            status_code=404,
            detail="Paper not found.",
        )

    try:
        summary = summarize_paper(paper_id)
        return {
            "paper_id": paper_id,
            "title": next(
                p["title"] for p in papers
                if p["paper_id"] == paper_id
            ),
            "summary": summary,
        }
    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Summarization failed: {error}",
        )


@app.post("/papers/compare")
def compare_research_papers(request: CompareRequest):
    papers = list_papers()

    ids = {p["paper_id"] for p in papers}

    if request.paper_id_1 not in ids or request.paper_id_2 not in ids:
        raise HTTPException(
            status_code=404,
            detail="One or both papers were not found.",
        )

    try:
        comparison = compare_papers(
            request.paper_id_1,
            request.paper_id_2,
        )

        return {
            "paper_a": request.paper_id_1,
            "paper_b": request.paper_id_2,
            "comparison": comparison,
        }
    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Comparison failed: {error}",
        )
