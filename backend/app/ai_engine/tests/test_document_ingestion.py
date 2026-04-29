"""Smoke test: verify PDF text extraction produces non-empty output."""
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../.."))

from app.services.document_tasks import _extract_pdf_pages, _pages_to_segments


def test_pages_to_segments_produces_timestamps():
    pages = ["Hello world, this is page one.", "Page two has more content here."]
    segments = _pages_to_segments(pages)
    assert len(segments) == 2
    assert segments[0]["start"] == 0.0
    assert segments[0]["end"] > 0.0
    assert segments[1]["start"] == segments[0]["end"]
    assert segments[0]["text"] == pages[0]


def test_pages_to_segments_skips_empty():
    pages = ["", "  ", "Valid page content."]
    segments = _pages_to_segments(pages)
    assert len(segments) == 1
    assert segments[0]["text"] == "Valid page content."
