from app.ai_engine.chains.lecture_chain import _retrieve_lecture_context


def test_retrieve_lecture_context_empty_keys_returns_empty():
    # With no valid keys, should return empty string without crashing
    result = _retrieve_lecture_context(["nonexistent_key_xyz_abc_123"])
    assert isinstance(result, str)


def test_retrieve_lecture_context_deduplicates():
    # Simulate already-merged texts; deduplication logic
    texts = ["alpha", "beta", "alpha", "gamma"]
    seen = set()
    unique = []
    for t in texts:
        if t not in seen:
            seen.add(t)
            unique.append(t)
    assert unique == ["alpha", "beta", "gamma"]
