# PolicyLens

**Search five security and privacy publications and verify each result on its original PDF page.** PolicyLens ranks passages locally using BM25, TF-IDF, latent semantic analysis and reciprocal rank fusion. It runs on a CPU without an API key.

[Two-minute demo](docs/DEMO.md) · [Experiment report](REPORT.md) · [Benchmark data](experiments/results.csv) · [Sources and labels](data/README.md)

![PolicyLens showing ranked evidence, the document library, benchmarks and safeguards](docs/demo.gif)

## What the experiment found

Across 242 PDF pages and 699 passages, BM25 ranked a labeled page in the **top five for 31 of 32 answerable test questions**. Its MRR@10 was **0.830**. It also returned results on three of four unsupported prompts. Those false matches are why the interface shows the evidence and its source.

The benchmark contains 120 questions. All 36 test prompts were AI-authored and await independent human validation. [See the method comparison](#benchmark) for uncertainty estimates and separate metrics for page coverage.

## Run locally

Clone the repository or extract the GitHub ZIP. Use 64-bit Python 3.12. The first launch needs internet access to install dependencies and fetch missing public PDFs from their publishers. PolicyLens checks each file against its recorded SHA-256 digest. Later searches can run offline.

### Windows

Double-click **START.cmd** in the project folder. The launcher creates a virtual environment and opens [PolicyLens](http://127.0.0.1:8765) once indexing finishes. Keep the terminal open. Stop with Ctrl+C.

### Linux and macOS

From the project folder, run the following commands.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock
.venv/bin/python run.py
```

### Try it

- **Search** for "How much time does CERT-In allow to report cyber incidents?" and open the first result. BM25 should retrieve PDF page 2 of the CERT-In Directions. Compare the selected passage with its surrounding text.
- Open **Benchmarks** to compare four methods and export the scores. Select Development or Held-out test to change the question set.
- Use **Safeguards** to run four checks with synthetic records. To try simulated roles, open **DEMO.cmd** on Windows or run `.venv/bin/python run.py --demo --port 8766` on Linux or macOS.

## What the system does

1. Verify each source against its SHA-256 digest. Extract pages, flag instruction patterns, mask selected identifiers and normalize common extraction artifacts.
2. Build a separate index from the pages allowed at a given access level. Split text into page-bounded 150-word passages with 30 words of overlap.
3. Expand common acronyms and rank with BM25, TF-IDF, LSA or reciprocal rank fusion. Display the strongest passage for each distinct PDF page. A source filter can limit the candidates.
4. Return the passage, source, PDF page and score. Log a keyed query fingerprint and returned page IDs locally. The page reader uses normalized, masked text. Check the original edition when formatting matters.

```mermaid
flowchart TB
    P["Five pinned PDFs"] --> I["Extract, check and mask"]
    I --> A["Build permitted index"]
    I --> Q["Quarantine flagged sources"]
    U["Question and source filter"] --> R["Rank passages"]
    A --> R
    R --> E["Collapse by PDF page"]
    E --> L["Record audit event"]
    L --> V["Show evidence and citations"]
    B["Labeled questions"] --> R
    E --> M["Score pages and export results"]
```

## Benchmark

The development set contains 84 questions. The reserved test set contains 32 answerable questions and four unsupported prompts. The table gives test results. Ranking metrics use only the 32 answerable questions. The last column counts correct rejections among the other four.

| Method | MRR@10 | 95% bootstrap interval | Hit@5 | Recall@5 | nDCG@10 | Rejected |
|---|---:|---:|---:|---:|---:|---:|
| BM25 | **0.8302** | 0.7229–0.9271 | **31/32** | **0.9375** | **0.8575** | 1/4 |
| TF-IDF | 0.7656 | 0.6380–0.8854 | 29/32 | 0.8594 | 0.7912 | 1/4 |
| Hybrid | 0.7269 | 0.6005–0.8438 | 29/32 | 0.8750 | 0.7681 | 1/4 |
| LSA | 0.6175 | 0.4851–0.7461 | 26/32 | 0.7812 | 0.6856 | 1/4 |

BM25 is the default because it ranked first on development MRR@10 (0.8086). It retrieved a labeled page first for 24 of 32 answerable test questions. It found at least one relevant page for all four multipart questions in the first five results, yet only two had every required page there.

| BM25 test group | Questions | MRR@10 | Hit@5 | Mean Recall@5 |
|---|---:|---:|---:|---:|
| Keyword | 11 | 0.7758 | 11/11 | 1.0000 |
| Paraphrase | 17 | 0.8255 | 16/17 | 0.9412 |
| Multipart | 4 | 1.0000 | 4/4 | 0.7500 |

**Interpretation matters.** A hit means a labeled page appeared. It says nothing about generated-answer accuracy. The evaluation is AI-assisted. All 36 test prompts were AI-authored, and independent human validation is outstanding. The test questions concern the same documents used for development. These results characterize this small collection. See the [experiment report](REPORT.md), [data notes](data/README.md) and [metrics by question type](experiments/by_type.csv).

## Safeguards and threat model

Run **Safeguards → Run checks** to exercise the actual controls on synthetic inputs. The following is a design crosswalk to the [OWASP 2025 list](https://genai.owasp.org/llm-top-10/) and [NIST CSF 2.0](https://nvlpubs.nist.gov/nistpubs/CSWP/NIST.CSWP.29.pdf). The mapping is illustrative. It does not establish compliance.

| Control | OWASP risk addressed in a retrieval pipeline | Related CSF outcome |
|---|---|---|
| Role filtering before vectorization and authorization on page reads | LLM02 disclosure, LLM08 retrieval isolation | Protect · PR.AA-05 |
| Pattern-based masking of emails, PAN, Aadhaar and Indian mobile numbers | LLM02 sensitive information disclosure | Protect · PR.DS-10 |
| Verify file fingerprints and quarantine suspicious instructions before indexing | LLM01 prompt injection, LLM04 data and model poisoning | Protect · PR.DS-01 |
| Authenticated event chain with a separate local head | Investigation support across risks | Protect · PR.PS-04, Detect · DE.AE-03 |

Use the app on the local computer with the cataloged documents. The standard launcher enforces public access on the server. The demo role selector simulates a user identity. Anyone who can read the local files can inspect the original PDFs and demo fixtures. The regex filters have false positives and false negatives. Masking changes displayed text and leaves originals intact. The audit chain detects many edits, but control of the host, key and head enables replacement. It records roles, time, action, keyed query fingerprints and references. Repeated queries have linkable tags. Each write rechecks the chain, so long-lived deployments would require a different logging backend. Avoid private queries or confidential documents.

## Run the tests and reproduce the benchmark

The test suite covers ranking, access filters, audit integrity, first-run setup and the published scores. For a fresh setup, use Windows Command Prompt in the repository root. If START.cmd already created the environment, skip the first line.

```bat
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe restore_sources.py
.venv\Scripts\python.exe -m pytest -q
```

On Linux or macOS use `python3.12 -m venv .venv` and `.venv/bin/python` in place of the Windows interpreter. Launch with `--no-browser` if preferred. Use `--port 8877` to select another port.

| Command with the project Python | Effect |
|---|---|
| `python run_eval.py` | Rebuild the index, evaluate all configurations and regenerate the tables under `experiments/` |
| `python run_eval.py --dev-only` | Use only development questions and write to `experiments/development/` |
| `python run_eval.py --quick --dev-only` | Check the reference configuration under `experiments/quick/` |
| `python run.py --demo --port 8766` | Run synthetic access demonstrations with a separate audit directory |

[The alternative Streamlit client](app/streamlit_app.py) uses demo roles. Install `requirements-streamlit.txt` into a separate Python 3.12 environment, then run `python -m streamlit run app/streamlit_app.py --server.address 127.0.0.1 --browser.gatherUsageStats false`.

## Repository guide

| Location | Contents |
|---|---|
| `app/`, `server.py`, `run.py` | Local browser client, optional Streamlit client, FastAPI routes and launcher |
| `src/` | Corpus, search engines, service, safeguards and metrics |
| `data/` | Source catalog and synthetic fixtures. Downloaded PDFs stay local. |
| `eval/` | Versioned development and test questions with label provenance |
| `experiments/` | Aggregate scores, per-query rankings, ablations, confidence intervals and source fingerprints |
| `tests/` | Retrieval, metric, API, provenance and control tests |
| `legacy/` | Earlier notebooks, original 35-question dataset, scripts and optional review utility. Independent of startup |

## Troubleshooting

- **Python unavailable** — Check `py -3.12 --version`. Install the 64-bit Python 3.12 launcher if needed.
- **Package installation failed** — Check connectivity and rerun START.cmd. A successful install leaves a lock marker inside the project environment.
- **Page did not open** — Wait for the server startup message, then open the address printed in the console. Close any previous copy using the same port.
- **Source mismatch** — Check the [required filenames and editions](data/README.md). If automatic retrieval fails, place the matching PDF in `data/raw/` and run `restore_sources.py` with the project Python. An edition change requires a new page-label check.
- **Audit integrity error** — Stop the process and preserve its runtime directory for investigation. Restore a known-good complete directory if available. Start from a separate clean checkout for a new demonstration.

## Scope and distribution

This is a local English-language retrieval project. It does not provide current legal advice, verify compliance, or generate an answer. More independent labels, stronger unsupported-query detection and evaluation on unseen documents would improve confidence. The PDF editions and runtime files are ignored by Git. Keep them out of a public repository. The bundled Inter typeface has its [own license](app/static/fonts/Inter-OFL.txt). No open-source license is granted here for the project owner's code.
