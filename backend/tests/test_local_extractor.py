"""Exercise the local Ollama extractor's control flow with a stubbed HTTP call (no model needed).
This checks OUR handling (schema, cost = 0, bad JSON) — not model quality."""
from types import SimpleNamespace

import pytest

from app.pipeline.extractors import ExtractionError
from app.pipeline.schema import Extraction


# ---------------------------------------------------------------- Ollama (local, free) extractor
def test_ollama_extractor_parses_and_costs_zero(monkeypatch):
    import httpx
    from app.pipeline.extractors import OllamaVisionExtractor
    seen = {}

    def fake_post(url, json, timeout):
        seen.update(json)
        content = Extraction(document_type="tax_invoice_full", total_amount=107.0).model_dump_json()
        return SimpleNamespace(status_code=200, json=lambda: {"message": {"content": content},
                                                               "prompt_eval_count": 2000, "eval_count": 500})
    monkeypatch.setattr(httpx, "post", fake_post)
    out = OllamaVisionExtractor().extract(_tiny_jpeg())
    assert out.cost_usd == 0.0 and out.extraction.total_amount == 107.0
    assert seen["think"] is False and "$defs" not in str(seen["format"])   # flat schema for local decoding


def test_ollama_bad_json_is_readable_error(monkeypatch):
    import httpx
    from app.pipeline.extractors import OllamaVisionExtractor
    monkeypatch.setattr(httpx, "post", lambda url, json, timeout: SimpleNamespace(
        status_code=200, json=lambda: {"message": {"content": "{not json"}}))
    with pytest.raises(ExtractionError):
        OllamaVisionExtractor().extract(_tiny_jpeg())


def _tiny_jpeg() -> bytes:
    import io
    from PIL import Image
    b = io.BytesIO()
    Image.new("RGB", (40, 40), "white").save(b, "JPEG")
    return b.getvalue()


def test_printed_date_conversion():
    from app.pipeline.thai import parse_printed_date
    assert parse_printed_date("23/11/2569") == "2026-11-23"
    assert parse_printed_date("5 ส.ค. 2569") == "2026-08-05"
    assert parse_printed_date("๒๓/๑๑/๒๕๖๙") == "2026-11-23"
    assert parse_printed_date("ไม่มีวันที่") is None
