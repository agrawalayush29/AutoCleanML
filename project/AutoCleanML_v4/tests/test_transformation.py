"""
test_transformation.py - Unit tests for all Transformation modules
Run: python -m pytest tests/ -v
"""
import pytest
import pandas as pd
import numpy as np
import sys
from pathlib import Path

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


# ─────────────────────────────────────────────
# TYPE CONVERTER TESTS
# ─────────────────────────────────────────────

class TestTypeConverter:
    def setup_method(self):
        self.converter = TypeConverter(CONFIG)

    def test_converts_numeric_strings(self):
        df = pd.DataFrame({"salary": ["50000", "60000", "70000", "80000", "90000"]})
        meta = {"salary": make_meta("salary", is_numeric=True)}
        result, ops = self.converter.convert(df, meta)
        assert pd.api.types.is_numeric_dtype(result["salary"])

    def test_strips_whitespace(self):
        df = pd.DataFrame({"name": ["  Alice  ", " Bob", "Carol "]})
        meta = {"name": make_meta("name", is_numeric=False)}
        result, ops = self.converter.convert(df, meta)
        assert result["name"].iloc[0] == "Alice"

    def test_drops_constant_columns(self):
        df = pd.DataFrame({"a": [1, 2, 3], "const": [5, 5, 5]})
        meta = {
            "a": make_meta(),
            "const": make_meta(unique_count=1)
        }
        result, ops = self.converter.convert(df, meta)
        assert "const" not in result.columns
        assert any(o["operation"] == "DropColumn" for o in ops)

    def test_drops_all_null_columns(self):
        df = pd.DataFrame({"a": [1, 2, 3], "empty": [None, None, None]})
        meta = {"a": make_meta(), "empty": make_meta()}
        result, ops = self.converter.convert(df, meta)
        assert "empty" not in result.columns

    def test_does_not_convert_email_to_numeric(self):
        df = pd.DataFrame({"email": ["123@test.com", "456@test.com"]})
        meta = {"email": make_meta("email", is_numeric=False)}
        result, ops = self.converter.convert(df, meta)
        assert result["email"].dtype == object

    def test_normalizes_boolean_strings(self):
        df = pd.DataFrame({"active": ["yes", "no", "yes", "Yes", "No"]})
        meta = {"active": make_meta("boolean", is_boolean=True, is_numeric=False)}
        result, ops = self.converter.convert(df, meta)
        assert set(result["active"].dropna().unique()).issubset({True, False})


# ─────────────────────────────────────────────
# MISSING HANDLER TESTS
# ─────────────────────────────────────────────

class TestMissingHandler:
    def setup_method(self):
        # Mock strategy selector
        class MockSS:
            def select_all(self, *a, **k): return {}
        self.handler = MissingHandler(CONFIG, MockSS())

    def make_strategies(self, method="median"):
        return {col: {"imputation": method} for col in ["age", "salary", "dept"]}

    def test_imputes_numeric_with_median(self):
        df = pd.DataFrame({"age": [25.0, 30.0, None, 40.0, 35.0]})
        meta = {"age": make_meta("age", null_pct=20.0)}
        strats = {"age": {"imputation": "median"}}
        result, ops = self.handler.handle(df, meta, strats, {"stats": {}})
        assert result["age"].isnull().sum() == 0

    def test_imputes_categorical_with_mode(self):
        df = pd.DataFrame({"dept": ["Eng", "HR", None, "Eng", "HR"]})
        meta = {"dept": make_meta("category", is_numeric=False, is_categorical=True, null_pct=20.0)}
        strats = {"dept": {"imputation": "mode"}}
        result, ops = self.handler.handle(df, meta, strats, {"stats": {}})
        assert result["dept"].isnull().sum() == 0

    def test_drops_high_missing_column(self):
        df = pd.DataFrame({
            "a": [1, 2, 3, 4, 5],
            "mostly_null": [None, None, None, None, 1.0]  # 80% missing
        })
        meta = {
            "a": make_meta(null_pct=0),
            "mostly_null": make_meta(null_pct=80)
        }
        result, ops = self.handler.handle(df, meta, {}, {"stats": {}})
        assert "mostly_null" not in result.columns

    def test_drops_sparse_rows(self):
        df = pd.DataFrame({
            "a": [1, None, 3],
            "b": [4, None, 6],
            "c": [7, None, 9],
            "d": [10, None, 12],
        })
        meta = {c: make_meta(null_pct=0) for c in df.columns}
        result, ops = self.handler.handle(df, meta, {}, {"stats": {}})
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
        data = [25, 28, 30, 32, 35, 27, 29, 500]  # 500 is outlier
        df = pd.DataFrame({"age": data})
        meta = {"age": make_meta("age", domain_bounds=[0, 120])}
        constraints = {"age": {"min": 0, "max": 120, "source": "domain_rules"}}
        strats = {"age": {"outlier": "cap"}}
        result, ops = self.processor.process(df, meta, strats, constraints)
        assert result["age"].max() <= 120

    def test_replaces_domain_violations(self):
        df = pd.DataFrame({"age": [25.0, 30.0, 500.0, 35.0, -5.0]})
        meta = {"age": make_meta("age", domain_bounds=[0, 120])}
        constraints = {"age": {"min": 0, "max": 120, "source": "domain_rules"}}
        strats = {"age": {"outlier": "cap_with_domain"}}
        result, ops = self.processor.process(df, meta, strats, constraints)
        domain_ops = [o for o in ops if o["operation"] == "DomainViolation"]
        assert len(domain_ops) > 0

    def test_skips_id_columns(self):
        df = pd.DataFrame({"id": list(range(1, 100))})
        meta = {"id": make_meta("id", is_id=True)}
        constraints = {"id": {}}
        strats = {"id": {"outlier": "cap"}}
        result, ops = self.processor.process(df, meta, strats, constraints)
        outlier_ops = [o for o in ops if "Outlier" in o["operation"]]
        assert len(outlier_ops) == 0


