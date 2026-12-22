"""Test first-run downloads, offline reuse, and invalid editions without network access."""

from hashlib import sha256
from io import BytesIO

import pytest

import restore_sources

PDF = b"%PDF-1.7\nexample"
URL = "https://example.invalid/edition.pdf"


@pytest.fixture()
def source(monkeypatch, tmp_path):
    monkeypatch.setattr(restore_sources, "DATA", tmp_path)
    monkeypatch.setattr(
        restore_sources,
        "CATALOG",
        {
            "edition": {
                "role": "public",
                "source": URL,
                "sha256": sha256(PDF).hexdigest(),
            },
            "training": {"role": "restricted"},
        },
    )
    return tmp_path / "raw" / "edition.pdf"


def test_download_once_then_start_offline(source, monkeypatch):
    requests = []

    def download(request, timeout):
        requests.append(request.full_url)
        return BytesIO(PDF)

    monkeypatch.setattr(restore_sources, "urlopen", download)
    restore_sources.restore()
    assert source.read_bytes() == PDF
    restore_sources.restore()
    assert requests == [URL]


def test_reject_changed_download(source, monkeypatch):
    monkeypatch.setattr(
        restore_sources, "urlopen", lambda *a, **kw: BytesIO(b"unexpected edition")
    )
    with pytest.raises(SystemExit, match="edition"):
        restore_sources.restore()
    assert not source.exists()


def test_keep_existing_edition_on_mismatch(source, monkeypatch):
    source.parent.mkdir()
    source.write_bytes(b"local copy")
    monkeypatch.setattr(
        restore_sources,
        "urlopen",
        lambda *a, **kw: pytest.fail("Unexpected network access"),
    )
    with pytest.raises(SystemExit, match="edition"):
        restore_sources.restore()
    assert source.read_bytes() == b"local copy"
