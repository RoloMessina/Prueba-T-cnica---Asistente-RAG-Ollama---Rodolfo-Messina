"""
Construye el prompt con los chunks recuperados y llama a Ollama qwen2.5:7b-instruct-q4_K_M.
"""
import os

import ollama
from dotenv import load_dotenv

load_dotenv()

_client = ollama.Client(host=os.getenv("OLLAMA_HOST", "http://localhost:11434"))

LLM_MODEL = "qwen2.5:7b-instruct-q4_K_M"

_SYSTEM_PROMPT = (
    "Eres un asistente de soporte técnico. "
    "Responde únicamente basándote en el contexto proporcionado. "
    "Si el contexto no contiene información suficiente para responder, "
    "indicá explícitamente que no tenés esa información. "
    "Sé conciso, claro y profesional. Responde siempre en español."
)

NO_INFO = (
    "No tengo información suficiente en mi base de conocimiento para responder esta pregunta. "
    "Por favor, contactá al equipo de soporte para obtener asistencia adicional."
)


def _build_context(chunks: list[dict]) -> str:
    parts = [
        f"[Fuente {i}: {c['source']}]\n{c['content']}"
        for i, c in enumerate(chunks, 1)
    ]
    return "\n\n---\n\n".join(parts)


def generate_answer(question: str, chunks: list[dict]) -> str:
    """
    Genera una respuesta usando los chunks como contexto.
    Retorna un mensaje explicativo si no hay chunks relevantes o si Ollama falla.
    """
    if not chunks:
        return NO_INFO

    context = _build_context(chunks)
    user_message = (
        f"Contexto de la base de conocimiento:\n\n{context}\n\n"
        f"---\n\nPregunta del usuario: {question}\n\n"
        "Responde basándote exclusivamente en el contexto anterior."
    )

    try:
        response = _client.chat(
            model=LLM_MODEL,
            messages=[
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": user_message},
            ],
            options={"temperature": 0.2, "num_predict": 800},
        )
        return response.message.content.strip()

    except ollama.ResponseError as e:
        return f"Error del modelo Ollama ({e.status_code}): {e.error}"
    except Exception as e:
        msg = str(e).lower()
        if "connect" in msg or "connection" in msg:
            return (
                "No se pudo conectar a Ollama. "
                "Verificá que Ollama esté corriendo en "
                f"{os.getenv('OLLAMA_HOST', 'http://localhost:11434')}."
            )
        return f"Error inesperado al llamar a Ollama: {e}"
