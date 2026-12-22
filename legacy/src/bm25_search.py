"""
bm25_search.py - BM25 ranking, built by hand on top of sklearn's CountVectorizer.

BM25 is the classic improvement over TF-IDF used by search engines.
Two ideas make it better:
  1. Repeating a word gives diminishing returns (the 10th "incident" counts
     much less than the 1st). Controlled by k1.
  2. Long chunks are not unfairly favoured over short ones. Controlled by b.

Usage (from a notebook in the notebooks/ folder):

    import sys
    sys.path.append("../src")
    from bm25_search import build_bm25_search

    bm25 = build_bm25_search()
    bm25("What is a playbook?", k=5)
"""

import pickle
from pathlib import Path

import numpy as np
import scipy.sparse as sp
from sklearn.feature_extraction.text import CountVectorizer


def build_bm25_search(chunks_path="../data/processed/chunks.pkl", k1=1.5, b=0.75):
    """Load chunks, build a BM25 index, and return a search(query, k) function."""

    # 1. Load the chunks saved by notebook 01
    with open(Path(chunks_path), "rb") as f:
        chunks = pickle.load(f)
    texts = [c["text"] for c in chunks]

    # 2. Count how many times each word appears in each chunk
    vectorizer = CountVectorizer(stop_words="english")
    tf = vectorizer.fit_transform(texts).tocsr().astype(float)   # chunks x words

    n_docs = tf.shape[0]
    doc_len = np.asarray(tf.sum(axis=1)).ravel()                 # words per chunk
    avg_len = doc_len.mean()

    # 3. Inverse document frequency: rare words matter more
    df = np.asarray((tf > 0).sum(axis=0)).ravel()                # chunks containing each word
    idf = np.log(1 + (n_docs - df + 0.5) / (df + 0.5))

    # 4. Pre-compute the BM25 weight of every (chunk, word) pair
    tf = tf.tocoo()
    norm = k1 * (1 - b + b * doc_len[tf.row] / avg_len)
    weights = idf[tf.col] * tf.data * (k1 + 1) / (tf.data + norm)
    weight_matrix = sp.csr_matrix((weights, (tf.row, tf.col)), shape=tf.shape)

    # 5. The search function
    def search(query, k=5):
        q_vec = vectorizer.transform([query])                    # 1 x words
        scores = (weight_matrix @ q_vec.T).toarray().ravel()
        top = scores.argsort()[::-1][:k]
        return [(chunks[i], scores[i]) for i in top]

    return search