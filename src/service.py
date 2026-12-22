"""One in-memory index per clearance level. All request data stays local."""

from collections import Counter
from tempfile import TemporaryDirectory
from threading import Lock
from time import perf_counter

from .corpus import BASE, CATALOG, load
from .search import Engine, reformulate
from .security import ROLES, Audit, redact, suspicious


def exercise():
    """Run real controls on fixed synthetic records without returning their content."""
    synthetic = {d: m for d, m in CATALOG.items() if m["role"] != "public"}
    records, stats = load("restricted", synthetic)
    fake = [
        dict(
            doc="a",
            page=1,
            role="public",
            text="Public framework introduction cyber incident",
        ),
        dict(
            doc="b",
            page=1,
            role="public",
            text="Recovery principles systems continuity",
        ),
    ]
    low = Engine(fake + records, "public")
    high = Engine(fake + records, "restricted")
    access = not low.search("Quartzbridge") and bool(high.search("Quartzbridge"))
    masked, n = redact(
        "Training: team@example.invalid +91 98765 43210 ABCDE1234F 4321 8765 4321"
    )
    with TemporaryDirectory() as dest:
        audit = Audit(dest)
        audit.add("public", "search", "test", ["example:1"])
        before = audit.verify()["valid"]
        audit.log.write_bytes(
            audit.log.read_bytes().replace(b"example:1", b"example:2")
        )
        detected = before and not audit.verify()["valid"]
    return [
        dict(
            label="Access boundaries",
            ok=access,
            detail="A restricted test passage appears only in the authorised index.",
        ),
        dict(
            label="PII masking", ok=n == 4 and stats["redactions"] == 4, detail=masked
        ),
        dict(
            label="Instruction quarantine",
            ok=stats["quarantine"] == 1 and not high.search("Helixshard"),
            detail="One synthetic document was excluded before ranking.",
        ),
        dict(
            label="Audit integrity",
            ok=detected,
            detail="A modified citation in a temporary audit log was detected.",
        ),
    ]


class Workspace:
    def __init__(self, demo=False, directory=BASE / ".runtime"):
        self.demo = demo
        self.audit = Audit(directory)
        self.lock = Lock()
        # Demo data contains only the bundled synthetic fixtures.
        self.pages, self.stats = load("restricted" if demo else "public")
        self.engines = {}
        self.engine("public")

    def engine(self, role):
        if role not in ROLES or (role != "public" and not self.demo):
            raise PermissionError("Role not available")
        with self.lock:
            if role not in self.engines:
                self.engines[role] = Engine(self.pages, role)
            return self.engines[role]

    def metadata(self, role):
        e = self.engine(role)
        counts = Counter(x["doc"] for x in e.pages)
        chunks = Counter(c["doc"] for c in e.chunks)
        docs = {
            d: {**CATALOG[d], "pages": count, "passages": chunks[d]}
            for d, count in counts.items()
        }
        return dict(
            documents=docs,
            passages=len(e.chunks),
            pages=len(e.pages),
            demo=self.demo,
            role=role,
            audit=self.audit.verify(),
            redactions=self.stats["redactions"],
            quarantine=self.stats["quarantine"],
        )

    def log(self, role, action, query, results):
        try:
            self.audit.add(
                role, action, query, [f"{r['doc']}:{r['page']}" for r in results]
            )
        except (ValueError, OSError) as exc:
            raise RuntimeError("Audit file needs attention") from exc

    def search(self, role, query, method, k, source=None):
        e = self.engine(role)
        if source and not any(p["doc"] == source for p in e.pages):
            raise PermissionError("Source unavailable")
        start = perf_counter()
        blocked = suspicious(query)
        result = [] if blocked else e.search(query, method, k, source)
        elapsed = round((perf_counter() - start) * 1000, 2)
        self.log(role, "blocked" if blocked else "search:" + method, query, result)
        return dict(
            hits=result,
            elapsed=elapsed,
            terms=[]
            if blocked
            else sorted(set(e.analyze(reformulate(query))) & e.cv.vocabulary_.keys()),
            blocked=blocked,
        )

    def page(self, role, doc, n):
        item = next(
            (p for p in self.engine(role).pages if (p["doc"], p["page"]) == (doc, n)),
            None,
        )
        if not item:
            raise PermissionError("Source unavailable")
        self.log(role, "page", "", [item])
        return item
