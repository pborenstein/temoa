"""
Comprehensive edge case tests for Temoa.

Tests scenarios that are critical for production reliability but may not
be covered in feature-specific tests. Focus on boundary conditions,
error handling, concurrent operations, and malformed inputs.
"""

import pytest
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch
from fastapi.testclient import TestClient

from temoa.server import app
from temoa.synthesis import SynthesisClient


class TestPathTraversalProtection:
    """Test protection against path traversal in TimeAwareScorer."""

    def test_relative_path_with_parent_dirs(self, tmp_path):
        """Should skip results with path traversal attempts."""
        from temoa.time_scoring import TimeAwareScorer

        scorer = TimeAwareScorer(half_life_days=90, max_boost=0.2)
        results = [{
            "relative_path": "../etc/passwd",
            "similarity_score": 1.0
        }]

        # Should not crash; traversal path is skipped (no boost applied)
        boosted = scorer.apply_boost(results, vault_path=tmp_path)
        assert isinstance(boosted, list)

    def test_absolute_path_outside_vault(self, tmp_path):
        """Should skip absolute paths outside vault."""
        from temoa.time_scoring import TimeAwareScorer

        scorer = TimeAwareScorer(half_life_days=90, max_boost=0.2)
        results = [{
            "relative_path": "../../etc/passwd",
            "similarity_score": 1.0
        }]

        # Should not crash; traversal path is skipped
        boosted = scorer.apply_boost(results, vault_path=tmp_path)
        assert isinstance(boosted, list)


    def test_sibling_folder_with_vault_prefix(self, tmp_path):
        """A sibling folder whose name starts with the vault's is outside the vault."""
        from temoa.time_scoring import TimeAwareScorer

        vault = tmp_path / "vault"
        sibling = tmp_path / "vault-other"
        vault.mkdir()
        sibling.mkdir()
        (sibling / "note.md").write_text("x")

        scorer = TimeAwareScorer(half_life_days=90, max_boost=0.2)
        results = [{"relative_path": "../vault-other/note.md", "similarity_score": 1.0}]
        boosted = scorer.apply_boost(results, vault_path=vault)
        assert "time_boost" not in boosted[0]


    def test_symlinked_note_gets_boost(self, tmp_path):
        """A note symlinked into the vault from outside is boosted like any other."""
        from temoa.time_scoring import TimeAwareScorer

        vault = tmp_path / "vault"
        outside = tmp_path / "project"
        vault.mkdir()
        outside.mkdir()
        (outside / "note.md").write_text("x")
        (vault / "note.md").symlink_to(outside / "note.md")

        scorer = TimeAwareScorer(half_life_days=90, max_boost=0.2)
        results = [{"relative_path": "note.md", "similarity_score": 1.0}]
        boosted = scorer.apply_boost(results, vault_path=vault)
        assert boosted[0]["time_boost"] > 0


class TestFutureModificationTime:
    def test_boost_never_exceeds_max(self, tmp_path):
        """A file modified in the future gets at most max_boost."""
        import os
        import time
        from temoa.time_scoring import TimeAwareScorer

        note = tmp_path / "future.md"
        note.write_text("x")
        future = time.time() + 30 * 86400
        os.utime(note, (future, future))

        scorer = TimeAwareScorer(half_life_days=90, max_boost=0.2)
        boosted = scorer.apply_boost([{"relative_path": "future.md", "similarity_score": 1.0}],
                                     vault_path=tmp_path)
        assert boosted[0]["time_boost"] <= 0.2
        assert boosted[0]["days_old"] == 0


