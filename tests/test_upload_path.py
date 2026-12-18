"""Uploaded filenames must never decide where the temp file is written or deleted."""

import os

import pytest
from fastapi.testclient import TestClient

from backend import api


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setattr(api, "TEMP_DIR", str(tmp_path / "output"))
    os.makedirs(api.TEMP_DIR)
    seen = {}

    def fake_extract(path):
        seen["path"] = path
        return "x" * 100

    monkeypatch.setattr(api, "extract_pdf_text", fake_extract)
    monkeypatch.setattr(api, "parse_with_regex", lambda text: {"ok": True})
    return TestClient(api.app), seen, tmp_path


@pytest.mark.parametrize("name", ["../../victim.pdf", "/tmp/victim.pdf", "..\\..\\victim.pdf"])
def test_hostile_filename_stays_in_temp_dir(client, name):
    http, seen, tmp_path = client
    victim = tmp_path / "victim.pdf"
    victim.write_text("keep me")

    resp = http.post("/extract", files={"file": (name, b"%PDF-1.4", "application/pdf")})

    assert resp.status_code == 200
    assert os.path.dirname(seen["path"]) == api.TEMP_DIR
    assert victim.read_text() == "keep me"
    assert os.listdir(api.TEMP_DIR) == []


def test_temp_name_keeps_only_allowed_suffix():
    assert api._temp_name("scan.PNG").endswith(".png")
    assert api._temp_name("evil.sh").endswith(".pdf")
    assert api._temp_name(None).endswith(".pdf")
    assert api._temp_name("a.pdf") != api._temp_name("a.pdf")
