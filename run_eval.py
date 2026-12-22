"""Rebuild the public index, run development ablations and score the fixed benchmark."""

import argparse
import csv
import hashlib
import json
import platform
import time
from collections import Counter
from importlib.metadata import version

import numpy as np
from threadpoolctl import threadpool_limits

from src.corpus import BASE, CATALOG, load
from src.metrics import aggregate, interval, load_set, score
from src.search import METHODS, Engine
from src.security import normalize

EXPERIMENTS = {
    "Fixed 50": dict(kind="fixed50"),
    "Fixed 100": dict(kind="fixed100"),
    "Fixed 250": dict(kind="fixed250"),
    "Fixed 400": dict(kind="fixed400"),
    "Sentence": dict(kind="sentence"),
    "Structure": dict(kind="structure"),
    "No expansion": dict(expand=False),
    "Keep stop words": dict(stops=False),
    "Unigrams": dict(gram=1),
    "BM25 bigrams": dict(bm_gram=2),
    "BM25 k1 1.2 b 0.4": dict(k1=1.2, b=0.4),
    "LSA 50": dict(dims=50),
    "LSA 150": dict(dims=150),
    "Weighted RRF 2/1/1": dict(weights=[2, 1, 1]),
    "Character TF-IDF": dict(char=True),
}


def save(path, rows):
    with path.open("w", newline="", encoding="utf8") as f:
        writer = csv.DictWriter(
            f, fieldnames=list(dict.fromkeys(k for r in rows for k in r))
        )
        writer.writeheader()
        writer.writerows(rows)


def evaluate(engine, cases, method):
    output = []
    for case in cases:
        start = time.perf_counter_ns()
        retrieved = engine.search(case["question"], method, k=10)
        elapsed = (time.perf_counter_ns() - start) / 1e6
        row = dict(
            method=method,
            id=case["id"],
            type=case["type"],
            split=case["split"],
            **score(case, retrieved),
            ms=round(elapsed, 4),
            returned=" ".join(f"{x['doc']}:{x['page']}" for x in retrieved),
        )
        if "evidence" in case:
            row["span_hit5"] = int(
                any(
                    normalize(s["text"]) in hit["text"]
                    and (s["doc"], s["page"]) == (hit["doc"], hit["page"])
                    for hit in retrieved[:5]
                    for s in case["evidence"]
                )
            )
        output.append(row)
    return output