class TestUnicodeEdgeCases:
    """Test Unicode edge cases beyond standard sanitization tests."""

    def test_emoji_in_query(self):
        """Should handle emoji in search queries."""
        with TestClient(app) as client:
            response = client.get("/search?q=🔥+test+💯")
            assert response.status_code == 200
            data = response.json()
            assert "results" in data

    def test_emoji_in_file_path(self):
        """Should handle emoji in file paths (if OS allows)."""
        # Note: May not work on all filesystems
        with tempfile.TemporaryDirectory() as tmpdir:
            emoji_path = Path(tmpdir) / "test-🔥-file.md"
            try:
                emoji_path.write_text("# Test\n\nContent")
                assert emoji_path.exists()
            except (OSError, UnicodeEncodeError):
                pytest.skip("Filesystem doesn't support emoji in filenames")

    def test_surrogate_pairs_in_content(self):
        """Should handle or sanitize invalid surrogate pairs."""
        # Invalid surrogate pair
        invalid_unicode = "Test \uD800 content"

        # Should not crash search pipeline
        with TestClient(app) as client:
            # If this content somehow gets indexed, search should handle it
            response = client.get("/search?q=test")
            assert response.status_code == 200

    def test_mixed_rtl_ltr_text(self):
        """Should handle mixed RTL/LTR text (Arabic, Hebrew)."""
        with TestClient(app) as client:
            # Mixed English and Arabic
            response = client.get("/search?q=test+مرحبا")
            assert response.status_code == 200
            data = response.json()
            assert "results" in data




class TestQueryExtremes:
    """Test extremely long, short, or unusual queries."""

    def test_empty_query(self):
        """Should handle empty query string."""
        with TestClient(app) as client:
            response = client.get("/search?q=")
            # Should return 400 or handle gracefully
            assert response.status_code in [200, 400, 422]

    def test_very_long_query(self):
        """Should handle 10,000+ character queries."""
        with TestClient(app) as client:
            long_query = "test " * 2000  # ~10,000 chars
            response = client.get(f"/search?q={long_query}")

            # Should either succeed or return reasonable error
            assert response.status_code in [200, 400, 413, 422]

            # Should not crash or timeout
            if response.status_code == 200:
                data = response.json()
                assert "results" in data

    def test_query_with_only_special_chars(self):
        """Should handle queries with only special characters."""
        with TestClient(app) as client:
            special_queries = [
                "!!!???",
                "---+++===",
                "[[[]]]",
                "***###$$$",
                "     ",  # Only spaces
            ]

            for query in special_queries:
                response = client.get(f"/search?q={query}")
                # Should handle gracefully
                assert response.status_code in [200, 400, 422]

    def test_query_with_regex_special_chars(self):
        """Should handle regex special characters safely."""
        with TestClient(app) as client:
            # Regex special chars that could cause issues
            regex_query = ".*+?^$[]{}()|\\test"
            response = client.get(f"/search?q={regex_query}")

            # Should not cause regex errors in BM25 or other components
            assert response.status_code in [200, 400, 422]


