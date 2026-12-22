# What changed retrieval quality on five policy documents?

**Finding.** A sparse BM25 index with 150-word passages earned the highest development MRR@10 among the reference methods. On 32 answerable reserved prompts, its first relevant page was at rank one 24 times, in the top five 31 times and in the top ten every time. The result is useful for finding evidence. Three incorrect returns on four unsupported prompts show how easily a topic match can be mistaken for an answer.

## 1. Question and design

Does adding a latent representation and reciprocal rank fusion improve the first page a reader sees? Do passages that respect sentence or clause boundaries help? The study uses a fixed collection of five English-language PDFs spanning the NIST Cybersecurity Framework, incident response, authentication, Indian data protection and CERT-In directions. The [catalog](data/README.md) gives exact editions. The 242 physical pages produced 699 reference passages.

The previous notebook reported 0.863 for the hybrid at 150 words on an earlier 35-question benchmark. This release changes the corpus, query set, ranking unit, filters and retrieval implementation. A difference between those numbers cannot establish an improvement or regression. The fair comparisons below run against identical inputs within this release.

There are 56 keyword questions, 44 paraphrases, eight multipart questions and 12 unsupported prompts. The development set contains 76 answerable and eight unsupported questions. The test set contains 32 answerable and four unsupported questions. Previously used questions are confined to development. All test prompts are AI-authored. Labels may be incomplete, and question wording may favor lexical overlap. The split separates questions while keeping the source documents fixed. See [provenance](data/README.md).

## 2. Methods and measurement

| Method | Reference implementation |
|---|---|
| TF-IDF | Word unigrams and bigrams, English stop words removed, cosine similarity on normalized sparse rows |
| BM25 | Word unigrams, positive inverse document frequency, k1 = 1.5, b = 0.75. Term weights are precomputed per passage. |
| LSA | Truncated SVD of the TF-IDF matrix with 100 components, seed 42, normalized projected vectors |
| Hybrid | Equal-weight reciprocal rank fusion of the top 40 positive-scoring passages per method, with a rank constant of 60 |

For each ranking, the highest-ranked passage represents its PDF page. Other passages from that page are removed. A label matches both document ID and physical page. The underlying engine also supports raw passage ranks with `unique=False`. Comparing raw ranks to deduplicated results changes the evaluation unit.

Query processing expands selected acronyms. All four systems share a vocabulary filter. Fewer than 35% recognized unique terms, or no recognized terms, yields an empty list. The experiment calls the ranking engine directly. API instruction checks, audit writes, network transport, page rendering and cold index construction are outside the timing.

- **MRR@10** averages the reciprocal of the first relevant rank. Missing labels in the first ten score zero.
- **Hit@5** counts a question as successful once any labeled page appears in the first five.
- **Recall@5** measures the fraction of each question's labeled pages found in the first five, then averages over answerable questions. Multiple labels can include alternative valid pages. **All@5** requires the entire labeled set.
- **nDCG@10** discounts later relevant pages using binary gains. Ideal rankings put the labeled pages first.
- **Abstention** is measured separately on unsupported questions. An empty result counts as correct. It does not enter MRR, Hit, Recall or nDCG.
- **Uncertainty** uses the 2.5th and 97.5th percentiles of 5,000 bootstrap samples of questions, seeded at 42. A method comparison resamples the per-question differences. The estimates omit labeling uncertainty and document-level correlation.

## 3. Development findings

[All 64 method–configuration combinations](experiments/dev_intervals.csv) include MRR intervals, Hit@5, Recall@5 and nDCG@10. The 16 settings vary one aspect of the reference pipeline at a time. The study is exploratory and intervals have no multiple-comparison adjustment.

| Change | Observed development MRR@10 | Reading |
|---|---|---|
| Fixed windows | BM25 scored 0.8054, 0.7789, 0.8086, 0.7769 and 0.7577 at 50, 100, 150, 250 and 400 words | The 50- and 150-word results were close. At 150 words the index contained 699 passages versus 1,929 at 50. |
| Sentence and structure heuristics | BM25 scored 0.7668 and 0.7819 | Neither boundary heuristic displaced the fixed reference. Regular expressions can miss wrapped headings or multi-page lists. |
| Remove acronym expansion | BM25 fell from 0.8086 to 0.7976 | A modest descriptive gain for the dictionary. The removal trial does not isolate individual acronyms. |
| Keep stop words | BM25 scored 0.7634, while LSA scored 0.5773 versus its 0.5629 baseline | The effect depended on the representation. |
| Change lexical features | Unigram TF-IDF reached 0.7575. Character TF-IDF scored 0.7213. The original word setting gave 0.7420. | Feature choice changed TF-IDF enough to merit a separate comparison. |
| Change BM25 | Bigrams gave 0.8079. Changing k1 and b together to 1.2 and 0.4 gave 0.8032. | Neither tested setting improved the reference. |
| Change latent dimension | LSA at 50, 100 and 150 components scored 0.4788, 0.5629 and 0.6093 | Extra dimensions helped in this range. LSA remained behind the lexical methods. |
| Change fusion weights | A 2/1/1 weighting in TF-IDF, BM25, LSA order scored 0.7461 versus 0.7404 with equal weights | This weighting did not close the gap with BM25. It only tests one alternative. |

