from pathlib import Path

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

import chromadb

BASE_DIR = Path(__file__).resolve().parent
DOCUMENTS_DIR = BASE_DIR / "documents"
CHROMA_DIR = BASE_DIR / "chroma_db"
OLLAMA_URL = "http://127.0.0.1:11434/api/generate"
MODEL_NAME = "llama3.2"
CHUNK_SIZE = 700

app = FastAPI(title="Chatbot documentaire")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

chroma = chromadb.PersistentClient(path=str(CHROMA_DIR))
collection = chroma.get_or_create_collection(name="documents")


class AskRequest(BaseModel):
    question: str


def split_text(text: str) -> list[str]:
    paragraphs = [part.strip() for part in text.split("\n\n") if part.strip()]
    chunks: list[str] = []
    current = ""
    for paragraph in paragraphs:
        if len(current) + len(paragraph) + 2 <= CHUNK_SIZE:
            current = f"{current}\n\n{paragraph}".strip()
        else:
            if current:
                chunks.append(current)
            current = paragraph
    if current:
        chunks.append(current)
    return chunks


def index_documents() -> int:
    if collection.count() > 0:
        return collection.count()

    ids: list[str] = []
    documents: list[str] = []
    metadatas: list[dict] = []

    for path in sorted(DOCUMENTS_DIR.glob("*.txt")):
        chunks = split_text(path.read_text(encoding="utf-8"))
        for index, chunk in enumerate(chunks):
            ids.append(f"{path.name}-{index}")
            documents.append(chunk)
            metadatas.append({"source": path.name})

    if documents:
        collection.add(ids=ids, documents=documents, metadatas=metadatas)
    return collection.count()


def search_context(question: str) -> tuple[str, list[str]]:
    if collection.count() == 0:
        return "", []

    result = collection.query(query_texts=[question], n_results=3)
    documents = result.get("documents") or [[]]
    metadatas = result.get("metadatas") or [[]]
    passages = documents[0] if documents else []
    sources = []
    for metadata in metadatas[0] if metadatas else []:
        source = (metadata or {}).get("source")
        if source and source not in sources:
            sources.append(source)
    context = "\n\n".join(passages)
    return context, sources


def build_prompt(question: str, context: str) -> str:
    if not context:
        return (
            "Réponds en français à la question suivante. "
            "Aucun document n'est indexé.\n\n"
            f"Question : {question}"
        )
    return (
        "Tu es un assistant documentaire. Réponds en français, "
        "uniquement à partir du contexte fourni. "
        "Si le contexte ne contient pas la réponse, dis-le clairement.\n\n"
        f"Contexte :\n{context}\n\n"
        f"Question : {question}"
    )


@app.on_event("startup")
def startup() -> None:
    DOCUMENTS_DIR.mkdir(exist_ok=True)
    index_documents()


@app.get("/")
def health() -> dict:
    return {
        "status": "ok",
        "model": MODEL_NAME,
        "indexed_passages": collection.count(),
    }


@app.post("/ask")
def ask(request: AskRequest) -> dict:
    question = request.question.strip()
    if not question:
        return {"answer": "Écris une question.", "sources": []}

    context, sources = search_context(question)
    prompt = build_prompt(question, context)

    try:
        response = httpx.post(
            OLLAMA_URL,
            json={"model": MODEL_NAME, "prompt": prompt, "stream": False},
            timeout=180,
        )
        response.raise_for_status()
        answer = response.json().get("response", "").strip()
    except httpx.HTTPError as error:
        answer = (
            "Ollama n'a pas répondu. Vérifie que le modèle llama3.2 est lancé "
            f"sur le port 11434. Détail : {error}"
        )
        sources = []

    if not answer:
        answer = "Le modèle n'a renvoyé aucune réponse."
    return {"answer": answer, "sources": sources}
