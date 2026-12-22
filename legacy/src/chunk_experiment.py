"""
chunk_experiment.py - test how chunk size and overlap change search quality.

For every (size, overlap) setting it:
  1. re-cuts your pages into chunks,
  2. builds TF-IDF, BM25, LSA and Hybrid search on those chunks,
  3. scores each one on your gold questions.

Usage (from a notebook in the notebooks/ folder):

    import sys
    sys.path.append("../src")
    from chunk_experiment import run_experiment

    table = run_experiment(gold, settings=[(50, 10), (100, 20), (150, 30), (250, 50)])
    print(table)
"""

import pickle

import pandas as pd

from bm25_search import build_bm25_search
from evaluate import evaluate
from hybrid_search import build_hybrid_search
from lsa_search import build_lsa_search
from tfidf_search import build_search


def make_chunks(pages, size, overlap):
    """Cut every page into windows of `size` words that share `overlap` words."""
    chunks = []
    step = size - overlap
    for p in pages:
        words = p["text"].split()
        for start in range(0, len(words), step):
            piece = " ".join(words[start:start + size])
            if len(piece.split()) < 20:      # skip tiny leftovers
                continue
            chunks.append({
                "chunk_id": len(chunks),
                "doc": p["doc"],
                "page": p["page"],
                "text": piece,
            })
    return chunks


def score(search_fn, gold):
    """Return MRR and Recall@1 / Recall@5 for one search function."""
    ranks = [r["rank"] for r in evaluate(search_fn, gold, k=10)]
    n = len(ranks)
    return {
        "R@1": sum(1 for r in ranks if r and r <= 1) / n,
        "R@5": sum(1 for r in ranks if r and r <= 5) / n,
        "MRR": sum(1 / r for r in ranks if r) / n,
    }


def run_experiment(gold, settings, pages_path="../data/processed/pages.pkl",
                   tmp_path="../data/processed/chunks_tmp.pkl"):
    """Run every (size, overlap) setting and return a table of results."""
    with open(pages_path, "rb") as f:
        pages = pickle.load(f)

    rows = []
    for size, overlap in settings:
        chunks = make_chunks(pages, size, overlap)
        with open(tmp_path, "wb") as f:           # builders read chunks from a file
            pickle.dump(chunks, f)

        tfidf = build_search(tmp_path)
        bm25 = build_bm25_search(tmp_path)
        lsa = build_lsa_search(tmp_path, n_components=min(100, len(chunks) - 1))
        hybrid = build_hybrid_search([tfidf, bm25, lsa])

        for name, fn in [("TF-IDF", tfidf), ("BM25", bm25), ("LSA", lsa), ("Hybrid", hybrid)]:
            row = {"size": size, "overlap": overlap, "chunks": len(chunks), "method": name}
            row.update(score(fn, gold))
            rows.append(row)

    return pd.DataFrame(rows).round(3)