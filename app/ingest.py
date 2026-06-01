"""
Script de ingesta: lee /docs, aplica chunking, genera embeddings y carga ChromaDB.
Ejecutar desde la raíz del proyecto: python -m app.ingest
"""
import os
import json
import re
import sys
from pathlib import Path

import tiktoken
from pypdf import PdfReader
import chromadb
import ollama
from dotenv import load_dotenv

load_dotenv()

DOCS_DIR = Path(__file__).parent.parent / "docs"
CHUNK_SIZE = 500
CHUNK_OVERLAP = 50
COLLECTION_NAME = "soporte_docs"
EMBED_MODEL = "nomic-embed-text:v1.5"
EMBED_BATCH_SIZE = 20

_ollama = ollama.Client(host=os.getenv("OLLAMA_HOST", "http://localhost:11434"))
_chroma = chromadb.HttpClient(
    host=os.getenv("CHROMA_HOST", "localhost"),
    port=int(os.getenv("CHROMA_PORT", 8000)),
)
_tokenizer = tiktoken.get_encoding("cl100k_base")


def _read_file(path: Path) -> str:
    if path.suffix.lower() == ".pdf":
        reader = PdfReader(str(path))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        data = json.loads(text)
        return json.dumps(data, ensure_ascii=False, indent=2)
    return text


def _clean(text: str) -> str:
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()


def _chunk(text: str) -> list[str]:
    tokens = _tokenizer.encode(text)
    chunks: list[str] = []
    start = 0
    while start < len(tokens):
        end = min(start + CHUNK_SIZE, len(tokens))
        chunks.append(_tokenizer.decode(tokens[start:end]))
        if end == len(tokens):
            break
        start += CHUNK_SIZE - CHUNK_OVERLAP
    return chunks


def _embed(texts: list[str]) -> list[list[float]]:
    response = _ollama.embed(model=EMBED_MODEL, input=texts)
    return response.embeddings


def ingest_docs() -> None:
    supported = {".txt", ".md", ".json", ".pdf"}
    doc_files = [p for p in DOCS_DIR.iterdir() if p.suffix.lower() in supported]

    if not doc_files:
        print(f"No se encontraron documentos en {DOCS_DIR}", file=sys.stderr)
        sys.exit(1)

    ids: list[str] = []
    texts: list[str] = []
    metadatas: list[dict] = []

    for path in doc_files:
        print(f"  Procesando: {path.name}")
        raw = _read_file(path)
        chunks = _chunk(_clean(raw))
        for i, chunk in enumerate(chunks):
            ids.append(f"{path.stem}_chunk_{i}")
            texts.append(chunk)
            metadatas.append({"source": path.name, "chunk_index": i, "total_chunks": len(chunks)})

    print(f"\nTotal chunks: {len(texts)}")
    print("Generando embeddings con Ollama (nomic-embed-text:v1.5)...")

    embeddings: list[list[float]] = []
    for i in range(0, len(texts), EMBED_BATCH_SIZE):
        batch = texts[i : i + EMBED_BATCH_SIZE]
        embeddings.extend(_embed(batch))
        print(f"  {min(i + EMBED_BATCH_SIZE, len(texts))}/{len(texts)} embeddings listos")

    # Recrear la colección para tener datos frescos
    try:
        _chroma.delete_collection(COLLECTION_NAME)
        print(f"Colección '{COLLECTION_NAME}' eliminada (será recreada).")
    except Exception:
        pass

    collection = _chroma.create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )

    collection.add(ids=ids, documents=texts, embeddings=embeddings, metadatas=metadatas)
    print(f"\n✓ Ingesta completada: {len(texts)} chunks en la colección '{COLLECTION_NAME}'.")


if __name__ == "__main__":
    ingest_docs()
