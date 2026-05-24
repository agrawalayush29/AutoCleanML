"""
test_profiler.py - Unit tests for the Data Profiler module
Run: python -m pytest tests/ -v
"""
import pytest
import pandas as pd
import numpy as np
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.profiler.data_loader import DataLoader
from src.profiler.statistical_profiler import StatisticalProfiler
from src.profiler.distribution_analyzer import DistributionAnalyzer
from src.profiler.correlation_analyzer import CorrelationAnalyzer

CONFIG = {}


# ─────────────────────────────────────────────
# FIXTURES
# ─────────────────────────────────────────────

@pytest.fixture
def sample_df():
    return pd.DataFrame({
        "age":        [25, 30, 35, None, 40, 22, 28, 33, 45, 50],
        "salary":     [50000, 60000, 75000, 80000, None, 45000, 55000, 70000, 90000, 100000],
        "department": ["Eng", "HR", "Eng", "Mgmt", "HR", "Eng", "HR", "Mgmt", "Eng", "Finance"],
        "is_active":  [1, 1, 0, 1, 1, 0, 1, 1, 0, 1],
        "name":       ["Alice", "Bob", "Carol", "David", "Eve",
                       "Frank", "Grace", "Henry", "Iris", "Jack"],
    })


@pytest.fixture
def profiler():
    return StatisticalProfiler(CONFIG)


@pytest.fixture
def dist_analyzer():
    return DistributionAnalyzer(CONFIG)


@pytest.fixture
def corr_analyzer():
    return CorrelationAnalyzer(CONFIG)


# ─────────────────────────────────────────────
# DATA LOADER TESTS
# ─────────────────────────────────────────────

class TestDataLoader:
    def test_load_valid_csv(self, tmp_path):
        csv_file = tmp_path / "test.csv"
        csv_file.write_text("a,b,c\n1,2,3\n4,5,6\n")
        loader = DataLoader(CONFIG)
        df = loader.load(str(csv_file))
        assert df is not None
        assert df.shape == (2, 3)

    def test_load_nonexistent_file(self):
        loader = DataLoader(CONFIG)
        df = loader.load("nonexistent_file.csv")
        assert df is None

    def test_strips_column_whitespace(self, tmp_path):
        csv_file = tmp_path / "test.csv"
        csv_file.write_text(" col_a , col_b \n1,2\n")
        loader = DataLoader(CONFIG)
        df = loader.load(str(csv_file))
        assert "col_a" in df.columns
        assert " col_a " not in df.columns

    def test_removes_unnamed_columns(self, tmp_path):
        import pandas as pd
        csv_file = tmp_path / "test.csv"
        df = pd.DataFrame({"a": [1, 2], "b": [3, 4]})
        df.to_csv(str(csv_file))  # Creates Unnamed: 0 index column
        loader = DataLoader(CONFIG)
        loaded = loader.load(str(csv_file))
        assert all("Unnamed" not in c for c in loaded.columns)


# ─────────────────────────────────────────────
# STATISTICAL PROFILER TESTS
# ─────────────────────────────────────────────

class TestStatisticalProfiler:
    def test_profile_returns_all_columns(self, profiler, sample_df):
        result = profiler.profile(sample_df)
        assert set(result.keys()) == set(sample_df.columns)

    def test_null_count_correct(self, profiler, sample_df):
        result = profiler.profile(sample_df)
        assert result["age"]["null_count"] == 1
        assert result["salary"]["null_count"] == 1
        assert result["name"]["null_count"] == 0

    def test_numeric_stats_present(self, profiler, sample_df):
        result = profiler.profile(sample_df)
        for stat in ["mean", "median", "std", "min", "max", "q1", "q3"]:
            assert stat in result["age"], f"Missing stat: {stat}"

    def test_non_numeric_has_no_mean(self, profiler, sample_df):
        result = profiler.profile(sample_df)
        assert "mean" not in result["name"]

    def test_unique_count_correct(self, profiler, sample_df):
        result = profiler.profile(sample_df)
        assert result["department"]["unique_count"] == 4


# ─────────────────────────────────────────────
# DISTRIBUTION ANALYZER TESTS
# ─────────────────────────────────────────────

class TestDistributionAnalyzer:
    def test_returns_numeric_columns_only(self, dist_analyzer, sample_df):
        result = dist_analyzer.analyze(sample_df)
        for col in result:
            assert pd.api.types.is_numeric_dtype(sample_df[col])

    def test_shape_classification(self, dist_analyzer):
        normal_df = pd.DataFrame({"x": np.random.normal(0, 1, 500)})
        result = dist_analyzer.analyze(normal_df)
        assert "shape" in result["x"]
        assert result["x"]["shape"] in ("symmetric", "right_skewed", "left_skewed")

    def test_skewed_distribution_detected(self, dist_analyzer):
        skewed_df = pd.DataFrame({"x": np.random.exponential(2, 500)})
        result = dist_analyzer.analyze(skewed_df)
        assert result["x"]["shape"] == "right_skewed"


# ─────────────────────────────────────────────
# CORRELATION ANALYZER TESTS
# ─────────────────────────────────────────────

class TestCorrelationAnalyzer:
    def test_detects_perfect_correlation(self, corr_analyzer):
        df = pd.DataFrame({"a": [1, 2, 3, 4, 5], "b": [2, 4, 6, 8, 10]})
        result = corr_analyzer.analyze(df)
        assert len(result["high_correlation_pairs"]) == 1
        assert result["high_correlation_pairs"][0]["correlation"] == pytest.approx(1.0)

    def test_no_false_positives(self, corr_analyzer):
        np.random.seed(42)
        df = pd.DataFrame({
            "a": np.random.rand(100),
            "b": np.random.rand(100),
        })
        result = corr_analyzer.analyze(df)
        assert len(result["high_correlation_pairs"]) == 0

    def test_handles_single_column(self, corr_analyzer):
        df = pd.DataFrame({"a": [1, 2, 3]})
        result = corr_analyzer.analyze(df)
        assert result["high_correlation_pairs"] == []
