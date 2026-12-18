"""The OCR.space key must come from the environment, never from source."""

from backend import extractor


def test_missing_key_skips_ocr_without_network(monkeypatch, tmp_path):
    monkeypatch.delenv("OCR_SPACE_API_KEY", raising=False)

    def fail(*args, **kwargs):
        raise AssertionError("OCR.space must not be called without a key")

    monkeypatch.setattr(extractor.requests, "post", fail)
    pdf = tmp_path / "scan.pdf"
    pdf.write_bytes(b"%PDF-1.4")
    assert extractor.extract_with_ocr_space(str(pdf)) == ""


def test_key_is_read_from_environment(monkeypatch, tmp_path):
    monkeypatch.setenv("OCR_SPACE_API_KEY", "test-key")
    sent = {}

    class FakeResponse:
        def json(self):
            return {"ParsedResults": [{"ParsedText": "INVOICE 42"}]}

    def fake_post(url, files, data):
        sent.update(data)
        return FakeResponse()

    monkeypatch.setattr(extractor.requests, "post", fake_post)
    pdf = tmp_path / "scan.pdf"
    pdf.write_bytes(b"%PDF-1.4")
    assert "INVOICE 42" in extractor.extract_with_ocr_space(str(pdf))
    assert sent["apikey"] == "test-key"
