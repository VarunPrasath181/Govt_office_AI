"""ChromaDB-backed RAG retriever and multi-scheme markdown loader."""

from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import Path
import re
import urllib.request

import chromadb

from backend.config import LLMConfig

KNOWLEDGE_DIR = Path(__file__).resolve().parent.parent / "knowledge"
CHROMA_DIR = Path(__file__).resolve().parent.parent / ".chroma_db"

GUIDELINE_ID_ALIASES = {
    "merit-scholarship": "scholarship",
    "old-age-pension": "senior_pension",
}


@dataclass
class GuidelineChunk:
    section_id: str
    title: str
    text: str
    scheme_id: str = "scholarship"
    source: str = "scholarship_guidelines.md"
    source_status: str = "Unverified — source status not specified"

    def to_dict(self) -> dict:
        return asdict(self)


def _parse_scheme_metadata(content: str, filename: str) -> dict:
    def _field(label: str, default: str = "") -> str:
        m = re.search(rf"\*\*{re.escape(label)}:\*\*\s*(.+)", content, re.IGNORECASE)
        return m.group(1).strip() if m else default

    stem = Path(filename).stem.replace("_guidelines", "")
    scheme_id = _field("Scheme ID", stem).lower().replace(" ", "_")
    scheme_name = _field("Scheme Name", stem.replace("_", " ").title())
    department = _field("Issuing Authority", "Government Department")
    summary = _field("Summary", "Scheme guideline; source details not provided.")
    source_status = _field("Source Status", "Unverified — source not independently verified")
    req_raw = _field("Required Documents", "aadhaar, income_certificate")
    required_docs = [d.strip().lower() for d in req_raw.split(",") if d.strip()]
    return {
        "id": scheme_id,
        "name": scheme_name,
        "department": department,
        "description": summary,
        "required_docs": required_docs,
        "filename": filename,
        "source_status": source_status,
    }


def list_available_schemes(knowledge_dir: Path | None = None) -> dict[str, dict]:
    """Auto-discover all government schemes from markdown files in knowledge/."""
    target_dir = knowledge_dir or KNOWLEDGE_DIR
    schemes: dict[str, dict] = {}
    if not target_dir.exists():
        return schemes
    for md_file in sorted(target_dir.rglob("*.md")):
        content = md_file.read_text(encoding="utf-8")
        meta = _parse_scheme_metadata(content, md_file.relative_to(target_dir).as_posix())
        schemes[meta["id"]] = meta
    return schemes


def load_guideline_chunks(
    scheme_id: str | None = None,
    knowledge_dir: Path | None = None,
) -> list[GuidelineChunk]:
    """Parse markdown guidelines into section-level chunks."""
    target_dir = knowledge_dir or KNOWLEDGE_DIR
    if not target_dir.exists():
        return []
    chunks: list[GuidelineChunk] = []
    source_scheme_id = GUIDELINE_ID_ALIASES.get(scheme_id, scheme_id)
    for md_file in sorted(target_dir.rglob("*.md")):
        content = md_file.read_text(encoding="utf-8")
        source = md_file.relative_to(target_dir).as_posix()
        meta = _parse_scheme_metadata(content, source)
        if source_scheme_id and meta["id"] != source_scheme_id:
            continue
        sections = re.split(r"(?=^##\s+)", content, flags=re.MULTILINE)
        for raw in sections:
            raw = raw.strip()
            if not raw.startswith("## "):
                continue
            lines = raw.splitlines()
            heading = lines[0].lstrip("#").strip()
            body = "\n".join(lines[1:]).strip()
            match = re.match(r"^(Section\s+\d+)\s*:\s*(.+)$", heading, re.IGNORECASE)
            if match:
                sec_id, title = match.group(1), match.group(2).strip()
            else:
                sec_id, title = heading, heading
            source_status = meta["source_status"]
            if not source_status.lower().startswith("official and verified"):
                body = f"Source status: {source_status}\n\n{body}"
            chunks.append(
                GuidelineChunk(
                    section_id=sec_id,
                    title=title,
                    text=body,
                    scheme_id=scheme_id or meta["id"],
                    source=source,
                    source_status=source_status,
                )
            )
    return chunks


