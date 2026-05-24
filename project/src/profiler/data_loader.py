"""
data_loader.py  —  AutoCleanML v4  (Polars-native, Parquet-first)

Returns pl.LazyFrame. Never calls .collect(). (v4)

The LazyFrame is the unit of currency for the entire pipeline.
.collect() is called exactly once: in orchestrator._save_all_outputs().

Input dispatch:
  .parquet → pl.scan_parquet()   (fastest — columnar, typed, predicate-pushdown)
  .csv     → pl.scan_csv()       (fully lazy — O(1) regardless of file size)

Large files (>= 400 MB):   scan stays lazy, load_sample() uses .head(N).collect()
  for the profiling step only (profilers need to see actual values).
  The LazyFrame returned is the full-file lazy plan — no data in RAM.

Small files: scan stays lazy — same code path.

No pandas dependency.
"""
from __future__ import annotations

import csv as _csv
from pathlib import Path
from src.core.logger import logger
from src.profiler.chunked_processor import ChunkedProcessor

import polars as pl

NULL_VALUES = ["", "NA", "N/A", "null", "NULL", "None", "nan", "NaN", "?"]


class DataLoader:
    def __init__(self, config: dict):
        self.config = config
        self.chunked_processor: ChunkedProcessor | None = None
        self.is_large_file   = False
        self.source_path: str | None = None
        self.source_is_parquet: bool = False
        # Sample DataFrame (pl.DataFrame) held for profiling on large files
        self._profile_sample: pl.DataFrame | None = None

    # ------------------------------------------------------------------ #

    def load(self, path: str) -> pl.LazyFrame:
        """
        Returns a pl.LazyFrame — no data is read into RAM yet.

        For large files: also populates self._profile_sample with .head(50_000)
        so profilers can see actual values without loading the whole file.

        For small files: self._profile_sample is None — profilers call
        lf.collect() on the LazyFrame themselves (data fits in RAM).
        """
        path = str(Path(path).resolve())
        self.source_path      = path
        self.source_is_parquet = Path(path).suffix.lower() == ".parquet"

        # O(1) size check — zero file scanning
        cp   = ChunkedProcessor(self.config)
        mode = cp.detect_mode(path)

        if self.source_is_parquet:
            logger.info("  Input format: Parquet ⚡ (fastest read path)")
        else:
            delimiter = self._detect_delimiter(path)
            encoding  = self._detect_encoding(path)
            logger.info(f"  Input format: CSV | encoding: {encoding} | delimiter: {delimiter!r}")

        if mode == "chunked":
            self.is_large_file     = True
            self.chunked_processor = cp
            est_ram = cp.estimate_memory_mb()
            logger.info(
                f"  Est. RAM if fully loaded: ~{est_ram:.0f} MB "
                f"→ chunked mode (lazy scan + streaming transforms)"
            )
            lf = self._make_lazy_frame(path)
            self._profile_sample = lf.head(50_000).collect()
            logger.info(
                f"  Profile sample: {len(self._profile_sample):,} rows × "
                f"{len(self._profile_sample.columns)} cols in RAM  "
                f"(full file stays lazy)"
            )
        else:
            self.is_large_file     = False
            self.chunked_processor = None
            self._profile_sample   = None
            lf = self._make_lazy_frame(path)
            logger.info("  LazyFrame ready — data stays lazy until collect()")

        return lf

    # ------------------------------------------------------------------ #

    def _make_lazy_frame(self, path: str) -> pl.LazyFrame:
        """
        Create a lazy scan — no rows read from disk yet. O(1).
        Parquet path uses scan_parquet (typed schema, predicate-pushdown).
        CSV path uses scan_csv.

        low_memory=True for large files: prevents Polars from pre-fetching
        entire column chunks aggressively when we're in streaming/chunked mode.
        """
        p = Path(path)
        try:
            if p.suffix.lower() == ".parquet":
                # For large files use low_memory=True to avoid greedy prefetch.
                # For small files low_memory=False is fine (faster parallelism).
                return pl.scan_parquet(
                    path,
                    low_memory=self.is_large_file,
                )
            else:
                delimiter = self._detect_delimiter(path)
                # 1_000 rows is ample for schema detection; 10_000 wastes I/O.
                return pl.scan_csv(
                    path,
                    separator=delimiter,
                    infer_schema_length=1_000,
                    null_values=NULL_VALUES,
                    try_parse_dates=False,
                    ignore_errors=True,
                )
        except Exception as exc:
            logger.error(f"  _make_lazy_frame failed: {exc}")
            raise

    # ------------------------------------------------------------------ #

    @staticmethod
    def _detect_delimiter(path: str) -> str:
        try:
            with open(path, encoding="utf-8", errors="ignore") as f:
                sample = f.read(4096)
            return _csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
        except Exception:
            return ","

    @staticmethod
    def _detect_encoding(path: str) -> str:
        try:
            import chardet
            with open(path, "rb") as f:
                raw = f.read(50_000)
            enc = chardet.detect(raw).get("encoding", "utf-8") or "utf-8"
            return enc.lower().replace("-", "")
        except Exception:
            return "utf8"
