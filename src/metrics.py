"""Ranked page metrics. Unanswerable prompts have a separate denominator."""

import json
from math import log2

import numpy as np

from .corpus import BASE


def key(x):
    return x["doc"], x["page"]


def load_set(split, pages):
    rows = [
        json.loads(line)
        for line in (BASE / "eval" / f"{split}.jsonl")
        .read_text(encoding="utf8")
        .splitlines()
        if line.strip()
    ]
    available = {key(p): p["text"] for p in pages}
    ids = set()
    queries = set()
    for r in rows:
        labels = list(map(key, r["relevant"]))
        if (
            r["id"] in ids
            or r["question"] in queries
            or split != r["split"]
            or (r["type"] == "unanswerable") != (not labels)
            or len(set(labels)) != len(labels)
            or any(not available.get(k) for k in labels)
        ):
            raise ValueError(f"Invalid or unindexed labels for {r['id']}")
        for span in r.get("evidence", []):
            from .corpus import CATALOG
            from .security import normalize

            if (
                key(span) not in labels
                or CATALOG[span["doc"]]["sha256"] != span["source_sha256"]
                or normalize(span["text"]) not in available[key(span)]
            ):
                raise ValueError(f"Evidence mismatch for {r['id']}")
        ids.add(r["id"])
        queries.add(r["question"])
    return rows


def score(row, results):
    relevant = set(map(key, row["relevant"]))
    if not relevant:
        return dict(rejected=int(not results))
    seen = set()
    ranks = []
    for i, item in enumerate(results[:10], 1):
        ref = key(item)
        if ref in relevant and ref not in seen:
            ranks.append(i)
        seen.add(ref)
    first = ranks[0] if ranks else 0
    ideal = sum(1 / log2(i + 2) for i in range(min(len(relevant), 10)))
    return dict(
        rank=first,
        rr=1 / first if first else 0,
        hit1=int(first == 1),
        hit3=int(0 < first <= 3),
        hit5=int(0 < first <= 5),
        hit10=int(bool(first)),
        recall5=sum(r <= 5 for r in ranks) / len(relevant),
        all5=int(sum(r <= 5 for r in ranks) == len(relevant)),
        ndcg=sum(1 / log2(r + 1) for r in ranks) / ideal,
    )


def interval(values):
    values = np.array(values)
    idx = np.random.default_rng(42).integers(len(values), size=(5000, len(values)))
    return [
        round(float(n), 4)
        for n in np.quantile(values[idx].mean(axis=1), [0.025, 0.975])
    ]


def aggregate(rows):
    pos = [r for r in rows if "rr" in r]
    neg = [r for r in rows if "rejected" in r]
    summary = dict(answerable=len(pos), unsupported=len(neg))
    if pos:
        for name in ("rr", "hit1", "hit3", "hit5", "hit10", "recall5", "all5", "ndcg"):
            summary[name] = round(float(np.mean([r[name] for r in pos])), 4)
        summary["lo"], summary["hi"] = interval([r["rr"] for r in pos])
    if neg:
        summary["rejected"] = sum(r["rejected"] for r in neg)
    return summary
