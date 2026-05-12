"""
J.A.R.V.I.S. — Knowledge Base Plugin  v1.0  (PDF / Docs / RAG)

"Read this PDF and summarise it"
"What does my research paper say about X?"
"Add this document to your knowledge base"
"Search my documents for anything about quantum computing"
"What's in the file on my Desktop?"
"Answer based on my notes: what did I decide about the project?"

Features:
  • PDF ingestion (PyMuPDF / pdfminer fallback / plain text)
  • DOCX ingestion (python-docx)
  • TXT / Markdown / CSV ingestion
  • Vector search via ChromaDB (optional, best quality)
  • Simple keyword fallback if ChromaDB not installed
  • Persistent knowledge base in  data/knowledge_base/
  • LLM-powered Q&A over ingested documents
"""

import hashlib
import json
import os
import re
from pathlib import Path
from typing import Optional

# ── Storage ───────────────────────────────────────────────────────────────────
_DATA_DIR  = Path("data") / "knowledge_base"
_META_FILE = _DATA_DIR / "metadata.json"
_DOCS_DIR  = _DATA_DIR / "docs"

# ── Optional vector store ─────────────────────────────────────────────────────
try:
    import chromadb                                       # type: ignore
    from chromadb.utils import embedding_functions as _ef  # type: ignore
    _CHROMA_OK = True
except ImportError:
    _CHROMA_OK = False

# ── LLM keys (for Q&A synthesis) ─────────────────────────────────────────────
_GROQ_KEY   = os.getenv("GROQ_API_KEY", "")
_OPENAI_KEY = os.getenv("OPENAI_API_KEY", "")
_OLLAMA_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
_OLLAMA_MOD = os.getenv("OLLAMA_MODEL", "qwen2.5:14b")


# ── Internal helpers ──────────────────────────────────────────────────────────

def _ensure_dirs():
    _DATA_DIR.mkdir(parents=True, exist_ok=True)
    _DOCS_DIR.mkdir(parents=True, exist_ok=True)


