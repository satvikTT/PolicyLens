"""Read only the catalogued sources. All citations use 1-based PDF positions."""

import hashlib
import json
import re
from io import BytesIO
from pathlib import Path

from pypdf import PdfReader

from .security import allowed, redact, suspicious

BASE = Path(__file__).resolve().parents[1]
DATA = BASE / "data"
CATALOG = json.loads((DATA / "catalog.json").read_text(encoding="utf8"))
HEADER = [
    r"^Page \d+ of \d+\s*",
    r"^NIST SP 800-63B-4 July 2025 Digital Identity Guidelines Authentication and Authenticator Management\s*",
    r"^NIST CSWP 29 The NIST Cybersecurity Framework \(CSF\) 2.0 February 26, 2024 (?:[ivx]+|\d+)\s+",
    r"^NIST SP 800-61r3 Incident Response Recommendations and April 2025 Considerations for Cyber Risk Management (?:[ivx]+|\d+)\s+",
]


def clean(text, doc):
    text = " ".join(text.split())
    for expr in HEADER:
        text = re.sub(expr, "", text)
    if doc == "dpdp_act":
        text = re.sub(r"^\d+ | IndiaCode$", "", text)
    # Repair frequent extraction splits in CSF control IDs.
    return re.sub(
        r"\b([A-Z])\s?([A-Z])\s?\.\s?([A-Z])\s?([A-Z])-\s?(\d\d)\b",
        r"\1\2.\3\4-\5",
        text,
    )


def load(role="public", sources=CATALOG, folder=DATA):
    pages, stats = [], dict(redactions=0, quarantine=0)
    for doc, info in sources.items():
        if not allowed(role, info["role"]):
            continue
        public = info["role"] == "public"
        path = (
            folder
            / ("raw" if public else "demo")
            / (doc + (".pdf" if public else ".txt"))
        )
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != info["sha256"]:
            raise ValueError(
                f"Source file changed: {path.name}. Restore the original edition."
            )
        if public:
            texts = [p.extract_text() or "" for p in PdfReader(BytesIO(raw)).pages]
        else:
            texts = [raw.decode("utf8")]
        if suspicious(" ".join(texts)):
            stats["quarantine"] += 1
            continue
        for number, text in enumerate(texts, 1):
            safe, n = redact(text)
            stats["redactions"] += n
            pages.append(
                dict(doc=doc, page=number, role=info["role"], text=clean(safe, doc))
            )
    return pages, stats


def windows(text, size, overlap):
    if not 0 <= overlap < size:
        raise ValueError("Overlap must be smaller than the window")
    words = text.split()
    for i in range(0, len(words), size - overlap):
        piece = words[i : i + size]
        if len(piece) >= 20 or (i == 0 and piece):
            yield " ".join(piece)
        if i + size >= len(words):
            break


def passages(text, kind):
    if kind.startswith("fixed"):
        size = int(kind[5:])
        yield from windows(text, size, size // 5)
        return
    # Pack complete sentences or numbered clauses into bounded passages.
    boundaries = r"(?<=[.!?]) (?=[A-Z(])"
    if kind == "structure":
        boundaries += r"| (?=(?:\d+\.(?:\d+\.)* [A-Z]|\(\d+\) [A-Z]|[A-Z]{2}\.[A-Z]{2}-\d{2}\b|CHAPTER [IVX]|Annexure [IVX]))"
    elif kind != "sentence":
        raise ValueError("Unknown chunking mode")
    current = []
    for part in re.split(boundaries, text):
        words = part.split()
        if current and (
            len(current) + len(words) > 150
            or (
                kind == "structure"
                and len(current) >= 65
                and re.match(r"^(\d+\.|\(\d|[A-Z]{2}\.|CHAPTER|Annexure)", part)
            )
        ):
            yield " ".join(current)
            current = []
        if len(words) > 150:
            yield from windows(part, 150, 30)
        else:
            current.extend(words)
    if current:
        yield " ".join(current)


def chunk(pages, kind="fixed150"):
    return [
        dict(**{k: p[k] for k in ("doc", "page", "role")}, text=text, part=i)
        for p in pages
        for i, text in enumerate(passages(p["text"], kind), 1)
    ]
