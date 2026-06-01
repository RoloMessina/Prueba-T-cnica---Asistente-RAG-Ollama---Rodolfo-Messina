"""
FastAPI — expone POST /query para el sistema RAG de soporte.
Ejecutar: uvicorn app.main:app --reload --port 8001
"""
import logging
import os

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, field_validator
from dotenv import load_dotenv

from app.retriever import retrieve
from app.llm import generate_answer

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("soporte-rag")

app = FastAPI(
    title="Soporte RAG API",
    description="API RAG para soporte técnico basado en ChromaDB + Ollama",
    version="1.0.0",
)


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class QueryRequest(BaseModel):
    question: str

    @field_validator("question")
    @classmethod
    def not_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("La pregunta no puede estar vacía")
        return v.strip()


class QueryResponse(BaseModel):
    answer: str
    sources: list[str]
    chunks_found: int


# ---------------------------------------------------------------------------
# Manejador global de errores de validación
# ---------------------------------------------------------------------------

@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception(f"Error no manejado en {request.url.path}: {exc}")
    return JSONResponse(
        status_code=500,
        content={"detail": "Error interno del servidor. Intentá de nuevo más tarde."},
    )


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.get("/health", tags=["Infraestructura"])
def health():
    return {"status": "ok"}


@app.post("/query", response_model=QueryResponse, tags=["RAG"])
def query(request: QueryRequest):
    """
    Recibe una pregunta, recupera chunks relevantes de ChromaDB
    y genera una respuesta con Ollama qwen2.5:7b-instruct-q4_K_M.
    """
    logger.info(f"Pregunta recibida: {request.question[:120]!r}")

    try:
        chunks = retrieve(request.question)
    except RuntimeError as e:
        logger.error(f"Error de ChromaDB: {e}")
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        logger.error(f"Error inesperado en retriever: {e}")
        raise HTTPException(
            status_code=503,
            detail="Error al acceder a la base de conocimiento. Verificá que ChromaDB esté corriendo.",
        )

    answer = generate_answer(request.question, chunks)
    sources = sorted({c["source"] for c in chunks})

    logger.info(f"Respuesta generada | chunks={len(chunks)} | fuentes={sources}")

    return QueryResponse(
        answer=answer,
        sources=sources,
        chunks_found=len(chunks),
    )
