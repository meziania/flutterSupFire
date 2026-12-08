from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import httpx

import brochure

app = FastAPI(title="Chatbot EMSI")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

MODEL_NAME = "llama3.2"
OLLAMA_URL = "http://127.0.0.1:11434/api/chat"
OLLAMA_OPTIONS = {"num_ctx": 2048, "num_predict": 300}


class ChatRequest(BaseModel):
    question: str


@app.on_event("startup")
async def startup() -> None:
    brochure.load_index()
    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            await client.post(
                OLLAMA_URL,
                json={"model": MODEL_NAME, "messages": [], "keep_alive": "30m"},
            )
    except httpx.HTTPError:
        pass


@app.get("/")
def home():
    return {"message": "FastAPI fonctionne !", "brochure": brochure.status()}


@app.get("/brochure")
def brochure_status():
    return brochure.status()


@app.post("/brochure")
async def upload_brochure(file: UploadFile = File(...)):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Choisis un fichier PDF.")
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Le fichier PDF est vide.")
    try:
        return await run_in_threadpool(brochure.index_pdf, data, file.filename)
    except Exception as error:
        raise HTTPException(
            status_code=400,
            detail=f"Impossible de lire ce PDF : {error}",
        ) from error


@app.delete("/brochure")
def remove_brochure():
    return brochure.clear()


@app.post("/chat")
async def chat(request: ChatRequest):
    question = request.question.strip()
    if not question:
        raise HTTPException(
            status_code=400,
            detail="La question ne doit pas être vide",
        )

    uses_document = brochure.status()["ready"]
    passages = brochure.relevant_passages(question) if uses_document else []
    content = brochure.build_prompt(question, passages) if uses_document else question

    payload = {
        "model": MODEL_NAME,
        "messages": [{"role": "user", "content": content}],
        "stream": False,
        "keep_alive": "30m",
        "options": OLLAMA_OPTIONS,
    }
    try:
        async with httpx.AsyncClient(timeout=180.0) as client:
            response = await client.post(OLLAMA_URL, json=payload)
            response.raise_for_status()
            data = response.json()
            answer = data["message"]["content"]
    except httpx.HTTPError as error:
        raise HTTPException(
            status_code=502,
            detail=f"Erreur Ollama : {error}",
        ) from error
    except (KeyError, ValueError) as error:
        raise HTTPException(
            status_code=502,
            detail="Réponse Ollama invalide",
        ) from error

    return {
        "answer": answer,
        "mode": "document" if uses_document else "libre",
        "sources": brochure.source_labels(passages),
    }
