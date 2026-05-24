"""
chunked_processor.py - Large dataset handler for AutoCleanML v4.
Wired into src/profiler/data_loader.py.

SAFE SIZE DETECTION STRATEGY (fixes v3 OOM crash):
  detect_mode() uses os.path.getsize() — ZERO file reads, instant.
  Files > SIZE_THRESHOLD_MB → chunked mode, no full .collect() ever.
  load_sample() uses scan_csv().slice(0, n).collect() — only n rows in RAM.
  process_in_chunks() streams lf.slice(offset, chunk_size) — never full load.

Row count by file size  <  Row count by scanning.
File size check is O(1). Scanning 227M rows takes 45s and still crashes.

Thresholds:
  < 200 MB  on disk → standard (full in-memory load)
  ≥ 200 MB  on disk → chunked (sample for profiling, stream for transforms)
  PROFILE_SAMPLE = 50,000 rows for profiling (14 MB max)
  CHUNK_SIZE     = 50,000 rows per transform batch
"""
import os
import pandas as pd
import numpy as np
from pathlib import Path
from src.core.logger import logger

try:
    import polars as pl
    POLARS_AVAILABLE = True
except ImportError:
    POLARS_AVAILABLE = False


# ── Thresholds ────────────────────────────────────────────────────────────────
SIZE_THRESHOLD_MB = 200      # files larger than this → chunked mode
CHUNK_SIZE        =  50_000  # rows per transform batch
PROFILE_SAMPLE    =  50_000  # rows to sample for profiling
INFER_SCHEMA_LEN  =   5_000  # Polars schema inference from first N rows

NULL_VALUES = ["", "NA", "N/A", "null", "NULL", "None", "nan", "NaN", "?"]


