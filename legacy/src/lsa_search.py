"""
lsa_search.py - LSA (Latent Semantic Analysis) search, built with sklearn.

TF-IDF and BM25 only match exact words. LSA compresses the TF-IDF table into
a small number of "topics" (using SVD), so a question and a page can match
even when they share few exact words, because the words tend to appear
in the same kinds of passages.

Usage (from a notebook in the notebooks/ folder):

    import sys
    sys.path.append("../src")
    from lsa_search import build_lsa_search

    lsa = build_lsa_search()
    lsa("What is a playbook?", k=5)
"""

import pickle
from pathlib import Path

from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.preprocessing import Normalizer


def build_lsa_search(chunks_path="../data/processed/chunks.pkl", n_components=100):
    """Load chunks, build an LSA index, and return a search(query, k) function."""

    # 1. Load the chunks saved by notebook 01
    with open(Path(chunks_path), "rb") as f:
        chunks = pickle.load(f)
    texts = [c["text"] for c in chunks]

    # 2. TF-IDF table (same settings as the TF-IDF search)
    vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
    tfidf = vectorizer.fit_transform(texts)

    # 3. Compress it into n_components "topics" and normalise the vectors
    svd = TruncatedSVD(n_components=n_components, random_state=42)
    normalizer = Normalizer(copy=False)
    doc_vectors = normalizer.fit_transform(svd.fit_transform(tfidf))

    # 4. The search function
    def search(query, k=5):
        q_vec = normalizer.transform(svd.transform(vectorizer.transform([query])))
        scores = cosine_similarity(q_vec, doc_vectors).ravel()
        top = scores.argsort()[::-1][:k]
        return [(chunks[i], scores[i]) for i in top]

    return search