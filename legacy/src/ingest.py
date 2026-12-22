r"""PolicyLens | Build the page and chunk files used by notebook 03.

Save in src and run  venv\Scripts\python.exe src\ingest.py  from the project.
The original DPDP filename is normalized once so notebook 01 uses the same ID.
Only use locally generated pickle files with the existing search modules.
"""

import hashlib
import json
import pickle
import platform
from collections import Counter
from io import BytesIO
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

import pypdf
from pypdf.errors import PdfReadError

from chunk_experiment import make_chunks
from evaluate import load_gold
from tfidf_search import build_search

ROOT = Path(__file__).resolve().parents[1]
SIZE, OVERLAP = 150, 30
LEGACY = "dpdp_pdf.pdf"
ACT = "dpdp_act.pdf"
QUESTION = "What safeguards should a Data Fiduciary take to prevent a personal data breach?"
EVIDENCE = "security safeguards to prevent personal data breach"


def sources(raw):
    """Use a stable order and prevent two files from sharing a document ID."""
    files = {}
    for path in raw.iterdir():
        if not path.is_file() or path.suffix.lower() != ".pdf":
            continue
        doc = "dpdp_act" if path.name == LEGACY else path.stem
        if doc in files:
            raise ValueError(f"Two files map to {doc}: {files[doc].name}, {path.name}")
        files[doc] = path
    missing = {"nist_csf", "nist_incident_response", "dpdp_act"} - files.keys()
    if missing:
        raise ValueError("Missing PDF in data/raw for " + ", ".join(sorted(missing)))
    return sorted(files.items())


def extract(raw):
    """Keep original PDF positions even if a page has no extractable text."""
    pages, documents, seen = [], [], {}
    for doc, path in sources(raw):
        content = path.read_bytes()
        digest = hashlib.sha256(content).hexdigest()
        if digest in seen:
            raise ValueError(f"Duplicate PDF content in {seen[digest]} and {path.name}")
        seen[digest] = path.name
        reader = pypdf.PdfReader(BytesIO(content))
        first = len(pages)
        for number, page in enumerate(reader.pages, start=1):
            text = page.extract_text() or ""
            if text.strip():
                pages.append({"doc": doc, "page": number, "text": text})
        if len(pages) == first:
            raise ValueError(f"No text extracted from {path.name}")
        documents.append({
            "doc": doc, "file": ACT if path.name == LEGACY else path.name,
            "sha256": digest, "pdf_pages": len(reader.pages),
            "text_pages": len(pages) - first,
        })
    return pages, documents


def check_corpus(root, pages, chunks):
    """Verify the Act and the existence of labelled pages. Never edit labels."""
    title = next((p["text"] for p in pages
                  if p["doc"] == "dpdp_act" and p["page"] == 1), "")
    if "digital personal data protection act" not in " ".join(title.lower().split()):
        raise ValueError("Check the DPDP PDF. Its title was not found on page 1.")
    if not any(c["doc"] == "dpdp_act" and c["page"] == 11
               and EVIDENCE in c["text"].lower() for c in chunks):
        raise ValueError("Check the DPDP edition or extraction. Expected text missing on PDF page 11.")

    indexed = {(c["doc"], c["page"]) for c in chunks}
    gold = load_gold(root / "eval" / "gold_questions.jsonl")
    for number, item in enumerate(gold, start=1):
        for ref in item["relevant"]:
            if (ref["doc"], ref["page"]) not in indexed:
                raise ValueError(f"Question {number} refers to an unindexed page: {ref}")
    return len(indexed), len(gold)


def publish(stage, output, raw):
    """Keep the first pre-migration cache and roll back a failed file replacement."""
    old, new = raw / LEGACY, raw / ACT
    names = ("pages.pkl", "chunks.pkl", "manifest.json")
    if old.exists() and new.exists():
        raise ValueError(f"Both {LEGACY} and {ACT} exist. No PDF was replaced.")
    backup = stage / "previous"
    backup.mkdir()
    for name in names:
        if (output / name).is_file():
            copyfile(output / name, backup / name)
    if old.exists():
        saved = output / "before_dpdp"
        for name in names[:2]:
            if (backup / name).exists() and not (saved / name).exists():
                saved.mkdir(exist_ok=True)
                copyfile(backup / name, saved / name)

    moved = False
    changed = []
    try:
        if old.exists():
            old.rename(new)
            moved = True
        for name in names:
            (stage / name).replace(output / name)
            changed.append(name)
    except OSError:
        for name in reversed(changed):
            if (backup / name).exists():
                (backup / name).replace(output / name)
            else:
                (output / name).unlink(missing_ok=True)
        if moved:
            new.rename(old)
        raise


def main(root=ROOT):
    raw, output = root / "data" / "raw", root / "data" / "processed"
    print(f"PolicyLens | pypdf {pypdf.__version__}", flush=True)
    pages, documents = extract(raw)
    chunks = make_chunks(pages, size=SIZE, overlap=OVERLAP)
    indexed, questions = check_corpus(root, pages, chunks)
    counts = Counter(c["doc"] for c in chunks)
    for doc in documents:
        doc["chunks"] = counts[doc["doc"]]
        if not doc["chunks"]:
            raise ValueError(f"No searchable chunks in {doc['file']}")
        print(f"{doc['doc']:<23} {doc['text_pages']:>3} pages | {doc['chunks']:>3} chunks")

    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output) as temp:
        stage = Path(temp)
        manifest = {
            "python": platform.python_version(), "pypdf": pypdf.__version__,
            "window_words": SIZE, "overlap_words": OVERLAP,
            "documents": documents, "indexed_pages": indexed, "cache_sha256": {},
        }
        for name, rows in [("pages.pkl", pages), ("chunks.pkl", chunks)]:
            data = pickle.dumps(rows, protocol=4)
            (stage / name).write_bytes(data)
            manifest["cache_sha256"][name] = hashlib.sha256(data).hexdigest()
        (stage / "manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )

        # Run one diagnostic through the existing search code before replacing the cache.
        search = build_search(stage / "chunks.pkl")
        top, _ = search(QUESTION, k=1)[0]
        match = (top["doc"] == "dpdp_act" and top["page"] == 11
                 and EVIDENCE in top["text"].lower())
        publish(stage, output, raw)

    print(f"Built {len(documents)} PDFs | {len(pages)} pages | {indexed} searchable pages | {len(chunks)} chunks")
    print(f"Page references checked for {questions} questions")
    print(f"TF-IDF check | {top['doc']} | PDF page {top['page']} | "
          + ("PASS" if match else "REVIEW TOP PASSAGE"))
    print("Saved pages.pkl, chunks.pkl and manifest.json in data/processed")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, PdfReadError) as error:
        raise SystemExit(f"PolicyLens stopped: {error}") from None
