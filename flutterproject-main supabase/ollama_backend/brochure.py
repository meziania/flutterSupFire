import base64
import hashlib
import json
import re
import threading
from pathlib import Path

import fitz
import httpx

DATA_DIR = Path(__file__).resolve().parent / "data"
INDEX_PATH = DATA_DIR / "index.json"
OLLAMA_CHAT = "http://127.0.0.1:11434/api/chat"
VISION_CANDIDATES = ("moondream", "llava", "llama3.2-vision")
CHUNK_SIZE = 700
MIN_IMAGE_AREA = 0.15
STOP_WORDS = {
    "le", "la", "les", "de", "des", "du", "un", "une", "et", "ou", "a", "au",
    "aux", "en", "pour", "sur", "dans", "par", "est", "sont", "que", "qui",
    "quoi", "quel", "quelle", "quels", "quelles", "comment", "combien",
    "apres", "après", "selon", "d", "l", "avec", "son", "sa", "ses", "ce",
    "cette", "ces", "il", "elle", "ne", "pas", "plus", "y", "t", "moi",
    "donnez", "donne", "explique",
}
SUMMARY_WORDS = ("résumé", "resume", "résume", "résumer", "resumer", "sommaire")

_lock = threading.Lock()
_passages: list[dict] = []
_document_name = ""
_document_hash = ""
_images_pending = 0


def load_index() -> None:
    global _passages, _document_name, _document_hash
    if not INDEX_PATH.exists():
        return
    saved = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
    _document_name = saved.get("name", "")
    _document_hash = saved.get("hash", "")
    _passages = saved.get("passages", [])


def _save() -> None:
    DATA_DIR.mkdir(exist_ok=True)
    INDEX_PATH.write_text(
        json.dumps(
            {"name": _document_name, "hash": _document_hash, "passages": _passages},
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )


def _status() -> dict:
    return {
        "ready": bool(_passages),
        "name": _document_name,
        "passages": len(_passages),
        "images_pending": _images_pending,
    }


def status() -> dict:
    with _lock:
        return _status()


def clear() -> dict:
    global _passages, _document_name, _document_hash, _images_pending
    with _lock:
        _passages = []
        _document_name = ""
        _document_hash = ""
        _images_pending = 0
        if INDEX_PATH.exists():
            INDEX_PATH.unlink()
        return _status()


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


def _describe_image(model: str, png: bytes, page_number: int) -> str:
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
        "options": {"num_predict": 200},
    }
    try:
        response = httpx.post(OLLAMA_CHAT, json=payload, timeout=300)
        response.raise_for_status()
        content = response.json()["message"]["content"].strip()
        return content or f"Image de la page {page_number} sans description."
    except (httpx.HTTPError, KeyError, ValueError) as error:
        return f"Image de la page {page_number}. Description impossible : {error}"


def _image_coverage(page: fitz.Page) -> float:
    page_area = abs(page.rect) or 1
    covered = 0.0
    for info in page.get_image_info():
        covered += abs(fitz.Rect(info["bbox"]) & page.rect)
    return covered / page_area


def _chunks(text: str) -> list[str]:
    paragraphs = [part.strip() for part in re.split(r"\n\s*\n", text) if part.strip()]
    chunks, current = [], ""
    for paragraph in paragraphs or [text]:
        if current and len(current) + len(paragraph) > CHUNK_SIZE:
            chunks.append(current)
            current = ""
        current = f"{current}\n{paragraph}".strip()
        while len(current) > CHUNK_SIZE:
            chunks.append(current[:CHUNK_SIZE])
            current = current[CHUNK_SIZE:]
    if current:
        chunks.append(current)
    return chunks


def _describe_pages_in_background(document_hash: str, pages: list[tuple[int, bytes]]) -> None:
    global _images_pending
    model = _vision_model()
    for number, png in pages:
        if model is None:
            description = (
                f"Image de la page {number}. Le modèle visuel n'est pas installé. "
                "Commande : ollama pull moondream"
            )
        else:
            description = _describe_image(model, png, number)
        with _lock:
            if document_hash != _document_hash:
                return
            _passages.append({"page": number, "kind": "image", "content": description})
            _images_pending -= 1
            _save()


def index_pdf(data: bytes, filename: str) -> dict:
    global _passages, _document_name, _document_hash, _images_pending
    document_hash = hashlib.sha256(data).hexdigest()
    with _lock:
        if document_hash == _document_hash and _passages:
            _document_name = filename
            return _status()

    document = fitz.open(stream=data, filetype="pdf")
    passages: list[dict] = []
    visual_pages: list[tuple[int, bytes]] = []
    for number, page in enumerate(document, start=1):
        text = page.get_text("text").strip()
        for chunk in _chunks(text) if text else []:
            passages.append({"page": number, "kind": "texte", "content": chunk})
        try:
            for table in page.find_tables().tables:
                markdown = table.to_markdown().strip()
                if markdown:
                    passages.append(
                        {"page": number, "kind": "tableau", "content": markdown[:1500]}
                    )
        except Exception:
            pass
        if _image_coverage(page) >= MIN_IMAGE_AREA:
            pixmap = page.get_pixmap(matrix=fitz.Matrix(0.8, 0.8), alpha=False)
            visual_pages.append((number, pixmap.tobytes("png")))
    document.close()

    with _lock:
        _passages = passages
        _document_name = filename
        _document_hash = document_hash
        _images_pending = len(visual_pages)
        _save()
        result = _status()

    if visual_pages:
        threading.Thread(
            target=_describe_pages_in_background,
            args=(document_hash, visual_pages),
            daemon=True,
        ).start()
    return result


def _tokens(text: str) -> set[str]:
    words = re.findall(r"[a-zA-ZÀ-ÿ0-9]+", text.lower())
    return {
        word for word in words
        if word not in STOP_WORDS and word not in SUMMARY_WORDS and len(word) > 1
    }


def relevant_passages(question: str, limit: int = 3) -> list[dict]:
    with _lock:
        passages = list(_passages)
    lowered = question.lower()
    if any(word in lowered for word in SUMMARY_WORDS):
        texts = [passage for passage in passages if passage["kind"] == "texte"]
        step = max(1, len(texts) // 5)
        return texts[::step][:5]

    question_words = _tokens(question)
    prefers_table = any(word in lowered for word in ("tableau", "schéma", "schema", "filière", "filiere"))
    prefers_image = any(word in lowered for word in ("image", "infographie", "campus", "visuel"))
    ranked = []
    for passage in passages:
        score = len(question_words & _tokens(passage["content"]))
        if score and prefers_table and passage["kind"] == "tableau":
            score += 3
        if score and prefers_image and passage["kind"] == "image":
            score += 3
        if score:
            ranked.append((score, passage))
    ranked.sort(key=lambda item: item[0], reverse=True)
    return [passage for _, passage in ranked[:limit]]


def build_prompt(question: str, passages: list[dict]) -> str:
    if not passages:
        return (
            "Aucun passage du document chargé ne correspond à la question. "
            "Réponds en français que l'information n'a pas été trouvée dans le document.\n\n"
            f"Question : {question}"
        )
    context = "\n\n".join(
        f"[Page {item['page']} — {item['kind']}]\n{item['content']}"
        for item in passages
    )
    return (
        "Réponds en français, en quelques phrases, uniquement à partir des extraits "
        "du document. Cite le numéro de page. N'invente pas un chiffre absent.\n\n"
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