def _load_meta() -> dict:
    _ensure_dirs()
    if _META_FILE.exists():
        try:
            return json.loads(_META_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def _save_meta(meta: dict):
    _ensure_dirs()
    _META_FILE.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")


def _doc_id(path: str) -> str:
    return hashlib.md5(str(path).encode()).hexdigest()[:12]


# ── Text extraction ───────────────────────────────────────────────────────────

def _extract_text(filepath: str) -> str:
    """Extract plain text from PDF, DOCX, TXT, MD, CSV."""
    fp = Path(filepath)
    ext = fp.suffix.lower()

    if ext == ".pdf":
        return _extract_pdf(filepath)
    elif ext in (".docx", ".doc"):
        return _extract_docx(filepath)
    elif ext in (".txt", ".md", ".markdown", ".rst", ".log"):
        return fp.read_text(encoding="utf-8", errors="replace")
    elif ext == ".csv":
        import csv
        lines = []
        with open(filepath, newline="", encoding="utf-8", errors="replace") as f:
            reader = csv.reader(f)
            for row in reader:
                lines.append(", ".join(row))
        return "\n".join(lines)
    else:
        # Try reading as plain text anyway
        try:
            return fp.read_text(encoding="utf-8", errors="replace")
        except Exception:
            return ""


def _extract_pdf(filepath: str) -> str:
    # Tier 1: PyMuPDF (fast, accurate)
    try:
        import fitz  # type: ignore  (PyMuPDF)
        doc = fitz.open(filepath)
        pages = []
        for page in doc:
            pages.append(page.get_text())
        doc.close()
        return "\n".join(pages)
    except ImportError:
        pass

    # Tier 2: pdfminer.six
    try:
        from pdfminer.high_level import extract_text as _pdfminer  # type: ignore
        return _pdfminer(filepath)
    except ImportError:
        pass

    return "[PDF extraction unavailable — install pymupdf or pdfminer.six]"


def _extract_docx(filepath: str) -> str:
    try:
        from docx import Document  # type: ignore  (python-docx)
        doc = Document(filepath)
        return "\n".join(p.text for p in doc.paragraphs)
    except ImportError:
        return "[DOCX extraction unavailable — install python-docx]"


# ── ChromaDB vector store ────────────────────────────────────────────────────

_chroma_client = None
_chroma_col    = None


def _get_chroma():
    global _chroma_client, _chroma_col
    if _chroma_client is None:
        _ensure_dirs()
        _chroma_client = chromadb.PersistentClient(path=str(_DATA_DIR / "chroma"))
        ef = _ef.DefaultEmbeddingFunction()
        _chroma_col = _chroma_client.get_or_create_collection("jarvis_kb", embedding_function=ef)
    return _chroma_col


def _chunk_text(text: str, chunk_size: int = 800, overlap: int = 100) -> list[str]:
    """Split text into overlapping chunks for vector embedding."""
    words = text.split()
    chunks, i = [], 0
    while i < len(words):
        chunk = " ".join(words[i: i + chunk_size])
        chunks.append(chunk)
        i += chunk_size - overlap
    return [c for c in chunks if c.strip()]


# ── LLM Q&A synthesis ────────────────────────────────────────────────────────

def _llm_answer(question: str, context: str) -> str:
    """Ask the LLM to answer a question based on provided context."""
    prompt = (
        f"You are J.A.R.V.I.S. Answer the question using ONLY the provided document context.\n"
        f"If the answer is not in the context, say so.\n\n"
        f"CONTEXT:\n{context[:4000]}\n\n"
        f"QUESTION: {question}\n\n"
        f"ANSWER:"
    )

    # Try Groq
    if _GROQ_KEY:
        try:
            import requests
            resp = requests.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {_GROQ_KEY}", "Content-Type": "application/json"},
                json={
                    "model": "llama-3.3-70b-versatile",
                    "messages": [{"role": "user", "content": prompt}],
                    "max_tokens": 512,
                },
                timeout=30,
            )
            if resp.status_code == 200:
                return resp.json()["choices"][0]["message"]["content"].strip()
        except Exception:
            pass

    # Try OpenAI
    if _OPENAI_KEY:
        try:
            from openai import OpenAI
            client = OpenAI(api_key=_OPENAI_KEY)
            resp = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=512,
            )
            return resp.choices[0].message.content.strip()
        except Exception:
            pass

    # Try Ollama
    try:
        import requests
        resp = requests.post(
            f"{_OLLAMA_URL}/api/generate",
            json={"model": _OLLAMA_MOD, "prompt": prompt, "stream": False},
            timeout=60,
        )
        if resp.status_code == 200:
            return resp.json().get("response", "").strip()
    except Exception:
        pass

    return "Could not generate answer — no LLM available, sir."


# ── Public API ────────────────────────────────────────────────────────────────

def ingest_document(filepath: str, name: Optional[str] = None) -> str:
    """
    Add a document to the knowledge base.

    Args:
        filepath: Path to the file (PDF, DOCX, TXT, MD, CSV).
        name: Optional friendly name for the document.

    Returns:
        Confirmation string.
    """
    fp = Path(filepath)
    if not fp.exists():
        return f"File not found: {filepath}"

    text = _extract_text(filepath)
    if not text.strip():
        return f"Could not extract text from {fp.name}, sir."

    doc_id = _doc_id(filepath)
    friendly = name or fp.name
    meta = _load_meta()

    # Save extracted text
    txt_path = _DOCS_DIR / f"{doc_id}.txt"
    txt_path.write_text(text, encoding="utf-8")

    meta[doc_id] = {
        "id":      doc_id,
        "name":    friendly,
        "path":    str(filepath),
        "size":    len(text),
        "chars":   len(text),
    }
    _save_meta(meta)

    # Add to ChromaDB if available
    if _CHROMA_OK:
        try:
            col = _get_chroma()
            chunks = _chunk_text(text)
            ids  = [f"{doc_id}_chunk_{i}" for i in range(len(chunks))]
            metas = [{"doc_id": doc_id, "name": friendly, "chunk": i} for i in range(len(chunks))]
            col.upsert(documents=chunks, ids=ids, metadatas=metas)
        except Exception:
            pass

    chars = len(text)
    return (
        f"Document '{friendly}' ingested — {chars:,} characters extracted "
        f"{'with vector indexing' if _CHROMA_OK else '(keyword mode)'}."
    )