The shipped configuration retains 150 words, 30 words of overlap and BM25 as the default. All four rankers remain available to inspect the differences. The reserved scores were used for reporting. Reuse of this split for future optimization would make it development data.

## 4. Reserved results

[Full ranking results](experiments/results.md) include every method and timing. The BM25 MRR@10 estimate was **0.8302** with a 95% bootstrap interval of **0.7229–0.9271**. Mean Recall@5 was **0.9375**. The small sample is important when interpreting the following paired changes in reciprocal rank.

| BM25 compared with | Mean difference | Paired 95% interval | Wins / ties / losses |
|---|---:|---:|---:|
| TF-IDF | +0.0646 | −0.0146 to +0.1479 | 8 / 21 / 3 |
| Hybrid | +0.1033 | +0.0307 to +0.1891 | 9 / 22 / 1 |
| LSA | +0.2127 | +0.0938 to +0.3364 | 15 / 15 / 2 |

The TF-IDF comparison includes zero. The hybrid difference favored BM25 on this sample. Fusion can demote a strong lexical match when the other rankers prefer different passages. The experiment does not prove that every hybrid system would perform worse.

The saved Linux run used Python 3.12.16 with single-thread numerical limits. Its BM25 median was 0.422 ms and p95 was 0.595 ms over 36 warm test calls. These are single-run in-process measurements. Timing changes with hardware and load. A separate rebuild reproduced the ranked page IDs for all 480 question–method pairs. Estimated BM25 serialized state was 1.10 MiB. This estimate excludes the process, server and other simultaneously loaded methods.

## 5. Failure analysis

The [query log](experiments/queries.csv) lists ranked page IDs. [Failures](experiments/failures.csv) flags a non-first relevant rank, a top-ten miss or a false return on an unsupported prompt. A rank of zero means no labeled page in the first ten. Partial multipart results can rank first, so inspect `all5` in the complete log as well.

| Diagnostic pattern | Example IDs | What the rankings show |
|---|---|---|
| Shared language across documents | nist-01, nist-07, nist-11, nist-25, pl-051, pl-052, pl-054, pl-055 | Authentication pages dominated pl-055. The targeted CSF identity outcome on PDF page 24 appeared sixth. |
| Form or annexure terms in surrounding prose | pl-005, pl-007, pl-008 | The contact form ranked third and the identity document list fifth. A reference to the annexure can precede the annexure itself. |
| Neighboring sections cover similar concepts | nist-16, pl-022, pl-034, pl-047 | On pl-022, authentication page 55 outranked the labeled page 54. Exact-page evaluation penalizes nearby context. |
| Vocabulary or phrasing mismatch | pl-013, pl-042 | None of the first ten BM25 pages matched the development labels. Fingerprint use and arrival-order questions deserve phrase-level inspection in a future iteration. |
| Multiple pieces of evidence | pl-057, pl-058, pl-059, pl-061, pl-062 | Two of the four multipart test cases lacked a required page at five. For pl-062 the second DPDP page arrived at rank six. |
| Plausible keywords without support | pl-074, pl-075, pl-076 | The system returned a page for a football question, a fictional salary and a fictional rail operator's incident count. Only pl-073 was rejected among the four test negatives. |

These groupings suggest explanations for inspection. They do not establish a single causal error per query. The nine development prompts with exact DPDP evidence provide another check. BM25 returned an entire matching span in the top five on seven of nine. DPDP-03 and DPDP-05 missed that stricter check. A page hit alone can conceal the wrong passage on the right page.

## 6. Operational conclusion

Use this release for evidence discovery with visible citations and human interpretation. Keep the [local safeguard demonstrations](docs/DEMO.md) separate from any claim about enterprise authentication or comprehensive data protection. For a future iteration, collect independent questions and page judgments, expand difficult negatives, evaluate answerability on a fresh split, and measure evidence coverage on multiple passages per page. A downstream answer generator would need its own faithfulness and unsupported-answer tests.