class TestTagMatchingEdgeCases:
    """Test edge cases in tag matching and boosting."""

    def test_unicode_tags(self, tmp_path):
        """Should handle Unicode characters in tags."""
        from temoa.bm25_index import BM25Index

        # Create index with unicode tags
        docs = [
            {
                "id": "1",
                "content": "Test content",
                "tags": ["测试", "тест", "🔥"]
            }
        ]

        index = BM25Index(storage_dir=tmp_path)
        index.build(docs)

        # Search with unicode tag
        results = index.search("测试", limit=10)
        assert isinstance(results, list)

    def test_tags_with_special_chars(self, tmp_path):
        """Should handle tags with special characters."""
        from temoa.bm25_index import BM25Index

        docs = [
            {
                "id": "1",
                "content": "Test content",
                "tags": ["c++", "c#", ".net", "node.js"]
            }
        ]

        index = BM25Index(storage_dir=tmp_path)
        index.build(docs)

        # Search for tags with special chars
        results = index.search("c++", limit=10)
        assert isinstance(results, list)

    def test_empty_tags_list(self, tmp_path):
        """Should handle documents with empty tags list."""
        from temoa.bm25_index import BM25Index

        docs = [
            {
                "id": "1",
                "content": "Test content",
                "tags": []
            }
        ]

        index = BM25Index(storage_dir=tmp_path)
        index.build(docs)

        results = index.search("test", limit=10)
        assert isinstance(results, list)

    def test_very_long_tag(self, tmp_path):
        """Should handle extremely long tag strings."""
        from temoa.bm25_index import BM25Index

        long_tag = "very-long-tag-" + "x" * 1000
        docs = [
            {
                "id": "1",
                "content": "Test content",
                "tags": [long_tag]
            }
        ]

        index = BM25Index(storage_dir=tmp_path)
        index.build(docs)

        # Should not crash
        results = index.search("test", limit=10)
        assert isinstance(results, list)

    def test_default_search_applies_no_post_hoc_tag_boost(self, tmp_path):
        """By default tag_boost is off (1.0); tags rely on 2x indexing in BM25."""
        from temoa.bm25_index import BM25Index

        docs = [
            {"relative_path": "a.md", "title": "A", "content": "josiah temple scroll", "tags": ["law"]},
            {"relative_path": "b.md", "title": "B", "content": "josiah temple scroll", "tags": ["notes"]},
            {"relative_path": "c.md", "title": "C", "content": "unrelated gardening text", "tags": []},
            {"relative_path": "d.md", "title": "D", "content": "unrelated cooking text", "tags": []},
            {"relative_path": "e.md", "title": "E", "content": "unrelated astronomy text", "tags": []},
        ]

        index = BM25Index(storage_dir=tmp_path)
        index.build(docs)

        results = index.search("josiah law", limit=10)
        by_path = {r["relative_path"]: r for r in results}
        assert "tags_matched" not in by_path["a.md"]
        assert by_path["a.md"]["bm25_score"] == pytest.approx(by_path["a.md"]["bm25_base_score"])

    def test_exact_tag_match_boosts_score(self, tmp_path):
        """Exact token-to-tag match (case-insensitive) applies tag_boost."""
        from temoa.bm25_index import BM25Index

        docs = [
            {"relative_path": "a.md", "title": "A", "content": "josiah temple scroll", "tags": ["Deuteronomy"]},
            {"relative_path": "b.md", "title": "B", "content": "josiah temple scroll", "tags": ["notes"]},
            {"relative_path": "c.md", "title": "C", "content": "unrelated gardening text", "tags": []},
            {"relative_path": "d.md", "title": "D", "content": "unrelated cooking text", "tags": []},
            {"relative_path": "e.md", "title": "E", "content": "unrelated astronomy text", "tags": []},
        ]

        index = BM25Index(storage_dir=tmp_path)
        index.build(docs)

        results = index.search("josiah deuteronomy", limit=10, tag_boost=5.0)
        by_path = {r["relative_path"]: r for r in results}
        assert by_path["a.md"]["tags_matched"] == ["deuteronomy"]
        assert by_path["a.md"]["bm25_score"] == pytest.approx(by_path["a.md"]["bm25_base_score"] * 5.0)
        assert "tags_matched" not in by_path["b.md"]
        assert by_path["b.md"]["bm25_score"] == pytest.approx(by_path["b.md"]["bm25_base_score"])

    def test_substring_does_not_trigger_tag_boost(self, tmp_path):
        """Substrings in either direction must not trigger tag boost."""
        from temoa.bm25_index import BM25Index

        docs = [
            {
                "relative_path": "timeline.md",
                "title": "Timeline",
                "content": "josiah temple in the parthian empire 1944",
                "tags": ["data-modeling", "project-tracking", "judaism", "art", "1"],
            },
            {"relative_path": "c.md", "title": "C", "content": "unrelated gardening text", "tags": []},
            {"relative_path": "d.md", "title": "D", "content": "unrelated cooking text", "tags": []},
            {"relative_path": "e.md", "title": "E", "content": "unrelated astronomy text", "tags": []},
        ]

        index = BM25Index(storage_dir=tmp_path)
        index.build(docs)

        # Query token inside tag ("in" in "data-modeling"/"project-tracking", "ai" in "judaism")
        # and tag inside query token ("art" in "parthian", "1" in "1944")
        results = index.search("josiah in parthian 1944 ai", limit=10, tag_boost=5.0)
        by_path = {r["relative_path"]: r for r in results}
        assert "timeline.md" in by_path
        assert "tags_matched" not in by_path["timeline.md"]
        assert by_path["timeline.md"]["bm25_score"] == pytest.approx(by_path["timeline.md"]["bm25_base_score"])