# ─────────────────────────────────────────────
# DUPLICATE RESOLVER TESTS
# ─────────────────────────────────────────────

class TestDuplicateResolver:
    def setup_method(self):
        self.resolver = DuplicateResolver(CONFIG)

    def test_removes_exact_duplicates(self):
        df = pd.DataFrame({
            "name": ["Alice", "Bob", "Alice"],
            "age":  [25, 30, 25],
        })
        meta = {c: make_meta() for c in df.columns}
        result, ops = self.resolver.resolve(df, meta)
        assert len(result) == 2
        assert any(o["operation"] == "Deduplication" for o in ops)

    def test_ignores_id_column_in_dup_check(self):
        df = pd.DataFrame({
            "id":   [1, 2, 3],
            "name": ["Alice", "Alice", "Alice"],
            "age":  [25, 25, 25],
        })
        meta = {
            "id":   make_meta(is_id=True),
            "name": make_meta(is_id=False),
            "age":  make_meta(is_id=False),
        }
        result, ops = self.resolver.resolve(df, meta)
        assert len(result) == 1  # All 3 rows are duplicates ignoring id

    def test_no_ops_when_no_duplicates(self):
        df = pd.DataFrame({"a": [1, 2, 3], "b": [4, 5, 6]})
        meta = {c: make_meta() for c in df.columns}
        result, ops = self.resolver.resolve(df, meta)
        assert len(result) == 3
        assert len(ops) == 0


# ─────────────────────────────────────────────
# ENCODER TESTS
# ─────────────────────────────────────────────

class TestEncoder:
    def setup_method(self):
        self.encoder = Encoder(CONFIG)

    def test_binary_encodes_two_value_column(self):
        df = pd.DataFrame({"gender": ["Male", "Female", "Male", "Female", "Male"]})
        meta = {"gender": make_meta("gender", is_categorical=True, is_numeric=False, unique_count=2)}
        result, ops = self.encoder.encode(df, meta, target_col=None)
        assert result["gender"].isin([0, 1]).all()

    def test_one_hot_encodes_low_cardinality(self):
        df = pd.DataFrame({"dept": ["Eng", "HR", "Mgmt", "Eng", "HR"]})
        meta = {"dept": make_meta("category", is_categorical=True, is_numeric=False, unique_count=3)}
        result, ops = self.encoder.encode(df, meta, target_col=None)
        assert "dept" not in result.columns
        assert any("dept_" in c for c in result.columns)

    def test_does_not_encode_target_column(self):
        df = pd.DataFrame({"label": ["cat", "dog", "cat", "dog"]})
        meta = {"label": make_meta("category", is_categorical=True, is_numeric=False)}
        result, ops = self.encoder.encode(df, meta, target_col="label")
        assert "label" in result.columns
        assert result["label"].dtype == object


# ─────────────────────────────────────────────
# FEATURE ENGINEER TESTS
# ─────────────────────────────────────────────

class TestFeatureEngineer:
    def setup_method(self):
        self.engineer = FeatureEngineer(CONFIG)

    def test_extracts_date_features(self):
        df = pd.DataFrame({
            "join_date": pd.to_datetime(["2020-01-15", "2021-06-30", "2022-03-10"])
        })
        meta = {"join_date": make_meta("date", is_datetime=True, is_numeric=False)}
        result, ops = self.engineer.engineer(df, meta, target_col=None)
        assert "join_date_year" in result.columns
        assert "join_date_month" in result.columns
        assert "join_date_is_weekend" in result.columns
        assert "join_date" not in result.columns

    def test_creates_aggregate_features(self):
        df = pd.DataFrame({
            "a": [1.0, 2.0, 3.0],
            "b": [4.0, 5.0, 6.0],
            "c": [7.0, 8.0, 9.0],
        })
        meta = {col: make_meta() for col in df.columns}
        result, ops = self.engineer.engineer(df, meta, target_col=None)
        assert "_numeric_row_mean" in result.columns
        assert "_numeric_row_std" in result.columns
