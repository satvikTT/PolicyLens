"""
tfidf_search.py - the TF-IDF search engine from notebook 01, packaged so
any notebook can use it with two lines of code.

Usage (from a notebook in the notebooks/ folder):

    import sys
    sys.path.append("../src")
    from tfidf_search import build_search

    search = build_search()          # loads chunks and builds the index
    search("What is the CSF Core?", k=5)
"""

import pickle
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


def build_search(chunks_path="../data/processed/chunks.pkl"):
    """Load the chunks, build the TF-IDF index, and return a search function."""

    # 1. Load the chunks saved by notebook 01
    with open(Path(chunks_path), "rb") as f:
        chunks = pickle.load(f)

    # 2. Build the index (exactly the same settings as notebook 01)
    texts = [c["text"] for c in chunks]
    vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
    doc_matrix = vectorizer.fit_transform(texts)

    # 3. Define the search function and hand it back
    def search(query, k=5):
        q_vec = vectorizer.transform([query])
        scores = cosine_similarity(q_vec, doc_matrix).ravel()
        top = scores.argsort()[::-1][:k]
        return [(chunks[i], scores[i]) for i in top]

    return search