"""
test_transformation.py - Unit tests for all Transformation modules
Run: python -m pytest tests/ -v

Updated to use pl.LazyFrame inputs, matching the v4 pipeline contract.
All transformation modules accept pl.LazyFrame and return pl.LazyFrame.
"""
import pytest
import numpy as np
import sys
from pathlib import Path

import polars as pl

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.transformation.type_converter import TypeConverter
from src.transformation.missing_handler import MissingHandler
from src.transformation.outlier_processor import OutlierProcessor
from src.transformation.duplicate_resolver import DuplicateResolver
from src.transformation.encoder import Encoder
from src.transformation.feature_engineer import FeatureEngineer

CONFIG = {
    "transformation": {
        "missing_col_threshold": 0.60,
        "missing_row_threshold": 0.70,
        "outlier_iqr_multiplier": 3.0,
        "outlier_strategy": "cap",
    },
    "semantic": {
        "max_cardinality_ohe": 10,
        "max_cardinality_label": 50,
    },
    "feature_engineering": {
        "create_date_features": True,
        "create_aggregate_features": True,
    }
}


def make_meta(sem_type="numeric", is_numeric=True, is_categorical=False,
              is_id=False, is_datetime=False, is_boolean=False,
              null_pct=0.0, unique_count=10, domain_bounds=None):
    return {
        "semantic_type": sem_type,
        "is_numeric": is_numeric,
        "is_categorical": is_categorical,
        "is_id": is_id,
        "is_datetime": is_datetime,
        "is_boolean": is_boolean,
        "null_pct": null_pct,
        "unique_count": unique_count,
        "domain_bounds": domain_bounds,
        "cardinality_ratio": 0.1,
    }


def lf(df: pl.DataFrame) -> pl.LazyFrame:
    """Helper: wrap a pl.DataFrame as a LazyFrame for module input."""
    return df.lazy()


# ─────────────────────────────────────────────
# TYPE CONVERTER TESTS
# ─────────────────────────────────────────────

class TestTypeConverter:
    def setup_method(self):
        self.converter = TypeConverter(CONFIG)

    def test_converts_numeric_strings(self):
        df = pl.DataFrame({"salary": ["50000", "60000", "70000", "80000", "90000"]})
        meta = {"salary": make_meta("salary", is_numeric=True)}
        result_lf, ops = self.converter.convert(lf(df), meta)
        result = result_lf.collect()
        assert result["salary"].dtype in (pl.Float64, pl.Int64)

    def test_strips_whitespace(self):
        df = pl.DataFrame({"name": ["  Alice  ", " Bob", "Carol "]})
        meta = {"name": make_meta("name", is_numeric=False)}
        result_lf, ops = self.converter.convert(lf(df), meta)
        result = result_lf.collect()
        assert result["name"][0] == "Alice"

    def test_normalizes_boolean_strings(self):
        df = pl.DataFrame({"active": ["yes", "no", "yes", "Yes", "No"]})
        meta = {"active": make_meta("boolean", is_boolean=True, is_numeric=False)}
        result_lf, ops = self.converter.convert(lf(df), meta)
        result = result_lf.collect()
        assert result["active"].dtype == pl.Boolean
        vals = set(result["active"].drop_nulls().to_list())
        assert vals.issubset({True, False})


# ─────────────────────────────────────────────
# MISSING HANDLER TESTS
# ─────────────────────────────────────────────

