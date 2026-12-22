# Source editions and evaluation data

The private archive includes the five original PDFs. A source-only checkout can restore them with `python restore_sources.py` after installing dependencies. Matching editions are required because page labels and evidence spans refer to these exact files. If a download differs, the script stops and leaves the existing files alone.

| File under `data/raw/` | Publisher link | PDF pages |
|---|---|---:|
| `nist_csf.pdf` | [NIST CSF 2.0 (2024)](https://nvlpubs.nist.gov/nistpubs/CSWP/NIST.CSWP.29.pdf) | 32 |
| `nist_incident_response.pdf` | [NIST SP 800-61r3 (2025)](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-61r3.pdf) | 48 |
| `nist_authentication.pdf` | [NIST SP 800-63B-4 (2025)](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-63B-4.pdf) | 129 |
| `dpdp_act.pdf` | [DPDP Act (2023)](https://indiacode.gov.in/server/api/core/bitstreams/52f9ecbb-b927-4ba6-ae6f-ca2fac50d4df/content) | 25 |
| `cert_in_directions.pdf` | [CERT-In Directions (2022)](https://www.cert-in.org.in/PDF/CERT-In_Directions_70B_28.04.2022.pdf) | 8 |

See [catalog.json](catalog.json) for SHA-256 fingerprints, display names and access levels. The total of 242 physical PDF pages includes pages with no searchable text. Page numbers count from the first physical page, including covers. Extracted text can lose columns, footnotes or page layout. The original publisher documents remain subject to their own terms. Keep the raw files out of the Git repository.

## Demo fixtures

The three short text records in `demo/` are fictional. One provides a handover with synthetic identifiers, one describes a restricted continuity drill, and one contains planted instruction text. None contribute to the public benchmark.

## Annotation provenance

The original 35 records are preserved in [the notebook dataset](../legacy/eval/gold_questions.jsonl). All of them are in development. The question, relevant pages and document names are retained.

| Origin | Development | Test | Meaning |
|---|---:|---:|---|
| `legacy` | 35 | 0 | Inherited NIST labels |
| `user_accepted` | 1 | 0 | DPDP-01 was explicitly accepted during an earlier manual session |
| `ai_checked` | 8 | 0 | DPDP records with exact normalized evidence checks and source fingerprints |
| `ai_authored` | 40 | 36 | New AI-authored prompts and proposed page labels, including unsupported questions |

DPDP-02 was skipped and is omitted. The release leaves the earlier manual review state untouched. Evidence matching tests whether a passage occurs in the document. It cannot certify that the passage fully answers a question.

Each JSONL row has a unique ID, a question, a type, a split, an origin and a list of relevant document-page pairs. Empty lists identify unsupported prompts. The evaluator checks the page IDs, any supplied evidence text and fingerprints, and exact duplicate strings and IDs across the two splits. Similar concepts can still occur on both sides. Treat all new labels as provisional unless independently validated.

Start with [dev.jsonl](../eval/dev.jsonl) when experimenting. The [test split](../eval/test.jsonl) has been scored for this release. Use an independent question set for a fresh evaluation after any further tuning.
