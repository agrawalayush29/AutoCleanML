"""
type_inferencer.py - Infers semantic type and metadata for every column.
Priority: column name keywords > pattern detection > statistical analysis.
"""
import json
import pandas as pd
import numpy as np
from pathlib import Path
from src.core.logger import logger

RULES_PATH = Path(__file__).parent.parent.parent / "config" / "domain_rules.json"


class TypeInferencer:
    def __init__(self, config: dict):
        self.config = config
        self._load_rules()

    def _load_rules(self):
        try:
            with open(RULES_PATH) as f:
                rules = json.load(f)
            self.domain_bounds  = rules["domain_bounds"]
            self.col_keywords   = rules["column_name_keywords"]
            self.target_keywords = rules["target_keywords"]
            self.id_keywords    = rules["id_keywords"]
        except Exception as e:
            logger.warning(f"Could not load domain_rules.json: {e}")
            self.domain_bounds   = {}
            self.col_keywords    = {}
            self.target_keywords = []
            self.id_keywords     = []

    def infer(self, df: pd.DataFrame, stats: dict, patterns: dict,
              domain: str = None) -> dict:
        meta = {}
        for col in df.columns:
            meta[col] = self._infer_column(
                df[col], col, stats.get(col, {}), patterns.get(col)
            )
        return meta

    def _infer_column(self, series: pd.Series, col_name: str,
                      stat: dict, pattern: str) -> dict:
        col_lower = col_name.lower().strip()
        non_null  = series.dropna()
        n_total   = len(series)

        meta = {
            "semantic_type":       "unknown",
            "inferred_dtype":      str(series.dtype),
            "is_id":               False,
            "is_target_candidate": False,
            "is_categorical":      False,
            "is_numeric":          False,
            "is_text":             False,
            "is_datetime":         False,
            "is_boolean":          False,
            "domain_bounds":       None,
            "unique_count":        stat.get("unique_count", series.nunique()),
            "null_count":          stat.get("null_count", int(series.isnull().sum())),
            "null_pct":            stat.get("null_pct", series.isnull().mean() * 100),
            "cardinality_ratio":   series.nunique() / max(n_total, 1),
        }

        if len(non_null) == 0:
            meta["semantic_type"] = "empty"
            return meta

        # ── IS ID? — Check first, highest priority ────────────────
        # Uses both id_keywords list AND col_keywords["id"] entries
        is_id = self._is_id_column(col_lower, series, meta)
        meta["is_id"] = is_id
        if is_id:
            meta["semantic_type"] = "id"
            meta["is_numeric"] = pd.api.types.is_numeric_dtype(series)
            return meta  # No further processing needed for IDs

        # ── SEMANTIC TYPE: keyword > pattern > statistics ─────────
        sem_type = (
            self._keyword_match(col_lower)
            or pattern
            or self._stat_infer(series, non_null)
        )
        meta["semantic_type"] = sem_type or "unknown"

        # ── SET FLAGS ─────────────────────────────────────────────
        meta["is_boolean"] = (
            sem_type == "boolean" or
            (series.nunique(dropna=True) <= 2 and
             set(series.dropna().unique()).issubset(
                 {0, 1, True, False, "0", "1", "yes", "no", "Yes", "No"}))
        )
        meta["is_datetime"] = sem_type in (
            "date", "date_iso", "date_us", "date_uk", "time", "timestamp"
        )
        meta["is_categorical"] = (
            sem_type in ("category", "gender", "boolean") or
            (not meta["is_datetime"] and
             meta["cardinality_ratio"] < self.config.get(
                 "semantic", {}).get("cardinality_cat_ratio", 0.05) and
             meta["unique_count"] <= 50)
        )
        meta["is_numeric"] = (
            pd.api.types.is_numeric_dtype(series) or
            sem_type in ("age", "salary", "price", "score", "count", "year",
                         "percentage", "probability", "numeric", "rating",
                         "weight", "height", "bmi", "temperature",
                         "latitude", "longitude", "currency")
        )
        meta["is_text"] = (
            sem_type in ("description", "text", "email", "phone",
                         "url", "address", "name") and not meta["is_numeric"]
        )
        meta["is_target_candidate"] = any(kw in col_lower for kw in self.target_keywords)
        meta["domain_bounds"] = self._get_bounds(sem_type, col_lower)

        return meta

    # ─────────────────────────────────────────────────────────────
    # Helpers
    # ─────────────────────────────────────────────────────────────

    def _is_id_column(self, col_lower: str, series: pd.Series, meta: dict) -> bool:
        """
        Checks if a column is an ID/key column using multiple signals:
          1. Column name exactly matches an id keyword (e.g. col == 'id')
          2. Column name contains an id keyword (e.g. 'user_id', 'product_key')
          3. Column name IS a known id keyword substring (e.g. 'uuid' in col)
          4. Statistical: near-unique numeric/string column
        """
        # Signal 1 & 2: exact match or col_lower contains keyword
        for kw in self.id_keywords:
            if col_lower == kw:           # exact: 'id' == 'id'
                return True
            if kw in col_lower:           # contains: '_id' in 'user_id'
                return True
            if col_lower in kw:           # reverse: 'id' in '_id'
                return True

        # Signal 3: col_keywords["id"] entries
        id_col_keys = self.col_keywords.get("id", [])
        for kw in id_col_keys:
            if col_lower == kw or kw in col_lower or col_lower in kw:
                return True

        # Signal 4: statistically unique (>95% unique, large column)
        if meta["cardinality_ratio"] > 0.95 and meta["unique_count"] > 50:
            return True

        return False

    def _keyword_match(self, col_lower: str) -> str:
        """Match column name against semantic type keywords."""
        for sem_type, keywords in self.col_keywords.items():
            if sem_type == "id":
                continue  # Already handled by _is_id_column
            for kw in keywords:
                if kw in col_lower or col_lower == sem_type:
                    return sem_type
        return None

    def _stat_infer(self, series: pd.Series, non_null: pd.Series) -> str:
        """Fallback: infer type from data statistics."""
        if pd.api.types.is_numeric_dtype(series):
            if set(series.dropna().unique()).issubset({0, 1}):
                return "boolean"
            if series.nunique() / max(len(series), 1) < 0.05 and series.nunique() <= 20:
                return "category"
            if len(series.dropna()) > 0 and series.max() <= 1.0 and series.min() >= 0.0:
                return "probability"
            return "numeric"

        if series.dtype == object:
            sample = non_null.sample(min(50, len(non_null)), random_state=42)
            try:
                pd.to_datetime(sample, format="mixed", dayfirst=False)
                return "date"
            except Exception:
                pass
            if series.nunique() / max(len(series), 1) < 0.05 or series.nunique() <= 20:
                return "category"
            avg_len = non_null.astype(str).str.len().mean()
            return "description" if avg_len > 50 else "text"

        return "unknown"

    def _is_id(self, col_lower: str, series: pd.Series, meta: dict) -> bool:
        """Legacy wrapper — kept for compatibility."""
        return self._is_id_column(col_lower, series, meta)

    def _get_bounds(self, sem_type: str, col_lower: str) -> list:
        for key, bounds in self.domain_bounds.items():
            if key == sem_type or key in col_lower:
                return bounds
        return None

    def suggest_target(self, df: pd.DataFrame, col_meta: dict,
                       ml_task: str) -> list:
        candidates = []
        cols = list(df.columns)
        for col, meta in col_meta.items():
            if meta.get("is_id"):
                continue
            score = 0
            if meta.get("is_target_candidate"):
                score += 100
            if cols.index(col) == len(cols) - 1:
                score += 30
            if ml_task in ("classification", "auto"):
                if meta.get("semantic_type") in ("boolean", "category") or \
                        meta.get("is_categorical"):
                    score += 40
                if meta.get("unique_count", 999) <= 10:
                    score += 20
            if ml_task in ("regression", "auto") and meta.get("is_numeric"):
                score += 15
            if score > 0:
                candidates.append((col, score))

        candidates.sort(key=lambda x: x[1], reverse=True)
        return [c for c, _ in candidates]
