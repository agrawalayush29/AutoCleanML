"""
csv_to_parquet.py  —  AutoCleanML v4
=====================================
One-time CSV → Parquet converter.

WHY PARQUET?
  On a 227M-row dataset:
    • CSV scan_csv:     ~45-90 s cold read
    • Parquet scan:     ~3-8  s (columnar, compressed, typed schema)
    • Speed-up:         10-30× depending on schema width

USAGE (standalone):
    from src.profiler.csv_to_parquet import CsvToParquetConverter
    converter = CsvToParquetConverter()
    parquet_path = converter.convert("data/big.csv")
    # → "data/big.parquet"

USAGE (via run.py):
    python run.py --input data/big.csv --convert-to-parquet --no-ui
    # Next run:
    python run.py --input data/big.csv --no-ui
    # ↑ automatically detects data/big.parquet and skips conversion

STREAMING STRATEGY:
  Uses pl.scan_csv(...).sink_parquet() which never loads the full file
  into RAM — Polars streams row-batches directly from disk to parquet.
  O(1) memory regardless of file size.
"""
from __future__ import annotations

import os
import csv as _csv
import time
from pathlib import Path

import polars as pl

from src.core.logger import logger

NULL_VALUES = ["", "NA", "N/A", "null", "NULL", "None", "nan", "NaN", "?"]