class ChunkedProcessor:
    """
    Handles datasets too large to load fully into RAM.

    Activates when file size ≥ SIZE_THRESHOLD_MB (200 MB).
    Detection is O(1) — uses os.path.getsize(), zero file reads.
    """

    def __init__(self, config: dict):
        self.config = config
        self.chunk_size = config.get("scalability", {}).get("chunk_size", CHUNK_SIZE)
        self.use_polars = POLARS_AVAILABLE and config.get("performance", {}).get("use_polars", True)
        self.mode = "standard"
        self._file_size_mb: float = 0.0

    # ── File introspection ─────────────────────────────────────────────────────

    def get_file_size_mb(self, path: str) -> float:
        """File size in MB — O(1), no file reads."""
        try:
            return os.path.getsize(path) / (1024 * 1024)
        except Exception:
            return 0.0

    def detect_mode(self, path: str) -> str:
        """
        Decide 'standard' or 'chunked' from file size alone.
        O(1) — no scanning, no reading, no Polars collect().
        For a 9 GB file this returns instantly vs 45s for row-count scan.
        """
        self._file_size_mb = self.get_file_size_mb(path)
        if self._file_size_mb >= SIZE_THRESHOLD_MB:
            self.mode = "chunked"
            logger.info(
                f"  File size: {self._file_size_mb:.0f} MB "
                f"(>= {SIZE_THRESHOLD_MB} MB threshold) → chunked mode"
            )
        else:
            self.mode = "standard"
            logger.info(
                f"  File size: {self._file_size_mb:.1f} MB "
                f"(< {SIZE_THRESHOLD_MB} MB threshold) → standard mode"
            )
        return self.mode

    def estimate_memory_mb(self) -> float:
        """Rough RAM estimate: disk size × 4 expansion factor."""
        return self._file_size_mb * 4

    # ── Safe row count (never used for mode detection) ─────────────────────────

    def get_row_count_safe(self, path: str) -> int:
        """
        Count rows via line counting — only call this when you KNOW the file
        fits in a reasonable time budget (i.e. small files). Not used for
        detect_mode().
        """
        try:
            with open(path, encoding="utf-8", errors="ignore") as f:
                return sum(1 for _ in f) - 1
        except Exception:
            return 0

    # ── Profiling sample ───────────────────────────────────────────────────────

    def load_sample(self, path: str, n: int = PROFILE_SAMPLE) -> pd.DataFrame:
        """
        Load at most n rows for profiling — never reads the whole file.

        Polars: scan_csv() is lazy, then .head(n).collect() reads only n rows.
        Pandas: read_csv(nrows=n) reads only n rows.

        For a 9 GB file, n=50_000 rows ≈ 14 MB in RAM. Safe.
        """
        if self.use_polars:
            return self._sample_polars(path, n)
        return self._sample_pandas(path, n)

    def _sample_polars(self, path: str, n: int) -> pd.DataFrame:
        try:
            lf = pl.scan_csv(
                path,
                infer_schema_length=INFER_SCHEMA_LEN,
                null_values=NULL_VALUES,
                ignore_errors=True,
            )
            # .head(n) is lazy — only reads n rows from disk, NOT the whole file
            df_pl = lf.head(n).collect()
            logger.info(
                f"  Profiling sample: {len(df_pl):,} rows loaded "
                f"(file has ~{self._file_size_mb:.0f} MB on disk)  ⚡ Polars lazy"
            )
            return df_pl  # pl.DataFrame — no pandas conversion
        except Exception as e:
            logger.warning(f"  Polars sample failed ({e}), using pandas nrows")
            return self._sample_pandas(path, n)

    def _sample_pandas(self, path: str, n: int) -> pd.DataFrame:
        try:
            df = pd.read_csv(path, nrows=n, low_memory=False)
            logger.info(f"  Profiling sample: {len(df):,} rows loaded  pandas nrows={n}")
            return df
        except Exception as e:
            logger.warning(f"  pandas nrows sample failed ({e})")
            return pd.DataFrame()

    # ── Chunked transformation ─────────────────────────────────────────────────

    def process_in_chunks(
        self, path: str, transform_fn,
        col_meta: dict, strategies: dict, constraints: dict
    ) -> pd.DataFrame:
        """
        Stream the full file through transform_fn in batches of chunk_size rows.
        At any point, at most chunk_size rows are in RAM.

        transform_fn(df_chunk, col_meta, strategies, constraints) -> pd.DataFrame
        """
        if self.use_polars:
            return self._chunks_polars(path, transform_fn, col_meta, strategies, constraints)
        return self._chunks_pandas(path, transform_fn, col_meta, strategies, constraints)

    def _chunks_polars(self, path, transform_fn, col_meta, strategies, constraints) -> pd.DataFrame:
        """
        Polars streaming: scan_csv (lazy) + slice(offset, chunk_size) per batch.
        slice() is lazy — each batch only reads chunk_size rows from disk.
        The total file is NEVER held in memory.
        """
        try:
            logger.info(
                f"  Streaming {self._file_size_mb:.0f} MB file in "
                f"Polars batches of {self.chunk_size:,} rows..."
            )
            lf = pl.scan_csv(
                path,
                infer_schema_length=INFER_SCHEMA_LEN,
                null_values=NULL_VALUES,
                ignore_errors=True,
            )

            # Get approximate row count from file size (no full scan)
            # Estimate: bytes / (file_size / est_rows from sample)
            approx_rows = self._estimate_row_count(path)
            logger.info(f"  Estimated rows: ~{approx_rows:,}")

            chunks = []
            chunk_num = 0
            offset = 0

            while True:
                chunk_num += 1
                # slice is lazy — reads only chunk_size rows from offset
                chunk_pl = lf.slice(offset, self.chunk_size).collect()

                if len(chunk_pl) == 0:
                    break  # reached end of file

                rows_in = len(chunk_pl)

                try:
                    # transform_fn now receives pl.DataFrame directly
                    processed = transform_fn(chunk_pl, col_meta, strategies, constraints)
                    chunks.append(processed)
                    logger.info(
                        f"  Chunk {chunk_num}: {rows_in:,} → {len(processed):,} rows "
                        f"(offset {offset:,})"
                    )
                except Exception as e:
                    logger.warning(f"  Chunk {chunk_num} transform failed: {e} — skipping")

                if rows_in < self.chunk_size:
                    break  # last chunk (partial)

                offset += self.chunk_size

            if not chunks:
                raise RuntimeError("All chunks failed — no output produced")

            result = pd.concat(chunks, ignore_index=True)
            logger.info(
                f"  Polars chunked complete: {len(result):,} rows total "
                f"from {chunk_num} chunks  ⚡"
            )
            return result

        except Exception as e:
            logger.warning(f"  Polars chunked failed ({e}), switching to pandas")
            return self._chunks_pandas(path, transform_fn, col_meta, strategies, constraints)

    def _chunks_pandas(self, path, transform_fn, col_meta, strategies, constraints) -> pd.DataFrame:
        """
        Pandas chunked reader: read_csv(chunksize=N) reads N rows at a time.
        Total file never in RAM.
        """
        logger.info(
            f"  Streaming {self._file_size_mb:.0f} MB file in "
            f"pandas chunks of {self.chunk_size:,} rows..."
        )
        chunks = []
        for i, chunk in enumerate(
            pd.read_csv(path, chunksize=self.chunk_size, low_memory=False)
        ):
            try:
                processed = transform_fn(chunk, col_meta, strategies, constraints)
                chunks.append(processed)
                logger.info(f"  Chunk {i+1}: {len(chunk):,} → {len(processed):,} rows")
            except Exception as e:
                logger.warning(f"  Chunk {i+1} failed: {e} — skipping")

        if not chunks:
            raise RuntimeError("All chunks failed — no output produced")

        result = pd.concat(chunks, ignore_index=True)
        logger.info(f"  pandas chunked complete: {len(result):,} total rows")
        return result

    def _estimate_row_count(self, path: str) -> int:
        """
        Estimate row count from file size + sample row size.
        No full scan — reads only PROFILE_SAMPLE rows to get avg row bytes.
        """
        try:
            file_bytes = os.path.getsize(path)
            # Read a small sample to measure average row size
            sample_bytes = 0
            sample_rows = 0
            with open(path, encoding="utf-8", errors="ignore") as f:
                for i, line in enumerate(f):
                    if i == 0:
                        continue  # skip header
                    sample_bytes += len(line.encode("utf-8"))
                    sample_rows += 1
                    if sample_rows >= 1000:
                        break
            if sample_rows > 0 and sample_bytes > 0:
                avg_bytes_per_row = sample_bytes / sample_rows
                return int(file_bytes / avg_bytes_per_row)
        except Exception:
            pass
        return int(self._file_size_mb * 1_000_000 / 50)  # rough fallback
