"""
pattern_detector.py - Detects semantic patterns in column data values
"""
import re
import pandas as pd
from src.core.logger import logger

PATTERNS = {
    "email":       r'^[\w.+-]+@[\w-]+\.[a-zA-Z]{2,}$',
    "phone":       r'^\+?[(]?[0-9]{3}[)]?[-\s\.]?[0-9]{3}[-\s\.]?[0-9]{4,6}$',
    "url":         r'^https?://[^\s/$.?#].[^\s]*$',
    "postal_code": r'^\d{5}(-\d{4})?$|^[A-Z]\d[A-Z] \d[A-Z]\d$',
    "ip_address":  r'^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}$',
    "uuid":        r'^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$',
    "date_iso":    r'^\d{4}[-/]\d{2}[-/]\d{2}$',
    "date_us":     r'^\d{2}[-/]\d{2}[-/]\d{4}$',
    "date_uk":     r'^\d{2}[-/]\d{2}[-/]\d{4}$',
    "time":        r'^\d{2}:\d{2}(:\d{2})?$',
    "credit_card": r'^\d{4}[- ]?\d{4}[- ]?\d{4}[- ]?\d{4}$',
    "hex_color":   r'^#[0-9A-Fa-f]{6}$',
    "ssn":         r'^\d{3}-\d{2}-\d{4}$',
    "currency":    r'^[$\u20ac\u00a3\u00a5]\d{1,3}(,\d{3})*(\.\d{2})?$',
}


class PatternDetector:
    def __init__(self, config: dict):
        self.config = config
        self.threshold = config.get("semantic", {}).get("pattern_match_threshold", 0.80)

    def detect(self, df: pd.DataFrame) -> dict:
        results = {}
        for col in df.columns:
            non_null = df[col].dropna().astype(str)
            if len(non_null) == 0:
                results[col] = None
                continue
            results[col] = self._best_match(non_null)
        return results

    def _best_match(self, series: pd.Series) -> str:
        sample = series.sample(min(200, len(series)), random_state=42)
        best_pattern = None
        best_score = 0.0
        for name, pattern in PATTERNS.items():
            try:
                score = sample.str.match(pattern, na=False).mean()
                if score > best_score and score >= self.threshold:
                    best_score = score
                    best_pattern = name
            except Exception:
                continue
        return best_pattern
