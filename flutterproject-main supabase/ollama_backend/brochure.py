import base64
import json
import re
from pathlib import Path

import fitz
import httpx

DATA_DIR = Path(__file__).resolve().parent / "data"
INDEX_PATH = DATA_DIR / "index.json"
OLLAMA_CHAT = "http://127.0.0.1:11434/api/chat"
TEXT_MODEL = "llama3.2"
VISION_CANDIDATES = ("moondream", "llava", "llama3.2-vision")
STOP_WORDS = {
    "le", "la", "les", "de", "des", "du", "un", "une", "et", "ou", "a", "au",
    "aux", "en", "pour", "sur", "dans", "par", "est", "sont", "que", "qui",
    "quoi", "quel", "quelle", "quels", "quelles", "comment", "combien",
    "apres", "après", "selon", "d", "l", "avec", "son", "sa", "ses", "ce",
    "cette", "ces", "il", "elle", "ne", "pas", "plus", "y", "t",
}

_passages: list[dict] = []
_document_name = ""


def load_index() -> None:
    global _passages, _document_name
    if not INDEX_PATH.exists():
        return
    saved = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
    _document_name = saved.get("name", "")
    _passages = saved.get("passages", [])


def status() -> dict:
    return {
        "ready": bool(_passages),
        "name": _document_name,
        "passages": len(_passages),
    }


def _vision_model() -> str | None:
    try:
        response = httpx.get("http://127.0.0.1:11434/api/tags", timeout=5)
        response.raise_for_status()
        names = [item.get("name", "") for item in response.json().get("models", [])]
    except httpx.HTTPError:
        return None
    for candidate in VISION_CANDIDATES:
        if any(name == candidate or name.startswith(f"{candidate}:") for name in names):
            return candidate
    return None


def _describe_image(png: bytes, page_number: int) -> str:
    model = _vision_model()
    if model is None:
        return (
            f"Image de la page {page_number}. "
            "Le modèle visuel n'est pas installé. "
            "Commande : ollama pull moondream"
        )
    payload = {
        "model": model,
        "messages": [
            {
                "role": "user",
                "content": (
                    "Décris cette image en français. Relève tous les chiffres, "
                    "noms, campus, centres, élèves et filières visibles."
                ),
                "images": [base64.b64encode(png).decode("ascii")],
            }
        ],
        "stream": False,
    }
    try:
        response = httpx.post(OLLAMA_CHAT, json=payload, timeout=180)
        response.raise_for_status()
        content = response.json()["message"]["content"].strip()
        return content or f"Image de la page {page_number} sans description."
    except (httpx.HTTPError, KeyError, ValueError) as error:
        return f"Image de la page {page_number}. Description impossible : {error}"


def _page_png(page: fitz.Page) -> bytes:
    pixmap = page.get_pixmap(matrix=fitz.Matrix(1.2, 1.2), alpha=False)
    return pixmap.tobytes("png")


def index_pdf(data: bytes, filename: str) -> dict:
    global _passages, _document_name
    document = fitz.open(stream=data, filetype="pdf")
    passages: list[dict] = []
    for number, page in enumerate(document, start=1):
        text = page.get_text("text").strip()
        if text:
            passages.append({"page": number, "kind": "texte", "content": text})
        try:
            finder = page.find_tables()
            for table in finder.tables:
                markdown = table.to_markdown().strip()
                if markdown:
                    passages.append(
                        {"page": number, "kind": "tableau", "content": markdown}
                    )
        except Exception:
            pass
        images = page.get_images()
        drawings = page.get_drawings()
        looks_visual = bool(images) or len(drawings) > 15
        if looks_visual:
            description = _describe_image(_page_png(page), number)
            passages.append(
                {"page": number, "kind": "image", "content": description}
            )
    document.close()
    _passages = passages
    _document_name = filename
    DATA_DIR.mkdir(exist_ok=True)
    INDEX_PATH.write_text(
        json.dumps({"name": filename, "passages": passages}, ensure_ascii=False),
        encoding="utf-8",
    )
    return status()


def _tokens(text: str) -> set[str]:
    words = re.findall(r"[a-zA-ZÀ-ÿ0-9]+", text.lower())
    return {word for word in words if word not in STOP_WORDS and len(word) > 1}


def relevant_passages(question: str, limit: int = 4) -> list[dict]:
    question_words = _tokens(question)
    lowered = question.lower()
    prefers_table = any(word in lowered for word in ("tableau", "schéma", "schema", "filière", "filiere"))
    prefers_image = any(word in lowered for word in ("image", "infographie", "campus", "visuel"))
    ranked = []
    for passage in _passages:
        overlap = question_words & _tokens(passage["content"])
        score = len(overlap)
        if prefers_table and passage["kind"] == "tableau":
            score += 3
        if prefers_image and passage["kind"] == "image":
            score += 3
        if score:
            ranked.append((score, passage))
    ranked.sort(key=lambda item: item[0], reverse=True)
    return [passage for _, passage in ranked[:limit]]


def build_prompt(question: str, passages: list[dict]) -> str:
    if not passages:
        return (
            "Aucun passage de la brochure ne correspond à la question. "
            "Dis clairement que l'information n'a pas été trouvée.\n\n"
            f"Question : {question}"
        )
    context = "\n\n".join(
        f"[Page {item['page']} — {item['kind']}]\n{item['content']}"
        for item in passages
    )
    return (
        "Tu réponds en français uniquement à partir des extraits de la brochure EMSI. "
        "Cite le numéro de page. N'invente pas un chiffre absent du contexte.\n\n"
        f"Extraits :\n{context}\n\n"
        f"Question : {question}"
    )


def source_labels(passages: list[dict]) -> list[str]:
    labels = []
    for item in passages:
        label = f"Page {item['page']} — {item['kind']}"
        if label not in labels:
            labels.append(label)
    return labels
