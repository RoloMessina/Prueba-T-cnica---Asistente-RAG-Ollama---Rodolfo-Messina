# soporte-rag-ollama

Sistema RAG (Retrieval-Augmented Generation) para soporte técnico usando **Ollama** como proveedor de LLM y embeddings. No requiere API key ni conexión a internet. Los usuarios preguntan vía webhook de n8n; FastAPI busca contexto en ChromaDB y responde usando el modelo local `qwen2.5:7b-instruct-q4_K_M`.

```
Usuario → n8n (webhook) → FastAPI /query → ChromaDB (retrieval) → Ollama → respuesta
```

> Esta es la versión local de [soporte-rag](../soporte-rag), con Ollama en lugar de OpenAI.

---

## Stack

| Componente | Tecnología |
|------------|-----------|
| Backend RAG | Python 3.11+ + FastAPI |
| Vector store | ChromaDB (Docker) |
| Orquestación | n8n (Docker) |
| LLM | Ollama — `qwen2.5:7b-instruct-q4_K_M` |
| Embeddings | Ollama — `nomic-embed-text:v1.5` |

---

## Requisitos previos

- Python 3.11 o superior
- Docker y Docker Compose
- [Ollama](https://ollama.com) instalado y corriendo localmente

### Instalar los modelos de Ollama

```bash
ollama pull qwen2.5:7b-instruct-q4_K_M
ollama pull nomic-embed-text:v1.5
```

Verificar que Ollama responde:

```bash
# Linux / macOS
curl http://localhost:11434/api/tags

# Windows (PowerShell)
Invoke-RestMethod http://localhost:11434/api/tags
```

---

## Variables de entorno (.env)

Copiar la plantilla:

```bash
# Linux / macOS
cp .env.example .env

# Windows (PowerShell)
Copy-Item .env.example .env
```

Variables disponibles en `.env.example`:

| Variable | Descripción |
|----------|-------------|
| `OLLAMA_HOST` | URL de Ollama (default: `http://localhost:11434`) |
| `CHROMA_HOST` | Host de ChromaDB — `localhost` si corre en Docker local |
| `CHROMA_PORT` | Puerto de ChromaDB (default: `8100`) |
| `FASTAPI_PORT` | Puerto de la API FastAPI (default: `8001`) |
| `N8N_PORT` | Puerto de n8n (default: `5679`) |

> **Importante:** nunca subas tu `.env` al repositorio. El archivo `.gitignore` ya lo excluye.

---

## Instalación paso a paso

### 1. Crear y activar el entorno virtual

```bash
python -m venv .venv

# Linux / macOS
source .venv/bin/activate

# Windows (PowerShell)
.venv\Scripts\Activate.ps1
```

### 2. Instalar dependencias

```bash
pip install -r requirements.txt
```

### 3. Configurar las variables de entorno

```bash
# Linux / macOS
cp .env.example .env

# Windows (PowerShell)
Copy-Item .env.example .env
```

El archivo `.env` por defecto ya funciona si Ollama corre en `http://localhost:11434`:

```env
OLLAMA_HOST=http://localhost:11434
CHROMA_HOST=localhost
CHROMA_PORT=8100
FASTAPI_PORT=8001
N8N_PORT=5679
```

### 4. Levantar ChromaDB y n8n con Docker

```bash
docker compose up -d
```

Verificar que ChromaDB esté healthy:

```bash
docker compose ps
```

Confirmar que responde:

```bash
# Linux / macOS
curl http://localhost:8100/api/v2/heartbeat

# Windows (PowerShell)
Invoke-RestMethod http://localhost:8100/api/v2/heartbeat
```

### 5. Ingestar los documentos

Este paso lee la carpeta `docs/`, divide el contenido en chunks, genera embeddings con `nomic-embed-text:v1.5` y los carga en ChromaDB. Soporta archivos `.txt`, `.md`, `.json` y `.pdf`.

```bash
python -m app.ingest
```

Salida esperada:

```
  Procesando: autenticacion.txt
  Procesando: errores_502.md
  Procesando: configuracion_servicios.json
  Procesando: acceso_dashboard.txt
  Procesando: errores-frecuentes.md
  Procesando: configuracion-servicios.md
  Procesando: acceso-dashboard.md

Total chunks: 42
Generando embeddings con Ollama (nomic-embed-text:v1.5)...
  20/42 embeddings listos
  40/42 embeddings listos
  42/42 embeddings listos

✓ Ingesta completada: 42 chunks en la colección 'soporte_docs'.
```

### 6. Iniciar la API FastAPI

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
```

La API está lista cuando aparece:

```
INFO:     Uvicorn running on http://0.0.0.0:8001 (Press CTRL+C to quit)
```

Verificar estado:

```bash
# Linux / macOS
curl http://localhost:8001/health

# Windows (PowerShell)
Invoke-RestMethod http://localhost:8001/health
```

Documentación interactiva: http://localhost:8001/docs

### 7. Importar y activar el workflow de n8n

1. Abrir n8n en el navegador: http://localhost:5679
2. Completar el registro inicial si es la primera vez
3. Hacer clic en **+** (nuevo workflow) → menú **⋯** (tres puntos) → **Import from file**
4. Seleccionar el archivo `n8n/workflow.json` del proyecto
5. Hacer clic en **Publish** (botón superior derecho) para activar el webhook

El webhook quedará activo en: `http://localhost:5679/webhook/soporte`

---

## Tiempos de respuesta

El tiempo de respuesta depende del modelo elegido y del hardware disponible:

| Modelo | Tamaño | Primera consulta | Consultas siguientes |
|--------|--------|-----------------|----------------------|
| `qwen2.5:7b-instruct-q4_K_M` | 4.7 GB | hasta 5 minutos | 1-2 minutos |
| `qwen2.5:3b` | ~2 GB | 1-2 minutos | 30-60 segundos |

La primera consulta es más lenta porque Ollama necesita cargar el modelo completo en RAM. Una vez cargado, las siguientes consultas son significativamente más rápidas. Para hardware con poca RAM se recomienda usar `qwen2.5:3b`.

---

## Pruebas

### Probar FastAPI directamente

```bash
# Linux / macOS
curl -X POST http://localhost:8001/query \
  -H "Content-Type: application/json" \
  -d '{"question": "Como reinicio el servicio de autenticacion?"}'

# Windows (PowerShell)
Invoke-RestMethod -Method POST -Uri http://localhost:8001/query `
  -ContentType "application/json" `
  -Body '{"question": "Como reinicio el servicio de autenticacion?"}' `
  -TimeoutSec 600
```

Respuesta esperada:

```json
{
  "answer": "Para reiniciar el servicio de autenticación...",
  "sources": ["autenticacion.txt"],
  "chunks_found": 2
}
```

### Probar el flujo completo vía n8n

```bash
# Linux / macOS
curl -X POST http://localhost:5679/webhook/soporte \
  -H "Content-Type: application/json" \
  -d '{"question": "Que causa un error 502?"}'

# Windows (PowerShell)
Invoke-RestMethod -Method POST -Uri http://localhost:5679/webhook/soporte `
  -ContentType "application/json" `
  -Body '{"question": "Que causa un error 502?"}' `
  -TimeoutSec 600
```

### Casos de prueba sugeridos

```powershell
# Pregunta con respuesta en los docs
Invoke-RestMethod -Method POST -Uri http://localhost:8001/query `
  -ContentType "application/json" `
  -Body '{"question": "Como configuro MFA?"}' `
  -TimeoutSec 600

# Pregunta sin información en los docs (debe indicar que no tiene info)
Invoke-RestMethod -Method POST -Uri http://localhost:8001/query `
  -ContentType "application/json" `
  -Body '{"question": "Cual es el precio del plan enterprise?"}' `
  -TimeoutSec 600

# Pregunta vacía (debe devolver error 422)
Invoke-RestMethod -Method POST -Uri http://localhost:8001/query `
  -ContentType "application/json" `
  -Body '{"question": ""}'
```

---

## Agregar nuevos documentos

1. Copiar el archivo a la carpeta `docs/` — soporta `.txt`, `.md`, `.json` y `.pdf`
2. Volver a ejecutar la ingesta:

```bash
python -m app.ingest
```

La ingesta elimina y recrea la colección completa, por lo que todos los documentos se re-ingresan.

---

## Arquitectura detallada

```
docs/
  *.txt / *.md / *.json / *.pdf
        │
        ▼ (python -m app.ingest)
  ┌─────────────┐    embeddings     ┌──────────────┐
  │  ingest.py  │ ──────────────▶  │   ChromaDB   │
  │  (chunking) │  nomic-embed-    │  (Docker)    │
  └─────────────┘  text:v1.5       └──────────────┘
        │                                 │
        │ Ollama (host)                   │ query similar chunks
        ▼                                 ▼
  ┌──────────────┐              ┌───────────────────────┐
  │    Ollama    │              │    FastAPI /query      │
  │ localhost:   │ ◀──────────  │                        │
  │   11434      │              │  retriever.py          │
  └──────────────┘              │  + llm.py              │
                                └───────────────────────┘
                                          ▲
Usuario                                   │
  │  POST /webhook/soporte                │
  ▼                                       │
┌──────┐   HTTP Request                   │
│  n8n │ ─────────────────────────────▶  │
│      │ ◀─────────────────────────────  │
└──────┘   JSON response
```

### Parámetros del sistema

| Parámetro | Valor | Descripción |
|-----------|-------|-------------|
| Chunk size | 500 tokens | Tamaño de cada fragmento |
| Chunk overlap | 50 tokens | Superposición entre chunks |
| Top-k retrieval | 3 | Chunks más similares a recuperar |
| Similarity threshold | 0.30 | Por debajo de este valor se indica falta de info |
| LLM | qwen2.5:7b-instruct-q4_K_M | Modelo local para generación de respuesta |
| Embeddings | nomic-embed-text:v1.5 | Modelo local para embeddings |
| Embed batch size | 20 | Chunks por llamada a Ollama |

---

## Resolución de problemas

### Ollama no responde

```bash
# Verificar que Ollama está corriendo
ollama list

# Iniciar Ollama si no está activo (Linux/macOS)
ollama serve

# Verificar el endpoint
curl http://localhost:11434/api/tags
```

### Modelo no encontrado en Ollama

```bash
# Descargar los modelos necesarios
ollama pull qwen2.5:7b-instruct-q4_K_M
ollama pull nomic-embed-text:v1.5
```

### ChromaDB no responde

```bash
docker compose logs chromadb
docker compose restart chromadb
```

### Error "Collection 'soporte_docs' no existe"

La ingesta no se ejecutó o falló. Correr:

```bash
python -m app.ingest
```

### n8n no puede llamar a FastAPI (connection refused)

En Linux, `host.docker.internal` requiere Docker 20.10+. Si falla, obtener la IP del gateway:

```bash
docker network inspect bridge | grep Gateway
```

En n8n, editar el nodo "Llamar a FastAPI RAG" y reemplazar `host.docker.internal` por la IP obtenida (ej: `172.17.0.1`).

### La API responde "No tengo información suficiente"

- Verificar que la ingesta se ejecutó correctamente
- Verificar que el documento relevante esté en `docs/`
- Reformular la pregunta con términos más cercanos al contenido del documento

### Error 422 en FastAPI

La pregunta está vacía o el JSON tiene formato incorrecto. El body debe ser `{"question": "texto no vacío"}`.

### Las respuestas de Ollama son lentas

Es normal en la primera consulta (carga del modelo en memoria). Las siguientes son más rápidas. Si el hardware es limitado, considerá un modelo más pequeño como `qwen2.5:3b`.

### ImportError al iniciar uvicorn

Ejecutar siempre desde la raíz del proyecto:

```bash
# Correcto
uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload

# Incorrecto
cd app && uvicorn main:app
```

---

## Detener los servicios

```bash
# Detener los contenedores
docker compose down

# Detener y eliminar volúmenes (borra los datos de ChromaDB y n8n)
docker compose down -v
```
