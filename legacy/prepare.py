"""Recreate the three-source notebook workspace from the included originals."""

import shutil
import subprocess
import sys
from pathlib import Path

base = Path(__file__).resolve().parent
(base / "data" / "raw").mkdir(parents=True, exist_ok=True)
for stem in ["dpdp_act", "nist_csf", "nist_incident_response"]:
    source = base.parent / "data" / "raw" / (stem + ".pdf")
    dest = base / "data" / "raw" / source.name
    if not dest.exists():
        shutil.copyfile(source, dest)
subprocess.run([sys.executable, str(base / "src" / "ingest.py")], check=True, cwd=base)
