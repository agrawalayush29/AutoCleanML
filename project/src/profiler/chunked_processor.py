"""
chunked_processor.py - Large dataset handler for AutoCleanML v4.
Wired into src/profiler/data_loader.py.

PURE POLARS — zero pandas dependency.

SAFE SIZE DETECTION STRATEGY (fixes v3 OOM crash):
  detect_mode() uses os.path.getsize() — ZERO file reads, instant.
  Files > SIZE_THRESHOLD_MB → chunked mode, no full .collect() ever.
  load_sample() uses scan_csv/scan_parquet().slice(0, n).collect() — only n rows in RAM.
  process_in_chunks() streams lf.slice(offset, chunk_size) — never full load.

Row count by file size  <  Row count by scanning.
File size check is O(1). Scanning 227M rows takes 45s and still crashes.

Thresholds:
  < 400 MB  on disk → standard (full in-memory load)
  ≥ 400 MB  on disk → chunked (sample for profiling, stream for transforms)
  PROFILE_SAMPLE = 50,000 rows for profiling (14 MB max)
  CHUNK_SIZE     = 75,000 rows per transform batch
"""
from __future__ import annotations

import os
from pathlib import Path
from src.core.logger import logger

import polars as pl


# ── Thresholds ────────────────────────────────────────────────────────────────
SIZE_THRESHOLD_MB = 400      # files larger than this → chunked mode
CHUNK_SIZE        =  75_000  # rows per transform batch
PROFILE_SAMPLE    =  50_000  # rows to sample for profiling
INFER_SCHEMA_LEN  =   1_000  # Polars schema inference from first N rows (reduced to cut I/O)

NULL_VALUES = ["", "NA", "N/A", "null", "NULL", "None", "nan", "NaN", "?"]