class TestMissingHandler:
    def setup_method(self):
        class MockSS:
            def select_all(self, *a, **k): return {}
        self.handler = MissingHandler(CONFIG, MockSS())

    def make_profile(self, col, null_pct=0.0, null_count=0,
                     median=None, top_value=None):
        cs = {"null_pct": null_pct, "null_count": null_count}
        if median is not None:
            cs["median"] = median
        if top_value is not None:
            cs["top_value"] = top_value
        return {"stats": {col: cs}}

    def test_imputes_numeric_with_median(self):
        df = pl.DataFrame({"age": [25.0, 30.0, None, 40.0, 35.0]})
        meta = {"age": make_meta("age", null_pct=20.0)}
        prof = self.make_profile("age", null_pct=20.0, null_count=1, median=32.5)
        strats = {"age": {"imputation": "median"}}
        result_lf, ops = self.handler.handle(lf(df), meta, strats, prof)
        result = result_lf.collect()
        assert result["age"].null_count() == 0

    def test_imputes_categorical_with_mode(self):
        df = pl.DataFrame({"dept": ["Eng", "HR", None, "Eng", "HR"]})
        meta = {"dept": make_meta("category", is_numeric=False,
                                  is_categorical=True, null_pct=20.0)}
        prof = self.make_profile("dept", null_pct=20.0, null_count=1, top_value="Eng")
        strats = {"dept": {"imputation": "mode"}}
        result_lf, ops = self.handler.handle(lf(df), meta, strats, prof)
        result = result_lf.collect()
        assert result["dept"].null_count() == 0

    def test_drops_high_missing_column(self):
        df = pl.DataFrame({
            "a":          [1, 2, 3, 4, 5],
            "mostly_null": [None, None, None, None, 1.0],
        })
        meta = {
            "a":          make_meta(null_pct=0),
            "mostly_null": make_meta(null_pct=80),
        }
        prof = {"stats": {"a": {"null_pct": 0}, "mostly_null": {"null_pct": 80}}}
        result_lf, ops = self.handler.handle(lf(df), meta, {}, prof)
        result = result_lf.collect()
        assert "mostly_null" not in result.columns

    def test_drops_sparse_rows(self):
        df = pl.DataFrame({
            "a": [1,    None, 3],
            "b": [4,    None, 6],
            "c": [7,    None, 9],
            "d": [10,   None, 12],
        })
        meta = {c: make_meta(null_pct=0) for c in df.columns}
        prof = {"stats": {c: {"null_pct": 0} for c in df.columns}}
        result_lf, ops = self.handler.handle(lf(df), meta, {}, prof)
        result = result_lf.collect()
        assert len(result) == 2  # Row 1 (all null) dropped


# ─────────────────────────────────────────────
# OUTLIER PROCESSOR TESTS
# ─────────────────────────────────────────────

class TestOutlierProcessor:
    def setup_method(self):
        class MockSS:
            pass
        self.processor = OutlierProcessor(CONFIG, MockSS())

    def test_caps_extreme_outliers(self):
        df = pl.DataFrame({"age": [25.0, 28.0, 30.0, 32.0, 35.0, 27.0, 29.0, 500.0]})
        meta = {"age": make_meta("age", domain_bounds=[0, 120])}
        constraints = {"age": {"min": 0, "max": 120, "source": "domain_rules"}}
        strats = {"age": {"outlier": "cap"}}
        result_lf, ops = self.processor.process(lf(df), meta, strats, constraints)
        result = result_lf.collect()
        assert result["age"].max() <= 120

    def test_replaces_domain_violations(self):
        df = pl.DataFrame({"age": [25.0, 30.0, 500.0, 35.0, -5.0]})
        meta = {"age": make_meta("age", domain_bounds=[0, 120])}
        constraints = {"age": {"min": 0, "max": 120, "source": "domain_rules"}}
        strats = {"age": {"outlier": "cap_with_domain"}}
        result_lf, ops = self.processor.process(lf(df), meta, strats, constraints)
        domain_ops = [o for o in ops if o["operation"] == "DomainViolation"]
        assert len(domain_ops) > 0

    def test_skips_id_columns(self):
        df = pl.DataFrame({"id": list(range(1, 100))})
        meta = {"id": make_meta("id", is_id=True)}
        constraints = {"id": {}}
        strats = {"id": {"outlier": "cap"}}
        result_lf, ops = self.processor.process(lf(df), meta, strats, constraints)
        outlier_ops = [o for o in ops if "Outlier" in o["operation"]]
        assert len(outlier_ops) == 0


