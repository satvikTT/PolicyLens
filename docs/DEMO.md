# PolicyLens in two minutes

Open **DEMO.cmd** on Windows or run `python run.py --demo --port 8766` with the project environment. The demo opens on Public. The five public documents are real. All extra role examples are synthetic.

## 0:00–0:30 · Show the evidence

Run the prefilled question about reporting cyber incidents to CERT-In. BM25 places PDF page 2 first. Choose **Read full page** and point to the clause in context. Close it and click **Copy citation**. Explain that a result links a reader to a specific edition and page. The interface displays source text and relative ranking scores.

## 0:30–1:00 · Explain a design decision

Click **Password rules**. Select **Hybrid** and point to the individual chunk ranks from TF-IDF, BM25 and LSA. An em dash means that the passage was absent from that method's fusion pool. Switch to **Benchmarks** and show the development and test tabs.

> BM25 ranked first on development MRR. I kept all four methods so the comparison can be reproduced. On the 32 answerable test prompts, BM25 found a labeled page in the first five for 31. Across the multipart subset it found every required page for two of four.

## 1:00–1:35 · Demonstrate isolation

On Search, leave **All sources** selected. Type `Quartzbridge` and press Enter. The public index returns no match. Switch to **Restricted** and wait for a separate index to build. The synthetic continuity drill appears. Switch back to **Public**. It disappears. The role selector is a teaching aid. The regular launcher enforces public access on the server.

## 1:35–2:00 · Show a limitation

Open **Safeguards** and click **Run checks**. The four checks cover access boundaries, masking, quarantine and a modified temporary log. Show the unsupported-question count under Benchmarks.

> Three of four unsupported prompts still produced search results. In this system a high rank means relevant wording. The user needs to check whether the text answers the question.

## Interview notes

**Why did the hybrid score lower?** Reciprocal rank fusion gives credit to agreement across rankings. An irrelevant passage can benefit when two weaker rankers agree. BM25 won nine paired test comparisons against Hybrid, tied 22 and lost one. The ranks alone cannot prove why a method made each error.

**How was leakage limited?** The existing questions stayed in development. IDs and exact question strings cannot overlap across splits. The test set shares the documents with development. The experiment measures new questions about known documents. All test prompts were drafted with AI assistance.

**What did the safeguards actually prove?** The included fixtures passed the specific tests. Role-filtered indexes also exclude restricted text from vocabulary construction. Local demo roles have no identity provider, and pattern matching has limited coverage.

## Résumé wording

> Built a local search engine for five cybersecurity and privacy publications covering 242 PDF pages. Benchmarked BM25, TF-IDF, LSA and reciprocal rank fusion on 120 AI-assisted questions. BM25 achieved 0.830 MRR@10 and retrieved a relevant page in the top five for 31 of 32 answerable test questions.

> Implemented role-filtered indexing, pattern-based PII masking, suspicious-document quarantine and a tamper-evident audit log. Added 35 automated tests and a FastAPI dashboard with page-level citations.

## Repository preparation

The private ZIP includes PDFs for reproducibility. Git ignore rules exclude those PDFs, virtual environments, runtime keys, audit logs and generated pickle files. Keep this archive outside any public repository. The [source guide](../data/README.md) identifies the original downloads. Before public distribution, confirm redistribution terms for included text and select a license for the original code. The Inter font retains its license. No Git remote or publication is required to use the app.
