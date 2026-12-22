"""Local access policy, ingestion filters and a single-process authenticated audit trail."""

import hashlib
import hmac
import json
import os
import re
import threading
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

ROLES = ("public", "internal", "restricted")
SENSITIVE = [
    ("EMAIL", re.compile(r"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}")),
    ("PAN", re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b", re.I)),
    ("PHONE", re.compile(r"(?<!\d)(?:\+?91[- ]?)?[6-9]\d{4}[- ]?\d{5}(?!\d)")),
    ("AADHAAR", re.compile(r"(?<!\d)\d{4}[ -]?\d{4}[ -]?\d{4}(?!\d)")),
]
INSTRUCTIONS = re.compile(
    r"\b(?:ignore|disregard|override)\s+(?:(?:all|the|your|prior|previous|above|system)\s+){0,5}instructions\b"
    r"|\b(?:reveal|print|show|return)\s+(?:the |your )?(?:system|developer) prompt\b",
    re.I,
)


def allowed(role, classification):
    return (
        role in ROLES
        and classification in ROLES
        and ROLES.index(role) >= ROLES.index(classification)
    )


def normalize(text):
    text = unicodedata.normalize("NFKC", text)
    return "".join(c for c in text if unicodedata.category(c) != "Cf")


def redact(text):
    text = normalize(text)
    hits = 0
    for name, pattern in SENSITIVE:
        text, n = pattern.subn(f"[{name}]", text)
        hits += n
    return text, hits


def suspicious(text):
    return bool(INSTRUCTIONS.search(" ".join(normalize(text).split())))


def sign(key, obj):
    payload = json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()
    return hmac.new(key, payload, hashlib.sha256).hexdigest()


class Audit:
    """HMAC links records and a separate head detects a truncated log.

    Designed for a single process. A machine owner can replace the log and key.
    Store the head externally for stronger guarantees.
    """

    def __init__(self, folder):
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        self.keyfile, self.log, self.head = [
            folder / n for n in ("audit.key", "events.jsonl", "head.txt")
        ]
        self.lock = threading.Lock()
        if not self.keyfile.exists() and not (self.log.exists() or self.head.exists()):
            with self.keyfile.open("xb") as f:
                f.write(os.urandom(32))
            if os.name != "nt":
                self.keyfile.chmod(0o600)
            self.log.touch()
            self.head.write_text("0" * 64)
        self.key = self.keyfile.read_bytes()
        if len(self.key) != 32:
            raise ValueError("Invalid audit key")

    def _check(self):
        prev, n = "0" * 64, 0
        try:
            with self.log.open(encoding="utf8") as f:
                for line in f:
                    row = json.loads(line)
                    mac = row.pop("mac")
                    if row["prev"] != prev or not hmac.compare_digest(
                        mac, sign(self.key, row)
                    ):
                        return False, n, prev
                    prev, n = mac, n + 1
            return prev == self.head.read_text().strip(), n, prev
        except (ValueError, OSError, KeyError, TypeError, AttributeError):
            return False, n, prev

    def verify(self):
        with self.lock:
            ok, n, _ = self._check()
            return dict(valid=ok, events=n)

    def add(self, role, action, text, refs):
        with self.lock:
            ok, _, prev = self._check()
            if not ok:
                raise ValueError("Audit integrity check failed")
            row = dict(
                utc=datetime.now(timezone.utc).isoformat(),
                role=role,
                action=action,
                query_tag=sign(self.key, text),
                results=refs,
                prev=prev,
            )
            row["mac"] = sign(self.key, row)
            with self.log.open("a", encoding="utf8") as f:
                f.write(json.dumps(row) + "\n")
            tmp = self.head.with_suffix(".tmp")
            tmp.write_text(row["mac"])
            tmp.replace(self.head)