def query_knowledge_base(question: str, top_k: int = 5) -> str:
    """
    Answer a question using ingested documents.

    Args:
        question: Natural language question.
        top_k: Number of document chunks to retrieve.

    Returns:
        LLM-generated answer based on the documents.
    """
    meta = _load_meta()
    if not meta:
        return "The knowledge base is empty, sir. Add documents with 'ingest document <path>'."

    # Vector search (ChromaDB)
    if _CHROMA_OK:
        try:
            col = _get_chroma()
            results = col.query(query_texts=[question], n_results=min(top_k, col.count()))
            docs = results.get("documents", [[]])[0]
            context = "\n\n---\n\n".join(docs)
            if context.strip():
                return _llm_answer(question, context)
        except Exception:
            pass

    # Keyword fallback — load all docs and search
    all_text_parts = []
    for doc_id, info in meta.items():
        txt_path = _DOCS_DIR / f"{doc_id}.txt"
        if txt_path.exists():
            text = txt_path.read_text(encoding="utf-8")
            # Score by keyword overlap
            words = set(re.findall(r'\w+', question.lower()))
            score = sum(1 for w in words if w in text.lower())
            all_text_parts.append((score, text, info["name"]))

    if not all_text_parts:
        return "Knowledge base files are missing, sir. Please re-ingest your documents."

    all_text_parts.sort(key=lambda x: x[0], reverse=True)
    context = "\n\n---\n\n".join(
        f"[From: {name}]\n{text[:2000]}"
        for _, text, name in all_text_parts[:3]
    )
    return _llm_answer(question, context)


def summarise_document(filepath: str) -> str:
    """
    Summarise a document (ingest it if not already in KB, then ask for summary).

    Args:
        filepath: Path to the file.

    Returns:
        LLM-generated summary.
    """
    fp = Path(filepath)
    doc_id = _doc_id(filepath)
    meta = _load_meta()

    # Check if already ingested
    if doc_id not in meta:
        result = ingest_document(filepath)
        if "not found" in result.lower() or "could not" in result.lower():
            return result

    txt_path = _DOCS_DIR / f"{doc_id}.txt"
    if not txt_path.exists():
        return f"Document not found in knowledge base, sir."

    text = txt_path.read_text(encoding="utf-8")
    return _llm_answer(
        "Provide a comprehensive summary of this document. Include key points, main arguments, and conclusions.",
        text[:6000],
    )


def list_documents() -> str:
    """List all documents in the knowledge base."""
    meta = _load_meta()
    if not meta:
        return "Knowledge base is empty, sir."
    lines = ["Knowledge base contents:"]
    for i, info in enumerate(meta.values(), 1):
        lines.append(f"  {i}. {info['name']} — {info['chars']:,} chars")
    return "\n".join(lines)


def remove_document(name_or_id: str) -> str:
    """Remove a document from the knowledge base by name or ID."""
    meta = _load_meta()
    target = None
    for doc_id, info in meta.items():
        if name_or_id.lower() in info["name"].lower() or name_or_id == doc_id:
            target = doc_id
            break

    if not target:
        return f"Document '{name_or_id}' not found in knowledge base, sir."

    name = meta[target]["name"]
    # Remove from disk
    txt_path = _DOCS_DIR / f"{target}.txt"
    if txt_path.exists():
        txt_path.unlink()

    # Remove from ChromaDB
    if _CHROMA_OK:
        try:
            col = _get_chroma()
            ids = col.get(where={"doc_id": target})["ids"]
            if ids:
                col.delete(ids=ids)
        except Exception:
            pass

    del meta[target]
    _save_meta(meta)
    return f"Document '{name}' removed from knowledge base, sir."


def clear_knowledge_base() -> str:
    """Wipe the entire knowledge base."""
    meta = _load_meta()
    count = len(meta)
    # Remove all doc files
    if _DOCS_DIR.exists():
        for f in _DOCS_DIR.iterdir():
            try:
                f.unlink()
            except Exception:
                pass
    _save_meta({})
    # Reset ChromaDB
    if _CHROMA_OK and _chroma_client is not None:
        try:
            _chroma_client.delete_collection("jarvis_kb")
        except Exception:
            pass
    return f"Knowledge base cleared — {count} document(s) removed, sir."
