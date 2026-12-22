"""Restore missing public PDF editions after a source-only checkout. Never replace an existing file."""

from hashlib import sha256
from urllib.request import Request, urlopen

from src.corpus import CATALOG, DATA


def restore():
    failed = []
    for doc, d in CATALOG.items():
        if d["role"] != "public":
            continue
        dest = DATA / "raw" / f"{doc}.pdf"
        try:
            if dest.is_file():
                content = dest.read_bytes()
            else:
                print(f"Downloading {dest.name} ...", flush=True)
                req = Request(
                    d["source"], headers={"User-Agent": "Mozilla/5.0 PolicyLens/1.0"}
                )
                with urlopen(req, timeout=45) as response:
                    content = response.read(15 * 1024 * 1024)
            if sha256(content).hexdigest() != d["sha256"]:
                raise ValueError(
                    "This file does not match the catalog. See data/README.md "
                    "for the required edition."
                )
            if not dest.exists():
                dest.parent.mkdir(exist_ok=True)
                with dest.open("xb") as stream:
                    stream.write(content)
            print("Verified", dest.name)
        except (ValueError, OSError) as e:
            print(dest.name, str(e))
            print(f"Required source: {d['source']}")
            failed.append(doc)
    if failed:
        raise SystemExit("Missing matching editions for " + ", ".join(failed))


if __name__ == "__main__":
    restore()