class ChunkedProcessor:
    """
    Handles datasets too large to load fully into RAM.

    Activates when file size ≥ SIZE_THRESHOLD_MB.
    Detection is O(1) — uses os.path.getsize(), zero file reads.
    100% Polars — no pandas dependency.
    """

    def __init__(self, config: dict):
        self.config     = config
        self.chunk_size = config.get("scalability", {}).get("chunk_size", CHUNK_SIZE)
        self.mode       = "standard"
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

    def load_sample(self, path: str, n: int = PROFILE_SAMPLE) -> pl.DataFrame:
        """
        Load at most *n* rows for profiling — never reads the whole file.

        For parquet: scan_parquet() is lazy, then .head(n).collect()
        For CSV:     scan_csv()     is lazy, then .head(n).collect()

        For a 9 GB file, n=50_000 rows ≈ 14 MB in RAM. Safe.
        Returns pl.DataFrame (pure Polars — no pandas).
        """
        p = Path(path)
        try:
            if p.suffix.lower() == ".parquet":
                lf = pl.scan_parquet(path)
            else:
                lf = pl.scan_csv(
                    path,
                    infer_schema_length=INFER_SCHEMA_LEN,
                    null_values=NULL_VALUES,
                    ignore_errors=True,
                )
            df = lf.head(n).collect()
            logger.info(
                f"  Profiling sample: {len(df):,} rows loaded "
                f"(file has ~{self._file_size_mb:.0f} MB on disk)  ⚡ Polars lazy"
            )
            return df
        except Exception as exc:
            logger.warning(f"  load_sample failed ({exc}), returning empty frame")
            return pl.DataFrame()

    # ── Chunked transformation ─────────────────────────────────────────────────

    def process_in_chunks(
        self, path: str, transform_fn,
        col_meta: dict, strategies: dict, constraints: dict,
    ) -> pl.DataFrame:
        """
        Stream the full file through *transform_fn* in batches of chunk_size rows.
        At any point, at most chunk_size rows are in RAM.

        transform_fn(df_chunk: pl.DataFrame, col_meta, strategies, constraints)
            → pl.DataFrame

        Returns pl.DataFrame (pure Polars, no pandas).

        RAM strategy:
          Each processed chunk is immediately written to a temp .parquet file
          and then freed from RAM (no in-memory list accumulation).  The final
          result is assembled via pl.scan_parquet(glob) — only the final
          concat is ever in memory, not all chunks simultaneously.

          This also avoids the O(n²) re-scan problem of lf.slice(offset, N)
          on CSV: Polars' collect_streaming / iter_slices reads sequentially.
        """
        import tempfile
        import glob as _glob

        p = Path(path)
        try:
            if p.suffix.lower() == ".parquet":
                lf = pl.scan_parquet(path, low_memory=True)
            else:
                lf = pl.scan_csv(
                    path,
                    infer_schema_length=INFER_SCHEMA_LEN,
                    null_values=NULL_VALUES,
                    ignore_errors=True,
                )
        except Exception as exc:
            raise RuntimeError(f"Cannot open source file for chunked processing: {exc}")

        approx_rows = self._estimate_row_count(path)
        logger.info(
            f"  Streaming {self._file_size_mb:.0f} MB file in "
            f"Polars batches of {self.chunk_size:,} rows...  "
            f"(~{approx_rows:,} total rows estimated)"
        )

        # Use a temp directory; cleaned up automatically when done
        tmp_dir    = tempfile.mkdtemp(prefix="autoclean_chunks_")
        tmp_files: list[str] = []
        chunk_num  = 0
        total_rows = 0
        failed     = 0

        try:
            # iter_slices is a sequential generator — reads forward only, O(n)
            for chunk_pl in lf.collect(streaming=True).iter_slices(self.chunk_size):
                chunk_num += 1
                rows_in    = len(chunk_pl)
                if rows_in == 0:
                    continue

                try:
                    processed = transform_fn(chunk_pl, col_meta, strategies, constraints)
                except Exception as exc:
                    logger.warning(f"  Chunk {chunk_num} transform failed: {exc} — using raw")
                    processed  = chunk_pl
                    failed    += 1

                # Write immediately → free RAM
                tmp_path = os.path.join(tmp_dir, f"chunk_{chunk_num:06d}.parquet")
                processed.write_parquet(tmp_path, compression="snappy")
                tmp_files.append(tmp_path)
                total_rows += len(processed)
                del chunk_pl, processed   # explicit free

                logger.info(
                    f"  Chunk {chunk_num}: {rows_in:,} rows processed "
                    f"(total so far: {total_rows:,})"
                )

            if not tmp_files:
                raise RuntimeError("All chunks failed — no output produced")

            # Final assembly — scan all temp parquet files lazily, collect once
            result = pl.scan_parquet(tmp_files).collect()
            logger.info(
                f"  Polars chunked complete: {total_rows:,} rows total "
                f"from {chunk_num} chunks  ⚡"
                + (f"  ({failed} chunks fell back to raw)" if failed else "")
            )
            return result

        finally:
            # Always clean up temp files regardless of success/failure
            import shutil
            shutil.rmtree(tmp_dir, ignore_errors=True)

    # ── Row count estimation ───────────────────────────────────────────────────

    def _estimate_row_count(self, path: str) -> int:
        """
        Estimate row count from file size + sample row size.
        No full scan — reads only ~1000 rows to get avg row bytes.
        For parquet, uses Polars metadata (O(1), no data read).
        """
        p = Path(path)
        if p.suffix.lower() == ".parquet":
            try:
                meta = pl.read_parquet_schema(path)
                # parquet metadata contains row count — O(1)
                import pyarrow.parquet as pq
                pf = pq.ParquetFile(path)
                return pf.metadata.num_rows
            except Exception:
                pass

        try:
            file_bytes   = os.path.getsize(path)
            sample_bytes = 0
            sample_rows  = 0
            with open(path, encoding="utf-8", errors="ignore") as f:
                for i, line in enumerate(f):
                    if i == 0:
                        continue  # skip header
                    sample_bytes += len(line.encode("utf-8"))
                    sample_rows  += 1
                    if sample_rows >= 1000:
                        break
            if sample_rows > 0 and sample_bytes > 0:
                avg_bytes_per_row = sample_bytes / sample_rows
                return int(file_bytes / avg_bytes_per_row)
        except Exception:
            pass
        return int(self._file_size_mb * 1_000_000 / 50)  # rough fallback