# ─────────────────────────────────────────────
# DUPLICATE RESOLVER TESTS
# ─────────────────────────────────────────────

class TestDuplicateResolver:
    def setup_method(self):
        self.resolver = DuplicateResolver(CONFIG)

    def test_removes_exact_duplicates(self):
        df = pl.DataFrame({
            "name": ["Alice", "Bob", "Alice"],
            "age":  [25, 30, 25],
        })
        meta = {c: make_meta() for c in df.columns}
        result_lf, ops = self.resolver.resolve(lf(df), meta)
        result = result_lf.collect()
        assert len(result) == 2
        assert any(o["operation"] == "Deduplication" for o in ops)

    def test_no_ops_when_no_duplicates(self):
        df = pl.DataFrame({"a": [1, 2, 3], "b": [4, 5, 6]})
        meta = {c: make_meta() for c in df.columns}
        result_lf, ops = self.resolver.resolve(lf(df), meta)
        result = result_lf.collect()
        assert len(result) == 3


# ─────────────────────────────────────────────
# ENCODER TESTS
# ─────────────────────────────────────────────

class TestEncoder:
    def setup_method(self):
        self.encoder = Encoder(CONFIG)

    def test_binary_encodes_two_value_column(self):
        df = pl.DataFrame({"gender": ["Male", "Female", "Male", "Female", "Male"]})
        meta = {"gender": make_meta("gender", is_categorical=True,
                                    is_numeric=False, unique_count=2)}
        result_lf, ops = self.encoder.encode(lf(df), meta, target_col=None)
        result = result_lf.collect()
        assert result["gender"].dtype in (pl.Int8, pl.Int32, pl.Int64)
        assert set(result["gender"].drop_nulls().to_list()).issubset({0, 1})

    def test_label_encodes_medium_cardinality(self):
        # More than max_cardinality_ohe (10), so the encoder uses labels, not one-hot
        depts = [f"Dept{i}" for i in range(12)]
        df = pl.DataFrame({"dept": depts})
        meta = {"dept": make_meta("category", is_categorical=True,
                                   is_numeric=False, unique_count=12)}
        result_lf, ops = self.encoder.encode(lf(df), meta, target_col=None)
        result = result_lf.collect()
        # label encoding converts Utf8 → Int32
        assert result["dept"].dtype in (pl.Int32, pl.Int64)

    def test_does_not_encode_target_column(self):
        df = pl.DataFrame({"label": ["cat", "dog", "cat", "dog"]})
        meta = {"label": make_meta("category", is_categorical=True, is_numeric=False)}
        result_lf, ops = self.encoder.encode(lf(df), meta, target_col="label")
        result = result_lf.collect()
        assert "label" in result.columns
        assert result["label"].dtype == pl.Utf8


# ─────────────────────────────────────────────
# FEATURE ENGINEER TESTS
# ─────────────────────────────────────────────

class TestFeatureEngineer:
    def setup_method(self):
        self.engineer = FeatureEngineer(CONFIG)

    def test_extracts_date_features(self):
        df = pl.DataFrame({
            "join_date": pl.Series(
                ["2020-01-15", "2021-06-30", "2022-03-10"]
            ).str.strptime(pl.Date, format="%Y-%m-%d")
        })
        meta = {"join_date": make_meta("date", is_datetime=True, is_numeric=False)}
        result_lf, ops = self.engineer.engineer(lf(df), meta, target_col=None)
        result = result_lf.collect()
        assert any("join_date_year" in c or "year" in c for c in result.columns)

    def test_creates_aggregate_features(self):
        df = pl.DataFrame({
            "a": [1.0, 2.0, 3.0],
            "b": [4.0, 5.0, 6.0],
            "c": [7.0, 8.0, 9.0],
        })
        meta = {col: make_meta() for col in df.columns}
        result_lf, ops = self.engineer.engineer(lf(df), meta, target_col=None)
        result = result_lf.collect()
        assert any("_numeric_row_mean" in c or "row_mean" in c
                   for c in result.columns)