def _deterministic_embedding(text: str, dim: int = 128) -> list[float]:
    """Lightweight deterministic character/word hash embedding fallback."""
    vec = [0.0] * dim
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    for tok in tokens:
        idx = int(hashlib.md5(tok.encode("utf-8")).hexdigest(), 16) % dim
        vec[idx] += 1.0
    norm = sum(v * v for v in vec) ** 0.5 or 1.0
    return [v / norm for v in vec]


def _embed_texts(texts: list[str], config: LLMConfig | None = None) -> list[list[float]]:
    """Embed texts using Ollama nomic-embed-text if available, else deterministic fallback."""
    cfg = config or LLMConfig.from_env()
    embeddings: list[list[float]] = []
    try:
        for txt in texts:
            body = json.dumps({"model": "nomic-embed-text", "prompt": txt}).encode("utf-8")
            req = urllib.request.Request(
                f"{cfg.ollama_base_url}/api/embeddings",
                data=body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            embeddings.append(data["embedding"])
        if len(embeddings) == len(texts):
            return embeddings
    except Exception:
        pass
    return [_deterministic_embedding(t) for t in texts]


def _get_chroma_collection(
    knowledge_dir: Path | None = None,
    persist_dir: Path | None = None,
    config: LLMConfig | None = None,
    scheme_id: str | None = None,
):
    """Build a ChromaDB collection from the selected scheme's guideline chunks."""
    chunks = load_guideline_chunks(scheme_id=scheme_id, knowledge_dir=knowledge_dir)
    if persist_dir is not None:
        client = chromadb.PersistentClient(path=str(persist_dir))
    else:
        client = chromadb.EphemeralClient()

    collection_name = "govt_schemes_rag"
    try:
        client.delete_collection(collection_name)
    except Exception:
        pass
    collection = client.create_collection(name=collection_name)

    if chunks:
        docs = [f"{c.section_id}: {c.title}\n{c.text}" for c in chunks]
        ids = [f"{c.scheme_id}_{c.section_id.replace(' ', '_')}_{i}" for i, c in enumerate(chunks)]
        metadatas = [
            {
                "scheme_id": c.scheme_id,
                "section_id": c.section_id,
                "title": c.title,
                "source": c.source,
                "source_status": c.source_status,
            }
            for c in chunks
        ]
        embeddings = _embed_texts(docs, config=config)
        collection.add(ids=ids, documents=docs, metadatas=metadatas, embeddings=embeddings)
        return collection, chunks, len(embeddings[0])
    return collection, chunks, 128


def save_uploaded_scheme_md(filename: str, content: str, knowledge_dir: Path | None = None) -> dict:
    """Save an uploaded .md scheme guideline file into knowledge/ and return its metadata."""
    target_dir = knowledge_dir or KNOWLEDGE_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    safe_name = Path(filename).name
    if not safe_name.lower().endswith(".md"):
        safe_name = f"{safe_name}.md"
    out_path = target_dir / safe_name
    out_path.write_text(content, encoding="utf-8")
    return _parse_scheme_metadata(content, safe_name)


def retrieve_guidelines(
    query: str,
    scheme_id: str | None = "scholarship",
    top_k: int = 3,
    knowledge_dir: Path | None = None,
    config: LLMConfig | None = None,
) -> list[GuidelineChunk]:
    """Retrieve top-k relevant guideline sections from ChromaDB."""
    collection, chunks, expected_dim = _get_chroma_collection(
        knowledge_dir=knowledge_dir,
        config=config,
        scheme_id=scheme_id,
    )
    if not chunks:
        return []

    q_emb = _embed_texts([query], config=config)[0]
    if len(q_emb) != expected_dim:
        q_emb = _deterministic_embedding(query, dim=expected_dim)
    where_filter = {"scheme_id": scheme_id} if scheme_id else None
    results = collection.query(
        query_embeddings=[q_emb],
        n_results=min(top_k, len(chunks)),
        where=where_filter,
    )

    metadatas = (results.get("metadatas") or [[]])[0]
    documents = (results.get("documents") or [[]])[0]
    out: list[GuidelineChunk] = []
    for meta, doc in zip(metadatas, documents):
        body = doc.split("\n", 1)[1] if "\n" in doc else doc
        out.append(
            GuidelineChunk(
                section_id=meta["section_id"],
                title=meta["title"],
                text=body,
                scheme_id=meta["scheme_id"],
                source=meta["source"],
                source_status=meta.get("source_status", "Unverified — source status not specified"),
            )
        )
    return out


def answer_guideline_question(
    question: str,
    scheme_id: str | None = "scholarship",
    config: LLMConfig | None = None,
    knowledge_dir: Path | None = None,
) -> dict:
    """Answer a citizen's question about scheme rules using ChromaDB RAG + System One / LLM."""
    retrieved = retrieve_guidelines(
        question, scheme_id=scheme_id, top_k=3, knowledge_dir=knowledge_dir, config=config
    )
    citations = [
        {
            "section_id": c.section_id,
            "title": c.title,
            "text": c.text,
            "source": c.source,
            "source_status": c.source_status,
        }
        for c in retrieved
    ]
    if not retrieved:
        return {
            "answer": "Scheme guidance could not be loaded.",
            "citations": [],
            "used_fallback": True,
        }

    cfg = config or LLMConfig.from_env()
    if cfg.provider == "systemone":
        try:
            criteria = {c.section_id: f"{c.title}: {c.text[:180]}" for c in retrieved}
            body = json.dumps({
                "model": cfg.model,
                "state": f"Citizen question: {question}",
                "questions": {
                    "best_section": {
                        "type": "choice",
                        "instructions": "Select the retrieved guideline section that directly answers the citizen's question; do not treat demonstration or unverified text as official policy.",
                        "criteria": criteria,
                    }
                },
            }).encode("utf-8")
            req = urllib.request.Request(
                f"{cfg.ollama_base_url}/v1/systemone",
                data=body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=cfg.timeout_seconds) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            ans_entry = (data.get("answers") or {}).get("best_section") or {}
            chosen_id = ans_entry.get("choice") or ans_entry.get("answer")
            chosen = next((c for c in retrieved if c.section_id == chosen_id), retrieved[0])
            prob = ans_entry.get("probability") or (ans_entry.get("probabilities") or {}).get(chosen.section_id)
            conf_note = f" *(System One `{cfg.model}`, p={prob:.2f})*" if isinstance(prob, (int, float)) else ""
            return {
                "answer": f"Based on **{chosen.section_id} ({chosen.title})**{conf_note}:\n\n{chosen.text}",
                "citations": [
                    {
                        "section_id": chosen.section_id,
                        "title": chosen.title,
                        "text": chosen.text,
                        "source": chosen.source,
                        "source_status": chosen.source_status,
                    }
                ],
                "used_fallback": False,
            }
        except Exception:
            pass

    if cfg.provider in ("gemini", "openai_compatible") and cfg.api_key and cfg.api_key != "your-api-key-here":
        try:
            from backend.languages import _call_chat_llm

            context = "\n\n".join(f"[{c.section_id}: {c.title}]\n{c.text}" for c in retrieved)
            prompt = (
                "You are a helpful government scheme assistant. Answer the citizen's question "
                "ONLY using the official guideline sections below, and cite the section numbers "
                "(e.g., Section 3.1) in your answer. Keep it concise (2-4 sentences).\n\n"
                f"Guidelines:\n{context}\n\nQuestion: {question}"
            )
            ans = _call_chat_llm(prompt, cfg)
            if ans:
                return {
                    "answer": ans,
                    "citations": citations,
                    "used_fallback": False,
                }
        except Exception:
            pass

    if cfg.provider == "ollama":
        try:
            context = "\n\n".join(f"[{c.section_id}: {c.title}]\n{c.text}" for c in retrieved)
            prompt = (
                "You are a helpful government service assistant. Answer using only the retrieved "
                "guideline sections below. Clearly state if a source is marked demonstration-only "
                "or unverified; do not present it as official policy. Cite the section numbers "
                "(e.g., Section 3.1). Keep it concise (2-4 sentences).\n\n"
                f"Guidelines:\n{context}\n\nQuestion: {question}"
            )
            body = json.dumps({
                "model": cfg.model,
                "messages": [{"role": "user", "content": prompt}],
                "stream": False,
                "options": {"temperature": 0.1},
            }).encode("utf-8")
            req = urllib.request.Request(
                f"{cfg.ollama_base_url}/api/chat",
                data=body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=cfg.timeout_seconds) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            return {
                "answer": data["message"]["content"].strip(),
                "citations": citations,
                "used_fallback": False,
            }
        except Exception:
            pass

    top = retrieved[0]
    return {
        "answer": f"Based on **{top.section_id} ({top.title})**: {top.text}",
        "citations": citations,
        "used_fallback": True,
    }
