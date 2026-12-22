"""PolicyLens ranking engines. Only permitted pages contribute to a fitted index."""

import pickle
import re

import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import CountVectorizer, TfidfVectorizer
from sklearn.preprocessing import normalize
from threadpoolctl import threadpool_limits

from .corpus import chunk
from .security import ROLES, allowed, redact

METHODS = ("TF-IDF", "BM25", "LSA", "Hybrid")
EXPANSIONS = {
    "mfa": "multi factor authentication",
    "ai": "artificial intelligence",
    "dpo": "data protection officer",
    "ir": "incident response",
    "pii": "personally identifiable information",
    "otp": "one time password",
    "ioc": "indicator of compromise",
    "cti": "cyber threat intelligence",
    "aal": "authentication assurance level",
    "soc": "security operations center",
    "ml": "machine learning",
    "csp": "credential service provider",
    "kyc": "know your customer",
    "iot": "internet of things",
}
TOKEN = r"(?u)\b\w\w+\b"


def reformulate(query, expand=True):
    q = redact(query)[0]
    q = re.sub(r"\[(?:EMAIL|PAN|PHONE|AADHAAR)\]", " ", q)
    if expand:
        q = re.sub(TOKEN, lambda m: EXPANSIONS.get(m[0].lower(), m[0]), q)
    return " ".join(q.split())


def bm25(counts, k1=1.5, b=0.75):
    """BM25 with a positive IDF, computed once per chunk and vocabulary term."""
    n = counts.shape[0]
    lengths = np.asarray(counts.sum(axis=1)).ravel()
    df = np.asarray((counts > 0).sum(axis=0)).ravel()
    idf = np.log1p((n - df + 0.5) / (df + 0.5))
    out = counts.tocoo().astype(float)
    norm = k1 * (1 - b + b * lengths[out.row] / lengths.mean())
    out.data = idf[out.col] * out.data * (k1 + 1) / (out.data + norm)
    return out.tocsr()


def fuse(rankings, constant=60, weights=None):
    points = {}
    for m, ids in enumerate(rankings):
        weight = weights[m] if weights else 1.0
        for r, idx in enumerate(ids, 1):
            points[idx] = points.get(idx, 0) + weight / (constant + r)
    return sorted(points.items(), key=lambda pair: (-pair[1], pair[0]))


class Engine:
    def __init__(
        self,
        pages,
        role="public",
        kind="fixed150",
        expand=True,
        dims=100,
        gram=2,
        bm_gram=1,
        k1=1.5,
        b=0.75,
        stops=True,
        char=False,
        weights=None,
    ):
        if role not in ROLES:
            raise ValueError("Unknown role")
        self.pages = [p for p in pages if allowed(role, p.get("role"))]
        self.chunks = chunk(self.pages, kind)
        if len(self.chunks) < 2:
            raise ValueError("At least two permitted passages are required")
        self.expand, self.weights = expand, weights
        texts = [x["text"] for x in self.chunks]
        self.docs = np.array([x["doc"] for x in self.chunks])
        stop = "english" if stops else None
        self.tf = (
            TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 4), min_df=2)
            if char
            else TfidfVectorizer(stop_words=stop, ngram_range=(1, gram))
        )
        self.matrix = self.tf.fit_transform(texts)
        self.cv = CountVectorizer(stop_words=stop, ngram_range=(1, bm_gram))
        self.bm = bm25(self.cv.fit_transform(texts), k1, b)
        dims = min(dims, min(self.matrix.shape) - 1)
        self.svd = TruncatedSVD(n_components=dims, random_state=42)
        with threadpool_limits(limits=1):
            self.latent = normalize(self.svd.fit_transform(self.matrix))
        self.analyze = self.cv.build_analyzer()

    def index_bytes(self):
        # Serialize the learned state in memory for comparable size estimates.
        # Nothing is loaded from a pickle or sent to the client.
        common = [self.chunks, self.cv.vocabulary_]
        tf = [self.tf, self.matrix]
        bm = [self.cv, self.bm]
        lsa = [self.tf, self.svd, self.latent]
        components = [tf, bm, lsa, tf + bm + lsa]
        return {
            m: len(pickle.dumps(common + c, protocol=5))
            for m, c in zip(METHODS, components)
        }

    def search(self, query, method="Hybrid", k=5, source=None, unique=True):
        if method not in METHODS or k < 1:
            raise ValueError("Unknown ranking method or invalid depth")
        q = reformulate(query, self.expand)
        terms = {t for t in self.analyze(q) if " " not in t}
        known = {t for t in terms if t in self.cv.vocabulary_}
        if not known or len(known) / len(terms) < 0.35:
            return []
        wanted = METHODS[:3] if method == "Hybrid" else [method]
        mask = self.docs == source if source else None
        depth = 40 if method == "Hybrid" else len(self.chunks)

        def rank(scores):
            if mask is not None:
                scores[~mask] = 0
            ids = np.flatnonzero(scores > 1e-10)
            return ids[np.argsort(-scores[ids], kind="stable")[:depth]].tolist()

        ranks = {}
        if method != "BM25":
            vec = self.tf.transform([q])
        for name in wanted:
            if name == "TF-IDF":
                scores = (self.matrix @ vec.T).toarray().ravel()
            elif name == "BM25":
                scores = (self.bm @ self.cv.transform([q]).T).toarray().ravel()
            else:
                v = normalize(self.svd.transform(vec))[0]
                scores = np.einsum("ij,j->i", self.latent, v)
            ranks[name] = rank(scores)
        if method == "Hybrid":
            candidates = fuse(list(ranks.values()), weights=self.weights)
        else:
            candidates = ((i, float(scores[i])) for i in ranks[method])
        # Require an actual term match somewhere in scope before offering
        # either lexical or latent results, including on source-filtered queries.
        if method == "Hybrid" and not ranks["TF-IDF"] and not ranks["BM25"]:
            return []
        if method == "LSA" and source:
            if not (self.matrix[mask] @ vec.T).nnz:
                return []
        seen = set()
        results = []
        for i, score in candidates:
            c = self.chunks[i]
            ref = (c["doc"], c["page"])
            if unique and ref in seen:
                continue
            seen.add(ref)
            results.append(
                {
                    **c,
                    "score": float(score),
                    "ranks": {
                        m: ids.index(i) + 1 if i in ids else None
                        for m, ids in ranks.items()
                    },
                }
            )
            if len(results) == k:
                break
        return results