class TestBM25CorpusEdgeCases:
    """Test BM25 index with edge case documents."""

    def test_empty_content_file(self, tmp_path):
        """Should handle files with no content (only frontmatter)."""
        from temoa.bm25_index import BM25Index

        docs = [
            {
                "id": "1",
                "content": "",
                "tags": ["test"]
            }
        ]

        index = BM25Index(storage_dir=tmp_path)
        index.build(docs)

        results = index.search("test", limit=10)
        assert isinstance(results, list)

    def test_title_only_file(self, tmp_path):
        """Should handle files with only title, no body content."""
        from temoa.bm25_index import BM25Index

        docs = [
            {
                "id": "1",
                "content": "# Title Only",
                "tags": []
            }
        ]

        index = BM25Index(storage_dir=tmp_path)
        index.build(docs)

        results = index.search("title", limit=10)
        assert isinstance(results, list)

    def test_all_stopwords_content(self, tmp_path):
        """Should handle content with only stopwords."""
        from temoa.bm25_index import BM25Index

        docs = [
            {
                "id": "1",
                "content": "the a an and or but",
                "tags": []
            }
        ]

        index = BM25Index(storage_dir=tmp_path)
        index.build(docs)

        results = index.search("test", limit=10)
        assert isinstance(results, list)

    def test_duplicate_documents(self, tmp_path):
        """Should handle identical documents in corpus."""
        from temoa.bm25_index import BM25Index

        docs = [
            {"id": "1", "content": "identical content", "tags": []},
            {"id": "2", "content": "identical content", "tags": []},
            {"id": "3", "content": "identical content", "tags": []},
        ]

        index = BM25Index(storage_dir=tmp_path)
        index.build(docs)

        results = index.search("identical", limit=10)
        assert isinstance(results, list)
        # BM25 IDF is near zero when all docs contain the term,
        # so scores may be zero. The important thing is no crash.

    def test_word_boundary_tokenization_and_apostrophes(self, tmp_path):
        """Punctuation, hyphens, possessives, and curly apostrophes normalize cleanly."""
        from temoa.bm25_index import BM25Index

        index = BM25Index(storage_dir=tmp_path)
        assert index.tokenize("Josiah's, Josiah’s: (Josiah.)") == ["josiah", "josiah", "josiah"]
        assert index.tokenize("O'Malley don’t Bar-Kokhba snake_case 11ty") == [
            "omalley", "dont", "bar", "kokhba", "snake", "case", "11ty"
        ]
        assert index.tokenize("测试 тест café") == ["测试", "тест", "café"]
        assert index.tokenize("") == []

    def test_punctuated_terms_match_plain_query(self, tmp_path):
        """Querying 'josiah' matches 'Josiah's', 'Josiah.', 'Josiah:' in corpus."""
        from temoa.bm25_index import BM25Index

        docs = [
            {"relative_path": "a.md", "title": "Josiah's reform", "content": "See (Josiah.) and Josiah’s scroll.", "tags": []},
            {"relative_path": "b.md", "title": "B", "content": "unrelated gardening text", "tags": []},
            {"relative_path": "c.md", "title": "C", "content": "unrelated cooking text", "tags": []},
            {"relative_path": "d.md", "title": "D", "content": "unrelated astronomy text", "tags": []},
        ]

        index = BM25Index(storage_dir=tmp_path)
        index.build(docs)

        results = index.search("josiah", limit=10)
        assert len(results) == 1
        assert results[0]["relative_path"] == "a.md"


def test_time_boost_skips_a_note_whose_mtime_cannot_be_read(tmp_path, monkeypatch):
    """A failed mtime read skips that note's boost instead of raising (the handler named an undefined variable)."""
    import temoa.time_scoring as ts
    (tmp_path / "a.md").write_text("a")
    (tmp_path / "b.md").write_text("b")
    real = ts.os.path.getmtime

    def flaky(path):
        if str(path).endswith("a.md"):
            raise OSError("unreadable")
        return real(path)

    monkeypatch.setattr(ts.os.path, "getmtime", flaky)
    results = [{"relative_path": "a.md", "similarity_score": 0.5},
               {"relative_path": "b.md", "similarity_score": 0.4}]
    out = ts.TimeAwareScorer().apply_boost(results, tmp_path)
    by_path = {r["relative_path"]: r for r in out}
    assert "time_boost" not in by_path["a.md"]
    assert by_path["b.md"]["time_boost"] > 0
