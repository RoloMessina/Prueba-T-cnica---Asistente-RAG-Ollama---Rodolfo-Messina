"""
Búsqueda semántica en ChromaDB.
Devuelve los top-k chunks más similares a la query, filtrados por threshold.
"""
import os

import chromadb
import ollama
from dotenv import load_dotenv

load_dotenv()

COLLECTION_NAME = "soporte_docs"
TOP_K = 3
SIMILARITY_THRESHOLD = 0.3
EMBED_MODEL = "nomic-embed-text:v1.5"

_ollama = ollama.Client(host=os.getenv("OLLAMA_HOST", "http://localhost:11434"))
_chroma = chromadb.HttpClient(
    host=os.getenv("CHROMA_HOST", "localhost"),
    port=int(os.getenv("CHROMA_PORT", 8000)),
)


def _embed_query(query: str) -> list[float]:
    response = _ollama.embed(model=EMBED_MODEL, input=query)
    return response.embeddings[0]


def retrieve(query: str) -> list[dict]:
    """
    Retorna lista de chunks relevantes con su contenido, fuente y similitud.
    Lista vacía si la colección no existe o ningún chunk supera el threshold.
    """
    try:
        collection = _chroma.get_collection(name=COLLECTION_NAME)
    except Exception:
        raise RuntimeError(
            f"La colección '{COLLECTION_NAME}' no existe. "
            "Ejecutá 'python -m app.ingest' primero."
        )

    count = collection.count()
    if count == 0:
        return []

    n_results = min(TOP_K, count)
    query_embedding = _embed_query(query)

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=n_results,
        include=["documents", "metadatas", "distances"],
    )

    chunks: list[dict] = []
    for doc, meta, dist in zip(
        results["documents"][0],
        results["metadatas"][0],
        results["distances"][0],
    ):
        # ChromaDB cosine distance: distance = 1 - cosine_similarity → similarity = 1 - distance
        similarity = 1.0 - dist
        if similarity >= SIMILARITY_THRESHOLD:
            chunks.append(
                {
                    "content": doc,
                    "source": meta.get("source", "desconocido"),
                    "similarity": round(similarity, 4),
                }
            )

    return chunks
