"""
data_loader.py - Returns pl.LazyFrame natively. Never calls .collect(). (v4)

The LazyFrame is the unit of currency for the entire pipeline.
.collect() is called exactly once: in orchestrator._save_all_outputs().

Large files (>= 200 MB): scan_csv stays lazy, load_sample() uses .head(N).collect()
  for the profiling step only (profilers need to see actual values).
  The LazyFrame returned is the full-file lazy plan — no data in RAM.

Small files: scan_csv() still stays lazy — same code path.
"""
import os
import csv as _csv
from pathlib import Path
from src.core.logger import logger
from src.profiler.chunked_processor import ChunkedProcessor

try:
    import polars as pl
    POLARS_AVAILABLE = True
except ImportError:
    POLARS_AVAILABLE = False
    raise ImportError("Polars is required. Install with: pip install polars")

NULL_VALUES = ["", "NA", "N/A", "null", "NULL", "None", "nan", "NaN", "?"]


class DataLoader:
    def __init__(self, config: dict):
        self.config = config
        self.chunked_processor: ChunkedProcessor = None
        self.is_large_file = False
        self.source_path: str = None
        # Sample DataFrame (pl.DataFrame) held for profiling on large files
        self._profile_sample: "pl.DataFrame | None" = None

    def load(self, path: str) -> "pl.LazyFrame":
        """
        Returns a pl.LazyFrame — no data is read into RAM yet.

        For large files: also populates self._profile_sample with .head(50_000)
        so profilers can see actual values without loading the whole file.

        For small files: self._profile_sample is None — profilers call
        lf.collect() on the LazyFrame themselves (data fits in RAM).
        """
        path = str(path)
        self.source_path = path
        delimiter = self._detect_delimiter(path)
        encoding  = self._detect_encoding(path)
        logger.info(f"  Detected encoding: {encoding} | delimiter: {delimiter!r}")

        # O(1) size check — zero file scanning
        cp = ChunkedProcessor(self.config)
        mode = cp.detect_mode(path)

        if mode == "chunked":
            self.is_large_file = True
            self.chunked_processor = cp
            est_ram = cp.estimate_memory_mb()
            logger.info(
                f"  Est. RAM if fully loaded: ~{est_ram:.0f} MB "
                f"→ chunked mode (lazy scan + streaming transforms)"
            )
            # Materialize a small sample for profilers only
            lf = self._make_lazy_frame(path, delimiter)
            self._profile_sample = lf.head(50_000).collect()
            logger.info(
                f"  Profile sample: {len(self._profile_sample):,} rows x "
                f"{len(self._profile_sample.columns)} cols in RAM  "
                f"(full file stays lazy)"
            )
        else:
            self.is_large_file = False
            self.chunked_processor = None
            self._profile_sample = None
            lf = self._make_lazy_frame(path, delimiter)
            logger.info(f"  LazyFrame ready — data stays lazy until collect()")

        return lf

    def _make_lazy_frame(self, path: str, delimiter: str) -> "pl.LazyFrame":
        """
        Create a lazy scan — no rows read from disk yet.
        This is O(1) regardless of file size.
        """
        try:
            return pl.scan_csv(
                path,
                separator=delimiter,
                infer_schema_length=10_000,
                null_values=NULL_VALUES,
                try_parse_dates=False,
                ignore_errors=True,
            )
        except Exception as e:
            logger.error(f"  scan_csv failed: {e}")
            raise

    def _detect_delimiter(self, path: str) -> str:
        try:
            with open(path, encoding="utf-8", errors="ignore") as f:
                sample = f.read(4096)
            return _csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
        except Exception:
            return ","

    def _detect_encoding(self, path: str) -> str:
        try:
            import chardet
            with open(path, "rb") as f:
                raw = f.read(50_000)
            enc = chardet.detect(raw).get("encoding", "utf-8") or "utf-8"
            return enc.lower().replace("-", "")
        except Exception:
            return "utf8"