class CsvToParquetConverter:
    """
    Converts a CSV file to Parquet using Polars streaming.
    The parquet file is written next to the CSV unless `out_path` is given.

    Parameters
    ----------
    compression : str
        Parquet compression codec.  "snappy" is the sweet spot:
        fast decode, good ratio.  Use "lz4" for Max speed, "zstd" for
        best compression on cold-storage.
    row_group_size : int
        Rows per parquet row-group.  Larger = better sequential scans;
        smaller = better random-access.  512_000 is a good default for
        analytical workloads.
    """

    def __init__(
        self,
        compression: str = "snappy",
        row_group_size: int = 512_000,
    ):
        self.compression    = compression
        self.row_group_size = row_group_size

    # ------------------------------------------------------------------ #

    def convert(
        self,
        csv_path: str,
        out_path: str | None = None,
        force: bool = False,
    ) -> str:
        """
        Convert *csv_path* to Parquet.

        Parameters
        ----------
        csv_path  : path to the source CSV file
        out_path  : destination parquet path (default: same dir, .parquet ext)
        force     : re-convert even if the parquet file already exists

        Returns
        -------
        str — absolute path of the resulting parquet file
        """
        csv_path = str(Path(csv_path).resolve())
        parquet_path = self._default_parquet_path(csv_path, out_path)

        # ── Cache hit ────────────────────────────────────────────────
        if not force and Path(parquet_path).exists():
            csv_mb  = _file_mb(csv_path)
            pq_mb   = _file_mb(parquet_path)
            ratio   = csv_mb / max(pq_mb, 0.001)
            logger.info(
                f"  [Parquet Cache] Found existing: {parquet_path}  "
                f"({pq_mb:.1f} MB  ←  {csv_mb:.1f} MB CSV, {ratio:.1f}× smaller)"
            )
            return parquet_path

        # ── Detect CSV properties ────────────────────────────────────
        delimiter = self._detect_delimiter(csv_path)
        csv_mb    = _file_mb(csv_path)

        logger.info("=" * 60)
        logger.info("  [CsvToParquet] Starting conversion")
        logger.info(f"  Source : {csv_path}  ({csv_mb:.1f} MB)")
        logger.info(f"  Target : {parquet_path}")
        logger.info(f"  Codec  : {self.compression} | Row-group: {self.row_group_size:,}")
        logger.info("=" * 60)

        t0 = time.time()

        # ── Polars streaming scan → sink ─────────────────────────────
        # scan_csv is O(1) (lazy). sink_parquet streams in batches.
        # Peak RAM ≈ one row-group × row width — never the full file.
        try:
            lf = pl.scan_csv(
                csv_path,
                separator=delimiter,
                infer_schema_length=2_000,   # was 10_000 — 2k rows is plenty
                null_values=NULL_VALUES,
                try_parse_dates=False,
                ignore_errors=True,
                truncate_ragged_lines=True,
            )
            lf.sink_parquet(
                parquet_path,
                compression=self.compression,
                row_group_size=self.row_group_size,
                statistics=True,       # enables predicate pushdown later
                maintain_order=False,  # allow Polars to parallelise writes
            )
        except Exception as exc:
            logger.error(f"  [CsvToParquet] sink_parquet failed: {exc}")
            logger.info("  Retrying with collect() + write_parquet() (fallback)...")
            self._fallback_convert(csv_path, parquet_path, delimiter)

        elapsed = time.time() - t0
        pq_mb   = _file_mb(parquet_path)
        ratio   = csv_mb / max(pq_mb, 0.001)

        logger.info(
            f"  [CsvToParquet] Done in {elapsed:.1f}s  |  "
            f"{csv_mb:.1f} MB CSV → {pq_mb:.1f} MB Parquet  ({ratio:.1f}× smaller)"
        )
        logger.info(f"  [CsvToParquet] Estimated read speedup: ~{self._speedup(ratio)}×")

        return parquet_path

    # ------------------------------------------------------------------ #

    def _fallback_convert(
        self, csv_path: str, parquet_path: str, delimiter: str
    ):
        """
        Chunk-based fallback when sink_parquet fails (e.g., older Polars).
        Reads CHUNK_SIZE rows at a time and appends to a single parquet file.
        """
        import pyarrow         as pa
        import pyarrow.parquet as pq

        CHUNK = 250_000
        writer = None
        offset = 0
        chunk_num = 0

        lf = pl.scan_csv(
            csv_path,
            separator=delimiter,
            infer_schema_length=1_000,   # minimal; fallback path, save RAM
            null_values=NULL_VALUES,
            ignore_errors=True,
        )

        while True:
            chunk_num += 1
            df_chunk = lf.slice(offset, CHUNK).collect()
            if len(df_chunk) == 0:
                break

            arrow_table = df_chunk.to_arrow()
            if writer is None:
                writer = pq.ParquetWriter(
                    parquet_path,
                    arrow_table.schema,
                    compression=self.compression,
                )
            writer.write_table(arrow_table, row_group_size=self.row_group_size)
            logger.info(
                f"  [Fallback] Chunk {chunk_num}: {len(df_chunk):,} rows "
                f"(offset {offset:,})"
            )

            if len(df_chunk) < CHUNK:
                break
            offset += CHUNK

        if writer:
            writer.close()

    # ------------------------------------------------------------------ #

    @staticmethod
    def _default_parquet_path(csv_path: str, out_path: str | None) -> str:
        if out_path:
            return str(Path(out_path).resolve())
        p = Path(csv_path)
        return str(p.parent / (p.stem + ".parquet"))

    @staticmethod
    def _detect_delimiter(path: str) -> str:
        try:
            with open(path, encoding="utf-8", errors="ignore") as f:
                sample = f.read(4096)
            return _csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
        except Exception:
            return ","

    @staticmethod
    def _speedup(compression_ratio: float) -> str:
        # Empirical: parquet is typically compression_ratio × faster to scan
        lo = max(1, int(compression_ratio * 0.8))
        hi = max(lo + 1, int(compression_ratio * 1.5))
        return f"{lo}–{hi}"


# ── convenience helpers ────────────────────────────────────────────────────

def _file_mb(path: str) -> float:
    try:
        return os.path.getsize(path) / (1024 * 1024)
    except OSError:
        return 0.0


def auto_convert_if_needed(csv_path: str, force: bool = False) -> str:
    """
    Check whether a `.parquet` sibling already exists; if yes, return it.
    If no, run CsvToParquetConverter and return the new parquet path.

    This is the function called from run.py when --convert-to-parquet is set.
    """
    p = Path(csv_path)
    parquet_path = p.parent / (p.stem + ".parquet")
    converter = CsvToParquetConverter()
    return converter.convert(str(p), out_path=str(parquet_path), force=force)
