import json, re
from pathlib import Path

DOCS_DIR = Path(__file__).with_name("docs")
INDEX_PATH = DOCS_DIR / "index.json"


def _tokenize(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9_]+", text.lower()))


def build_index() -> int:
    DOCS_DIR.mkdir(exist_ok=True)
    chunks = []
    for p in sorted(DOCS_DIR.glob("*.txt")):
        text = p.read_text(encoding="utf-8").strip()
        if text:
            chunks.append({"source": p.name, "text": text})
    INDEX_PATH.write_text(json.dumps(chunks, indent=2), encoding="utf-8")
    return len(chunks)


def search_docs(query: str, k: int = 3) -> str:
    """Search official police dispatch policy documents in docs/ for SLA rules, thresholds, and protocols."""
    if not INDEX_PATH.exists():
        build_index()
    chunks = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
    q_tokens = _tokenize(query)
    scored = []
    for c in chunks:
        c_tokens = _tokenize(c["source"] + " " + c["text"])
        score = len(q_tokens & c_tokens)
        scored.append((score, c))
    scored.sort(key=lambda x: x[0], reverse=True)
    top = [c for _, c in scored[:k]]
    return json.dumps({"matches": top})
