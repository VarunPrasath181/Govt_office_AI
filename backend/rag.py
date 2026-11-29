"""RAG retriever and guideline Q&A over official scheme guidelines."""

from dataclasses import asdict, dataclass
import math
from pathlib import Path
import re

from backend.config import LLMConfig

DEFAULT_GUIDELINES_PATH = (
    Path(__file__).resolve().parent.parent / "knowledge" / "scholarship_guidelines.md"
)

_STOPWORDS = {
    "the", "a", "an", "is", "are", "was", "were", "be", "to", "of", "and",
    "or", "in", "on", "for", "with", "by", "as", "at", "from", "that", "this",
    "it", "if", "can", "i", "my", "do", "what", "how", "when", "must", "should",
}


@dataclass
class GuidelineChunk:
    section_id: str
    title: str
    text: str
    source: str = "scholarship_guidelines.md"

    def to_dict(self) -> dict:
        return asdict(self)


def _tokenize(text: str) -> list[str]:
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    return [t for t in tokens if t not in _STOPWORDS and len(t) > 1]


def load_guideline_chunks(path: Path | None = None) -> list[GuidelineChunk]:
    """Parse markdown guidelines into section-level chunks."""
    target = path or DEFAULT_GUIDELINES_PATH
    if not target.exists():
        return []
    content = target.read_text(encoding="utf-8")
    sections = re.split(r"(?=^##\s+)", content, flags=re.MULTILINE)
    chunks: list[GuidelineChunk] = []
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
        chunks.append(GuidelineChunk(section_id=sec_id, title=title, text=body))
    return chunks


def retrieve_guidelines(
    query: str,
    top_k: int = 3,
    path: Path | None = None,
) -> list[GuidelineChunk]:
    """Retrieve top-k most relevant guideline sections using TF-IDF cosine similarity."""
    chunks = load_guideline_chunks(path)
    if not chunks:
        return []

    query_tokens = _tokenize(query)
    if not query_tokens:
        return chunks[:top_k]

    doc_tokens = [_tokenize(f"{c.section_id} {c.title} {c.text}") for c in chunks]
    num_docs = len(chunks)

    # Document frequency
    df: dict[str, int] = {}
    for toks in doc_tokens:
        for tok in set(toks):
            df[tok] = df.get(tok, 0) + 1

    def tfidf_vec(toks: list[str]) -> dict[str, float]:
        tf: dict[str, int] = {}
        for t in toks:
            tf[t] = tf.get(t, 0) + 1
        vec: dict[str, float] = {}
        for t, count in tf.items():
            idf = math.log((num_docs + 1) / (df.get(t, 0) + 1)) + 1.0
            vec[t] = (count / max(len(toks), 1)) * idf
        return vec

    q_vec = tfidf_vec(query_tokens)
    q_norm = math.sqrt(sum(v * v for v in q_vec.values())) or 1.0

    scored: list[tuple[float, GuidelineChunk]] = []
    for chunk, toks in zip(chunks, doc_tokens):
        d_vec = tfidf_vec(toks)
        d_norm = math.sqrt(sum(v * v for v in d_vec.values())) or 1.0
        dot = sum(q_vec[t] * d_vec.get(t, 0.0) for t in q_vec)
        score = dot / (q_norm * d_norm)
        scored.append((score, chunk))

    scored.sort(key=lambda item: item[0], reverse=True)
    top_score = scored[0][0] if scored else 0.0
    if top_score <= 0.0:
        return [chunk for _, chunk in scored[:1]]
    filtered = [
        chunk for score, chunk in scored[:top_k]
        if score > 0.0 and score >= 0.35 * top_score
    ]
    return filtered or [scored[0][1]]


def answer_guideline_question(
    question: str,
    config: LLMConfig | None = None,
    path: Path | None = None,
) -> dict:
    """Answer a citizen's question about scheme rules using RAG + System One / LLM (with fallback)."""
    retrieved = retrieve_guidelines(question, top_k=3, path=path)
    citations = [
        {"section_id": c.section_id, "title": c.title, "text": c.text}
        for c in retrieved
    ]
    if not retrieved:
        return {
            "answer": "Official scheme guidelines could not be loaded.",
            "citations": [],
            "used_fallback": True,
        }

    cfg = config or LLMConfig.from_env()
    if cfg.provider == "systemone":
        try:
            import json
            import urllib.request

            criteria = {
                c.section_id: f"{c.title}: {c.text[:180]}"
                for c in retrieved
            }
            body = json.dumps({
                "model": cfg.model,
                "state": f"Citizen question: {question}",
                "questions": {
                    "best_section": {
                        "type": "choice",
                        "instructions": "Select the official guideline section that directly answers the citizen's question.",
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
                "citations": [{"section_id": chosen.section_id, "title": chosen.title, "text": chosen.text}],
                "used_fallback": False,
            }
        except Exception:
            pass

    if cfg.provider == "ollama":
        try:
            import json
            import urllib.request

            context = "\n\n".join(f"[{c.section_id}: {c.title}]\n{c.text}" for c in retrieved)
            prompt = (
                "You are a helpful government scheme assistant. Answer the citizen's question "
                "ONLY using the official guideline sections below, and cite the section numbers "
                "(e.g., Section 3.1) in your answer. Keep it concise (2-4 sentences).\n\n"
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

    # Deterministic RAG fallback: return concise grounded summary from top sections
    top = retrieved[0]
    return {
        "answer": f"Based on **{top.section_id} ({top.title})**: {top.text}",
        "citations": citations,
        "used_fallback": True,
    }
