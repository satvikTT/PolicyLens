"""
hybrid_search.py - combine several search methods with Reciprocal Rank Fusion (RRF).

Why RRF? The scores of TF-IDF, BM25 and LSA are on different scales, so they
cannot be added directly. RRF ignores the scores and uses only the RANKS:
a chunk ranked 1st by a method earns 1/(60+1) points, 2nd earns 1/(60+2), etc.
Points from all methods are added up. A chunk that several methods like
rises to the top.

Usage (from a notebook in the notebooks/ folder):

    import sys
    sys.path.append("../src")
    from hybrid_search import build_hybrid_search

    hybrid = build_hybrid_search([tfidf_search, bm25_search, lsa_search])
    hybrid("What is a playbook?", k=5)
"""


def build_hybrid_search(search_functions, rrf_k=60, pool=20):
    """
    search_functions: a list of search(query, k) functions to combine.
    rrf_k: smoothing constant (60 is the standard value, no need to change it).
    pool:  how many top results to take from each method before fusing.
    """

    def search(query, k=5):
        points = {}   # chunk_id -> RRF points
        chunk_by_id = {}

        for search_fn in search_functions:
            results = search_fn(query, k=pool)
            for rank, (chunk, score) in enumerate(results, start=1):
                cid = chunk["chunk_id"]
                chunk_by_id[cid] = chunk
                points[cid] = points.get(cid, 0) + 1 / (rrf_k + rank)

        best = sorted(points, key=points.get, reverse=True)[:k]
        return [(chunk_by_id[cid], points[cid]) for cid in best]

    return search