"""PolicyLens | Review 10 proposed DPDP development questions one at a time.

Save in src and run from the project with the same interpreter as ingest.py.
No search engine is run during review. Only explicitly accepted rows are saved,
in eval/dpdp_dev.jsonl. The original 35 questions are never opened for writing.
"""

import hashlib
import json
import sys
import textwrap
from io import BytesIO
from pathlib import Path
from tempfile import NamedTemporaryFile

from pypdf import PdfReader
from pypdf.errors import PdfReadError

ROOT = Path(__file__).resolve().parents[1]
DOC = "dpdp_act"

# Each tuple contains a PDF position, section, question type, question and
# two short anchors used to locate the passage in the user's own PDF.
# The end marker starts the next clause and is excluded from the passage.
DRAFTS = [
    (5, "2(f)", "keyword",
     "What age threshold does the DPDP Act use to define a child?",
     "(f) ", "(g) "),
    (6, "2(u)", "paraphrase",
     "Can accidentally losing access to personal information count as a breach "
     "even if no one else sees it? What condition must be met?",
     "(u) ", "(v) "),
    (7, "3(b)", "paraphrase",
     "What connection to India can bring an overseas company's data processing "
     "within the scope of the DPDP Act?",
     "(b) also apply", "(c) not apply"),
    (8, "6(1), illustration", "paraphrase",
     "In the medical app example, why is the patient's permission insufficient "
     "for the app to use the phone's address book?",
     "X, an individual, downloads", "(2) Any part"),
    (9, "6(4)", "keyword",
     "Under the DPDP Act, how easy should it be to withdraw consent compared "
     "with giving it?",
     "(4) Where consent", "(5) The consequences"),
    (10, "8(1)", "paraphrase",
     "If a Data Fiduciary hires an outside company to process customer records, "
     "can a contract shift all compliance responsibility to that company?",
     "(1) A Data Fiduciary shall, irrespective", "(2) A Data Fiduciary may"),
    (11, "8(7), illustration II", "paraphrase",
     "In the example of a closed savings account, why does the bank keep the "
     "customer's identity records and for how long?",
     "(II) X, an individual, decides", "(8) The purpose"),
    (12, "10(2)(a)", "keyword",
     "Where must a Significant Data Fiduciary's Data Protection Officer be based, "
     "and which governing body is the officer accountable to?",
     "(2) The Significant Data Fiduciary", "(b) appoint an independent"),
    (13, "14(1)-(2)", "paraphrase",
     "When can a nominated person exercise someone else's data rights, and "
     "what does the Act mean by incapacity?",
     "14. Right to nominate", "15. Duties of Data Principal"),
    (24, "Schedule, item 1", "keyword",
     "What maximum penalty does the DPDP Act's Schedule list for failing to "
     "take reasonable security safeguards to prevent a personal data breach?",
     "1. Breach in observing", "2. Breach in observing"),
]


def load_candidates(root):
    """Resolve every proposed span before asking the reviewer to decide."""
    source = (root / "data" / "raw" / f"{DOC}.pdf").read_bytes()
    digest = hashlib.sha256(source).hexdigest()
    manifest_path = root / "data" / "processed" / "manifest.json"
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        fingerprints = {d["doc"]: d["sha256"] for d in manifest["documents"]}
        if fingerprints.get(DOC) != digest:
            raise ValueError("DPDP PDF differs from the indexed copy. Check the edition before review.")

    reader = PdfReader(BytesIO(source))
    proposed = []
    for number, (page, section, kind, question, start, end) in enumerate(DRAFTS, 1):
        if page > len(reader.pages):
            raise ValueError(f"Missing PDF page {page}. Check the DPDP edition.")
        text = " ".join((reader.pages[page - 1].extract_text() or "").split())
        left = text.find(start)
        right = text.find(end, left + len(start))
        if left < 0 or right < 0 or text.count(start) != 1:
            raise ValueError(f"Could not verify section {section} on PDF page {page}.")
        passage = text[left:right].strip()
        row = {
            "id": f"dpdp-{number:02d}",
            "question": question,
            "type": kind,
            "split": "dev",
            "relevant": [{"doc": DOC, "page": page}],
            "evidence": [{"doc": DOC, "page": page, "section": section,
                          "text": passage, "source_sha256": digest}],
            "drafted_by": "AI",
        }
        proposed.append((row, text))
    return proposed


def read_approved(path, proposed):
    """Resume safely and refuse to overwrite unrelated or edited rows."""
    if not path.exists():
        return set()
    expected = {row["id"]: row for row, _ in proposed}
    approved = set()
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        key = row.get("id") if isinstance(row, dict) else None
        if not isinstance(key, str) or expected.get(key) != row or key in approved:
            raise ValueError(f"Unexpected or duplicate row in {path.name}. File preserved.")
        approved.add(key)
    return approved


def save_approved(path, proposed, approved):
    """Replace only the separate review file, keeping IDs in their original order."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                            delete=False, newline="\n") as tmp:
        temp_path = Path(tmp.name)
        for row, _ in proposed:
            if row["id"] in approved:
                tmp.write(json.dumps(row, ensure_ascii=False) + "\n")
    try:
        temp_path.replace(path)
    finally:
        temp_path.unlink(missing_ok=True)


def display(text):
    print(textwrap.fill(text, width=76, break_long_words=False))


def main(root=ROOT):
    path = root / "eval" / "dpdp_dev.jsonl"
    proposed = load_candidates(root)
    approved = read_approved(path, proposed)
    count = len(proposed)
    print(f"PolicyLens | DPDP review | {count} passages verified in the PDF")
    print(f"Previously accepted: {len(approved)}/{count}")
    print("Accept only if the passage answers the whole question. Skip uncertain cases.")
    print("Review the supplied Act as a document. These are not current legal advice.")

    for number, (row, page_text) in enumerate(proposed, 1):
        if row["id"] in approved:
            continue
        ref = row["evidence"][0]
        print("\n" + "-" * 60)
        print(f"[{number}/{count}] {row['id']} | PDF page {ref['page']} | {ref['section']}")
        display(row["question"])
        print("\nSource passage")
        display(ref["text"])
        while True:
            try:
                choice = input("\n[Y] Accept  [S] Skip  [P] Full page  [Q] Save and quit > ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                choice = "q"
            if choice in ("y", "yes"):
                approved.add(row["id"])
                save_approved(path, proposed, approved)
                print(f"Saved {row['id']}.")
                break
            if choice in ("s", "skip", "n", "no"):
                print("Skipped. This question will reappear on the next run.")
                break
            if choice == "p":
                display(page_text)
                print()
                display(row["question"])
            elif choice == "q":
                break
            else:
                print("Enter Y, S, P or Q.")
        if choice == "q":
            break

    pending = [row["id"] for row, _ in proposed if row["id"] not in approved]
    print(f"\nAccepted: {len(approved)}/{count}")
    print("Pending:", ", ".join(pending) if pending else "none")
    if approved:
        print("Saved: eval/dpdp_dev.jsonl")
    print("Unchanged: eval/gold_questions.jsonl")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    try:
        main()
    except (OSError, ValueError, KeyError, PdfReadError) as error:
        raise SystemExit(f"Review stopped: {error}") from None
