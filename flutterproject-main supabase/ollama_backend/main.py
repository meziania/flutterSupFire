from fastapi import FastAPI, File, HTTPException, UploadFile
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


class ChatRequest(BaseModel):
    question: str


@app.on_event("startup")
def startup() -> None:
    brochure.load_index()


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
        return brochure.index_pdf(data, file.filename)
    except Exception as error:
        raise HTTPException(
            status_code=400,
            detail=f"Impossible de lire ce PDF : {error}",
        ) from error


@app.post("/chat")
async def chat(request: ChatRequest):
    question = request.question.strip()
    if not question:
        raise HTTPException(
            status_code=400,
            detail="La question ne doit pas être vide",
        )
    if not brochure.status()["ready"]:
        raise HTTPException(
            status_code=400,
            detail="Charge d'abord la brochure EMSI.",
        )

    passages = brochure.relevant_passages(question)
    payload = {
        "model": MODEL_NAME,
        "messages": [
            {"role": "user", "content": brochure.build_prompt(question, passages)},
        ],
        "stream": False,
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

    return {"answer": answer, "sources": brochure.source_labels(passages)}