def run(dev_only=False, quick=False):
    out = BASE / "experiments"
    if dev_only or quick:
        out = out / ("quick" if quick else "development")
    out.mkdir(parents=True, exist_ok=True)
    pages, _ = load()
    dev = load_set("dev", pages)
    engine = Engine(pages)
    sizes = engine.index_bytes()
    print(
        f"{len(pages)} PDF pages | {len(engine.chunks)} passages | {len(dev)} development questions",
        flush=True,
    )
    details = []
    results = []
    groups = []
    experiments = []
    intervals = []
    comparisons = []

    def record_dev(config, count, method, stats):
        intervals.append(
            dict(
                config=config,
                passages=count,
                method=method,
                mrr10=stats["rr"],
                lo=stats["lo"],
                hi=stats["hi"],
                hit5=stats["hit5"],
                recall5=stats["recall5"],
                ndcg10=stats["ndcg"],
            )
        )

    def measure(split, cases):
        records = {}
        for method in METHODS:
            # Warm up all model paths before timing.
            engine.search("incident reporting", method, k=10)
            batch = evaluate(engine, cases, method)
            records[method] = batch
            details.extend(batch)
            timing = [r["ms"] for r in batch]
            stats = dict(
                split=split,
                method=method,
                **aggregate(batch),
                median_ms=round(float(np.median(timing)), 3),
                p95_ms=round(float(np.percentile(timing, 95)), 3),
                index_mib=round(sizes[method] / 2**20, 3),
            )
            spans = [r["span_hit5"] for r in batch if "span_hit5" in r]
            if spans:
                stats.update(span_queries=len(spans), span_hits=sum(spans))
            results.append(stats)
            if split == "dev":
                record_dev("Fixed 150", len(engine.chunks), method, stats)
            for kind in sorted({r["type"] for r in batch}):
                groups.append(
                    dict(
                        split=split,
                        method=method,
                        type=kind,
                        **aggregate([r for r in batch if r["type"] == kind]),
                    )
                )
            print(split, method, stats["rr"], stats["hit5"], flush=True)
        for other in ("TF-IDF", "LSA", "Hybrid"):
            gap = [
                a["rr"] - b["rr"]
                for a, b in zip(records["BM25"], records[other], strict=True)
                if "rr" in a
            ]
            lo, hi = interval(gap)
            comparisons.append(
                dict(
                    split=split,
                    first="BM25",
                    second=other,
                    delta=round(float(np.mean(gap)), 4),
                    lo=lo,
                    hi=hi,
                    wins=sum(x > 0 for x in gap),
                    ties=sum(x == 0 for x in gap),
                    losses=sum(x < 0 for x in gap),
                )
            )
        deltas = [
            h["rr"] - t["rr"]
            for h, t in zip(records["Hybrid"], records["TF-IDF"])
            if "rr" in h
        ]
        return dict(delta=round(float(np.mean(deltas)), 4), ci95=interval(deltas))

    paired = {"dev": measure("dev", dev)}
    experiments.append(
        {
            "config": "Fixed 150",
            "passages": len(engine.chunks),
            **{r["method"]: r["rr"] for r in results},
        }
    )
    if not quick:
        for title, setting in EXPERIMENTS.items():
            trial = Engine(pages, **setting)
            row = dict(config=title, passages=len(trial.chunks))
            for method in METHODS:
                stats = aggregate(evaluate(trial, dev, method))
                row[method] = stats["rr"]
                record_dev(title, len(trial.chunks), method, stats)
            print(row, flush=True)
            experiments.append(row)
            del trial
    if not dev_only:
        test = load_set("test", pages)
        for field in ("question", "id"):
            if {r[field] for r in dev} & {r[field] for r in test}:
                raise ValueError("Duplicate " + field + " across splits")
        paired["test"] = measure("test", test)

    manifest = dict(
        python=platform.python_version(),
        platform=platform.system(),
        seed=42,
        versions={k: version(k) for k in ["pypdf", "numpy", "scikit-learn", "scipy"]},
        pdf_pages=len(pages),
        passages=len(engine.chunks),
        per_doc=Counter(p["doc"] for p in pages),
        source_hashes={
            k: v["sha256"] for k, v in CATALOG.items() if v["role"] == "public"
        },
        split_hashes={
            s: hashlib.sha256((BASE / "eval" / f"{s}.jsonl").read_bytes()).hexdigest()
            for s in paired
        },
    )
    artifact = dict(
        manifest=manifest,
        results=results,
        subgroups=groups,
        ablations=experiments,
        paired=paired,
    )
    save(out / "results.csv", results)
    save(out / "by_type.csv", groups)
    save(out / "queries.csv", details)
    save(out / "ablations.csv", experiments)
    save(out / "dev_intervals.csv", intervals)
    save(out / "paired.csv", comparisons)
    save(
        out / "failures.csv",
        [r for r in details if r.get("rank", 1) != 1 or r.get("rejected") == 0],
    )
    (out / "summary.json").write_text(
        json.dumps(artifact, indent=2) + "\n", encoding="utf8"
    )
    lines = [
        "# PolicyLens benchmark",
        "",
        "All methods use the same public pages and unique page ranks. Values are fractions.",
        "",
        "| Split | Method | MRR@10 | 95% interval | Hit@5 | Recall@5 | nDCG@10 | Correct abstentions | Median ms | p95 ms | Index MiB |",
        "|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in results:
        lines.append(
            "| {split} | {method} | {rr:.4f} | {lo:.4f} to {hi:.4f} | {hit5:.4f} | {recall5:.4f} | {ndcg:.4f} | {rejected}/{unsupported} | {median_ms:.3f} | {p95_ms:.3f} | {index_mib:.2f} |".format(
                **r
            )
        )
    lines += [
        "",
        "## Development experiments",
        "",
        "| Configuration | Passages | TF-IDF | BM25 | LSA | Hybrid |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for item in experiments:
        lines.append(
            "| {config} | {passages} | {TF-IDF:.4f} | {BM25:.4f} | {LSA:.4f} | {Hybrid:.4f} |".format(
                **item
            )
        )
    (out / "results.md").write_text("\n".join(lines) + "\n", encoding="utf8")
    print("Saved to", out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dev-only", action="store_true", help="Keep the reserved split closed"
    )
    parser.add_argument(
        "--quick", action="store_true", help="Skip the development ablations"
    )
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        run(args.dev_only, args.quick)
