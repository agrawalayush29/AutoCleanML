"""
test_semantic.py - Unit tests for the Semantic Analyzer module
Run: python -m pytest tests/ -v
"""
import pytest
import pandas as pd
import numpy as np
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.semantic.pattern_detector import PatternDetector
from src.semantic.type_inferencer import TypeInferencer

CONFIG = {
    "semantic": {
        "pattern_match_threshold": 0.80,
        "cardinality_cat_ratio": 0.05,
        "max_cardinality_ohe": 10,
        "max_cardinality_label": 50,
    }
}


# ─────────────────────────────────────────────
# PATTERN DETECTOR TESTS
# ─────────────────────────────────────────────

class TestPatternDetector:
    def setup_method(self):
        self.detector = PatternDetector(CONFIG)

    def test_detects_emails(self):
        df = pd.DataFrame({"email": [
            "alice@example.com", "bob@test.org", "carol@company.co.uk",
            "dave@mail.com", "eve@domain.net"
        ]})
        result = self.detector.detect(df)
        assert result["email"] == "email"

    def test_detects_urls(self):
        df = pd.DataFrame({"website": [
            "https://google.com", "http://example.org",
            "https://github.com", "http://openai.com", "https://test.io"
        ]})
        result = self.detector.detect(df)
        assert result["website"] == "url"

    def test_detects_iso_dates(self):
        df = pd.DataFrame({"created": [
            "2023-01-15", "2022-06-30", "2024-03-01",
            "2021-12-25", "2020-07-04"
        ]})
        result = self.detector.detect(df)
        assert result["created"] == "date_iso"

    def test_no_false_positive_on_random_text(self):
        df = pd.DataFrame({"notes": [
            "some random text here", "another piece of text",
            "nothing special about this", "just words", "more text"
        ]})
        result = self.detector.detect(df)
        assert result["notes"] is None

    def test_handles_empty_column(self):
        df = pd.DataFrame({"empty": [None, None, None]})
        result = self.detector.detect(df)
        assert result["empty"] is None

    def test_detects_phone_numbers(self):
        df = pd.DataFrame({"phone": [
            "555-123-4567", "555-987-6543", "555-111-2222",
            "555-333-4444", "555-555-5555"
        ]})
        result = self.detector.detect(df)
        assert result["phone"] == "phone"


# ─────────────────────────────────────────────
# TYPE INFERENCER TESTS
# ─────────────────────────────────────────────

class TestTypeInferencer:
    def setup_method(self):
        self.inferencer = TypeInferencer(CONFIG)

    def _make_profile(self, df):
        from src.profiler.statistical_profiler import StatisticalProfiler
        return StatisticalProfiler({}).profile(df)

    def _make_patterns(self, df):
        return PatternDetector(CONFIG).detect(df)

    def test_infers_age_column(self):
        df = pd.DataFrame({"age": [25, 30, 35, 40, 45]})
        stats = self._make_profile(df)
        patterns = self._make_patterns(df)
        meta = self.inferencer.infer(df, stats, patterns)
        assert meta["age"]["semantic_type"] == "age"
        assert meta["age"]["is_numeric"] is True

    def test_infers_email_column(self):
        df = pd.DataFrame({"email": [
            "a@test.com", "b@test.com", "c@test.com", "d@test.com", "e@test.com"
        ]})
        stats = self._make_profile(df)
        patterns = self._make_patterns(df)
        meta = self.inferencer.infer(df, stats, patterns)
        assert meta["email"]["semantic_type"] == "email"

    def test_detects_id_column(self):
        df = pd.DataFrame({"user_id": range(1, 101)})
        stats = self._make_profile(df)
        patterns = self._make_patterns(df)
        meta = self.inferencer.infer(df, stats, patterns)
        assert meta["user_id"]["is_id"] is True

    def test_detects_categorical_column(self):
        df = pd.DataFrame({"dept": ["Eng", "HR", "Eng", "HR", "Mgmt"] * 20})
        stats = self._make_profile(df)
        patterns = self._make_patterns(df)
        meta = self.inferencer.infer(df, stats, patterns)
        assert meta["dept"]["is_categorical"] is True

    def test_domain_bounds_for_age(self):
        df = pd.DataFrame({"age": [25, 30, 35]})
        stats = self._make_profile(df)
        patterns = self._make_patterns(df)
        meta = self.inferencer.infer(df, stats, patterns)
        bounds = meta["age"]["domain_bounds"]
        assert bounds is not None
        assert bounds[0] == 0
        assert bounds[1] == 120

    def test_boolean_column_detected(self):
        df = pd.DataFrame({"is_active": [True, False, True, True, False]})
        stats = self._make_profile(df)
        patterns = self._make_patterns(df)
        meta = self.inferencer.infer(df, stats, patterns)
        assert meta["is_active"]["is_boolean"] is True

    def test_null_percentage_correct(self):
        df = pd.DataFrame({"salary": [50000, None, 70000, None, 90000]})
        stats = self._make_profile(df)
        patterns = self._make_patterns(df)
        meta = self.inferencer.infer(df, stats, patterns)
        assert meta["salary"]["null_pct"] == pytest.approx(40.0)

    def test_target_suggestion_last_column(self):
        df = pd.DataFrame({
            "feature1": [1, 2, 3, 4, 5],
            "feature2": [5, 4, 3, 2, 1],
            "target":   [0, 1, 0, 1, 0],
        })
        stats = self._make_profile(df)
        patterns = self._make_patterns(df)
        meta = self.inferencer.infer(df, stats, patterns)
        candidates = self.inferencer.suggest_target(df, meta, "classification")
        assert "target" in candidates[:2]
