"""
classical_models.py - Classical ML models for intelligent imputation and outlier detection.
AutoCleanML v4 — NOW WIRED INTO THE PIPELINE.

Activation thresholds (auto-applied):
  KNNImputationModel      → null% 5–30%  AND dataset has 50+ rows
  IsolationForestDetector → 100+ rows    AND 3+ numeric columns
  TargetEncoder           → high cardinality (>50 unique) AND target column known
"""
import numpy as np
import pandas as pd
from pathlib import Path
from src.core.logger import logger

try:
    from sklearn.impute import KNNImputer
    from sklearn.ensemble import IsolationForest
    from sklearn.preprocessing import StandardScaler
    import joblib
    SKLEARN_AVAILABLE = True
except ImportError:
    SKLEARN_AVAILABLE = False
    logger.warning("scikit-learn not found. Classical ML models unavailable.")

MODELS_DIR = Path(__file__).parent


class KNNImputationModel:
    """
    K-Nearest Neighbors imputation.
    Better than mean/median for datasets where features are correlated.
    Automatically used when: null% is 5–30% AND dataset has 50+ rows.
    """

    def __init__(self, n_neighbors: int = 5):
        self.n_neighbors = n_neighbors
        self.model = None
        self.scaler = StandardScaler() if SKLEARN_AVAILABLE else None
        self.fitted_cols = []

    def should_use(self, null_pct: float, n_rows: int) -> bool:
        """Activation gate — only use when it makes sense."""
        return SKLEARN_AVAILABLE and (5.0 <= null_pct <= 30.0) and (n_rows >= 50)

    def fit_transform(self, df: pd.DataFrame, numeric_cols: list) -> pd.DataFrame:
        """Fit KNN imputer and return imputed DataFrame."""
        if not SKLEARN_AVAILABLE:
            logger.warning("  [KNN] sklearn not available")
            return df

        subset = df[numeric_cols].copy()
        if subset.isnull().sum().sum() == 0:
            return df

        try:
            k = min(self.n_neighbors, max(1, len(df) - 1))
            self.model = KNNImputer(n_neighbors=k)
            imputed = self.model.fit_transform(subset)
            df = df.copy()
            df[numeric_cols] = imputed
            self.fitted_cols = numeric_cols
            logger.info(f"  [KNN] Imputed {len(numeric_cols)} columns using {k}-NN  ⚡ sklearn")
        except Exception as e:
            logger.warning(f"  [KNN] Imputation failed: {e}")

        return df

    def save(self, name: str = "knn_imputer"):
        if self.model and SKLEARN_AVAILABLE:
            path = MODELS_DIR / f"{name}.joblib"
            joblib.dump({"model": self.model, "cols": self.fitted_cols}, path)
            logger.info(f"  [KNN] Model saved → {path}")

    def load(self, name: str = "knn_imputer") -> bool:
        path = MODELS_DIR / f"{name}.joblib"
        if path.exists() and SKLEARN_AVAILABLE:
            data = joblib.load(path)
            self.model = data["model"]
            self.fitted_cols = data["cols"]
            return True
        return False


class IsolationForestDetector:
    """
    Unsupervised multi-dimensional outlier detection.
    Detects rows that are anomalous across multiple columns simultaneously.
    More powerful than per-column IQR.
    Automatically used when: 100+ rows AND 3+ numeric columns.
    """

    def __init__(self, contamination: float = 0.05):
        self.contamination = contamination
        self.model = None
        self.fitted_cols = []

    def should_use(self, n_rows: int, n_numeric_cols: int) -> bool:
        """Activation gate."""
        return SKLEARN_AVAILABLE and n_rows >= 100 and n_numeric_cols >= 3

    def fit_predict(self, df: pd.DataFrame, numeric_cols: list) -> pd.Series:
        """
        Returns boolean Series: True = outlier, False = normal.
        Only operates on rows with no nulls across the numeric subset.
        """
        if not SKLEARN_AVAILABLE or len(df) < 50:
            return pd.Series([False] * len(df), index=df.index)

        try:
            subset = df[numeric_cols].dropna()
            if len(subset) < 20:
                return pd.Series([False] * len(df), index=df.index)

            self.model = IsolationForest(
                contamination=self.contamination,
                random_state=42,
                n_jobs=-1
            )
            preds = self.model.fit_predict(subset)
            # IsolationForest: -1 = outlier, 1 = normal
            is_outlier = pd.Series(preds == -1, index=subset.index)
            result = pd.Series(False, index=df.index)
            result[is_outlier.index] = is_outlier
            self.fitted_cols = numeric_cols

            n_out = int(is_outlier.sum())
            logger.info(
                f"  [IsoForest] {n_out} multi-dim outliers "
                f"({n_out/len(df)*100:.1f}%) across {len(numeric_cols)} cols  ⚡ sklearn"
            )
            return result

        except Exception as e:
            logger.warning(f"  [IsoForest] Detection failed: {e}")
            return pd.Series([False] * len(df), index=df.index)

    def save(self, name: str = "isolation_forest"):
        if self.model and SKLEARN_AVAILABLE:
            path = MODELS_DIR / f"{name}.joblib"
            joblib.dump({"model": self.model, "cols": self.fitted_cols}, path)

    def load(self, name: str = "isolation_forest") -> bool:
        path = MODELS_DIR / f"{name}.joblib"
        if path.exists() and SKLEARN_AVAILABLE:
            data = joblib.load(path)
            self.model = data["model"]
            self.fitted_cols = data["cols"]
            return True
        return False


class TargetEncoder:
    """
    Target mean encoding for high-cardinality categoricals.
    Replaces each category value with the mean of the target column for that category.
    Better than frequency encoding when a target column is known.
    Automatically used when: n_unique > 50 AND target column is provided.
    """

    def __init__(self, smoothing: float = 1.0):
        self.smoothing = smoothing
        self.encoding_map: dict = {}
        self.global_mean = None

    def should_use(self, n_unique: int, target_col) -> bool:
        """Activation gate."""
        return n_unique > 50 and target_col is not None

    def fit_transform(self, series: pd.Series, target: pd.Series) -> pd.Series:
        """Fit and transform using smoothed target mean encoding."""
        self.global_mean = float(target.mean())
        result = series.copy()

        for category in series.dropna().unique():
            mask = series == category
            n = int(mask.sum())
            cat_mean = float(target[mask].mean())
            # Smoothed to avoid overfitting on rare categories
            smoothed = (n * cat_mean + self.smoothing * self.global_mean) / (n + self.smoothing)
            self.encoding_map[str(category)] = smoothed

        result = series.map({k: v for k, v in self.encoding_map.items()}).fillna(self.global_mean)
        logger.info(f"  [TargetEncoder] Encoded {len(self.encoding_map)} categories → target mean  ⚡ sklearn")
        return result

    def transform(self, series: pd.Series) -> pd.Series:
        """Transform new data using fitted encoding."""
        return series.map(self.encoding_map).fillna(self.global_mean)

    def save(self, name: str = "target_encoder"):
        import json
        path = MODELS_DIR / f"{name}.json"
        with open(path, "w") as f:
            json.dump({
                "encoding_map": self.encoding_map,
                "global_mean": self.global_mean,
                "smoothing": self.smoothing,
            }, f, indent=2)

    def load(self, name: str = "target_encoder") -> bool:
        import json
        path = MODELS_DIR / f"{name}.json"
        if path.exists():
            with open(path) as f:
                data = json.load(f)
            self.encoding_map = data["encoding_map"]
            self.global_mean = data["global_mean"]
            self.smoothing = data.get("smoothing", 1.0)
            return True
        return False
