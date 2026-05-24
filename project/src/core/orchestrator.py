"""
orchestrator.py  —  AutoCleanML v4  (Polars-native, CSV output)

MEMORY CONTRACT
===============
Large files (>= 400 MB on disk):
  • lf_original   = pl.LazyFrame — full file, NEVER .collect()ed
  • df_original   = 50 000-row profile sample (pl.DataFrame, ~14 MB RAM)
  • All transformation modules receive df_sample=df_original so they
    build encoding maps / fit models on the sample, not the full file.
  • Module 5: Polars scan_parquet/scan_csv + lazy slice loop streams
    the raw file through per-chunk transforms and writes directly to
    output CSV.  At most ~500 k rows exist in RAM at a time.
  • df_cleaned    = df_original  (sample reused for validation/reporting)
  • NOTHING except the 50 k sample is ever fully in RAM.

Small files (< 400 MB):
  • df_original   = full dataset (collected once after profiling)
  • lf_cleaned    = lazy plan collected once at Module 5
  • df_cleaned    = collected result

Output format: CSV — universally readable by any tool.
No pandas dependency in this module.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import polars as pl

from src.core.logger import logger
from src.profiler.data_loader import DataLoader
from src.profiler.statistical_profiler import StatisticalProfiler
from src.profiler.distribution_analyzer import DistributionAnalyzer
from src.profiler.correlation_analyzer import CorrelationAnalyzer
from src.semantic.pattern_detector import PatternDetector
from src.semantic.type_inferencer import TypeInferencer
from src.semantic.relationship_detector import RelationshipDetector
from src.semantic.llm_enhancer import LLMEnhancer
from src.intelligence.constraint_learner import ConstraintLearner
from src.intelligence.strategy_selector import StrategySelector
from src.intelligence.confidence_scorer import ConfidenceScorer
from src.intelligence.knowledge_base import KnowledgeBase
from src.intelligence.lineage_tracker import LineageTracker
from src.transformation.missing_handler import MissingHandler
from src.transformation.outlier_processor import OutlierProcessor
from src.transformation.duplicate_resolver import DuplicateResolver
from src.transformation.type_converter import TypeConverter
from src.transformation.feature_engineer import FeatureEngineer
from src.transformation.encoder import Encoder
from src.validation.quality_checker import QualityChecker
from src.validation.statistical_validator import StatisticalValidator
from src.validation.integrity_checker import IntegrityChecker
from src.feedback.feedback_collector import FeedbackCollector
from src.feedback.knowledge_updater import KnowledgeUpdater
from src.reporting.report_generator import ReportGenerator
from src.reporting.visualizer import Visualizer
from src.reporting.pipeline_exporter import PipelineExporter


class Orchestrator:
    def __init__(self, config: dict, output_dir: Path, interactive: bool = True):
        self.config       = config
        self.output_dir   = Path(output_dir)
        self.interactive  = interactive

        self.operation_log: list          = []
        self.lf_original:   pl.LazyFrame | None = None
        self.lf_cleaned:    pl.LazyFrame | None = None
        # df_original = 50k sample (large) OR full dataset (small)
        self.df_original:   pl.DataFrame | None = None
        # df_cleaned  = 50k sample (large, reused) OR full cleaned (small)
        self.df_cleaned:    pl.DataFrame | None = None
        self.column_meta:   dict          = {}
        self.profile:       dict          = {}
        self.quality_report:dict          = {}
        self.target_col:    str | None    = None
        self.ml_task:       str           = "auto"
        self.lineage        = LineageTracker()
        self._large_file_done             = False

        # ── Profiler ──────────────────────────────────────────────────
        self.loader        = DataLoader(config)
        self.stat_profiler = StatisticalProfiler(config)
        self.dist_analyzer = DistributionAnalyzer(config)
        self.corr_analyzer = CorrelationAnalyzer(config)

        # ── Semantic ──────────────────────────────────────────────────
        self.pattern_detector      = PatternDetector(config)
        self.type_inferencer       = TypeInferencer(config)
        self.relationship_detector = RelationshipDetector(config)
        self.llm_enhancer          = LLMEnhancer(config)

        # ── Intelligence ──────────────────────────────────────────────
        self.knowledge_base     = KnowledgeBase(config)
        self.constraint_learner = ConstraintLearner(config, self.knowledge_base)
        self.confidence_scorer  = ConfidenceScorer(config)
        self.strategy_selector  = StrategySelector(
            config, self.knowledge_base, self.confidence_scorer
        )

        # ── Transformation ────────────────────────────────────────────
        self.type_converter    = TypeConverter(config)
        self.missing_handler   = MissingHandler(config, self.strategy_selector)
        self.outlier_processor = OutlierProcessor(config, self.strategy_selector)
        self.dup_resolver      = DuplicateResolver(config)
        self.feature_engineer  = FeatureEngineer(config)
        self.encoder           = Encoder(config)

        # ── Validation ────────────────────────────────────────────────
        self.quality_checker   = QualityChecker(config)
        self.stat_validator    = StatisticalValidator(config)
        self.integrity_checker = IntegrityChecker(config)

        # ── Feedback ──────────────────────────────────────────────────
        self.feedback_collector = FeedbackCollector(config, output_dir)
        self.knowledge_updater  = KnowledgeUpdater(config, self.knowledge_base)

        # ── Reporting ─────────────────────────────────────────────────
        self.reporter          = ReportGenerator(config, output_dir)
        self.visualizer        = Visualizer(config, output_dir)
        self.pipeline_exporter = PipelineExporter(config, output_dir)

    # ─────────────────────────────────────────────────────────────────────────
    def run(self, input_path: str, ml_task: str = "auto",
            target_col: str | None = None, domain: str | None = None) -> dict:

        self.ml_task = ml_task
        t0 = time.time()

        logger.info("=" * 60)
        logger.info("  AutoCleanML v4 — native Polars pipeline")
        logger.info("=" * 60)

        # ── 1 / 7  DATA PROFILER ─────────────────────────────────────
        logger.info("[1/7] DATA PROFILER")

        self.lf_original = self.loader.load(input_path)

        # Pass the profile sample (large) or the LazyFrame (small) to profilers.
        # Profilers accept pl.DataFrame | pl.LazyFrame — they never collect
        # more than what they receive.
        profile_input = (
            self.loader._profile_sample   # pl.DataFrame, 50 k rows
            if self.loader.is_large_file
            else self.lf_original         # pl.LazyFrame — profiler collects it (small)
        )

        stats         = self.stat_profiler.profile(profile_input)
        distributions = self.dist_analyzer.analyze(profile_input)
        correlations  = self.corr_analyzer.analyze(profile_input)

        self.profile = {
            "stats": stats,
            "distributions": distributions,
            "correlations": correlations,
        }

        # Assign df_original — the ONLY full pl.DataFrame in RAM for large files
        if self.loader.is_large_file:
            self.df_original = self.loader._profile_sample   # 50 k rows
            # Release from the loader; orchestrator owns it now
            self.loader._profile_sample = None
        else:
            self.df_original = self.lf_original.collect()    # small: safe

        schema = self.lf_original.collect_schema()
        logger.info(f"  Schema: {len(schema)} cols | Sample: {len(self.df_original):,} rows")
        self.lineage.record_original(list(schema.keys()), self.df_original.shape)

        # pandas view of the sample — used by semantic/intelligence modules only
        # (semantic/intelligence modules still use pandas internally; only this
        #  conversion is needed — core pipeline modules are 100% Polars)
        _sample_pd = self.df_original.to_arrow().to_pandas()

        # ── 2 / 7  SEMANTIC ANALYZER ─────────────────────────────────
        logger.info("[2/7] SEMANTIC ANALYZER")

        patterns         = self.pattern_detector.detect(_sample_pd)
        self.column_meta = self.type_inferencer.infer(_sample_pd, stats, patterns, domain)
        self.relationship_detector.detect(_sample_pd, self.column_meta)

        # Inject unique_count from profile stats
        for col, meta in self.column_meta.items():
            if "unique_count" not in meta:
                meta["unique_count"] = stats.get(col, {}).get("unique_count", 999)

        if self.config.get("intelligence", {}).get("use_llm", False):
            self.column_meta = self.llm_enhancer.enhance(
                _sample_pd, self.column_meta, self.profile
            )

        self._log_column_summary()
        self.target_col = self._identify_target(target_col, _sample_pd)

        # ── 3 / 7  INTELLIGENCE ──────────────────────────────────────
        logger.info("[3/7] INTELLIGENT DECISION ENGINE")

        self._rule_engine = None
        try:
            from src.intelligence.rule_engine import RuleEngine
            self._rule_engine = RuleEngine(self.config)
            n = len(self._rule_engine.rules)
            logger.info(f"  Hard rules: {n} loaded" if n else "  Hard rules: none")
        except Exception:
            pass

        constraints = self.constraint_learner.learn(_sample_pd, self.column_meta, self.profile)
        strategies  = self.strategy_selector.select_all(
            _sample_pd, self.column_meta, constraints, self.profile
        )
        logger.info(f"  Constraints: {len(constraints)} | Strategies: {len(strategies)}")

        # Free the pandas copy — it is not needed past this point.
        # The lazy transformation chain and all downstream modules use
        # df_original (pl.DataFrame sample) or lf (pl.LazyFrame).
        del _sample_pd

        # ── 4 / 7  TRANSFORMATION — lazy, zero collect ────────────────
        logger.info("[4/7] TRANSFORMATION ENGINE  (lazy — no collect yet)")

        lf = self.lf_original

        # df_sample passed to every module: they use it instead of collecting lf
        _df_sample = self.df_original if self.loader.is_large_file else None

        lf, ops = self.type_converter.convert(lf, self.column_meta)
        self.operation_log.extend(ops)

        lf, ops = self.dup_resolver.resolve(lf, self.column_meta, df_sample=_df_sample)
        self.operation_log.extend(ops)

        lf, ops = self.missing_handler.handle(
            lf, self.column_meta, strategies, self.profile, df_sample=_df_sample
        )
        self.operation_log.extend(ops)

        lf, ops = self.outlier_processor.process(
            lf, self.column_meta, strategies, constraints, self.profile, df_sample=_df_sample
        )
        self.operation_log.extend(ops)

        lf, ops = self.feature_engineer.engineer(lf, self.column_meta, self.target_col)
        self.operation_log.extend(ops)

        lf, ops = self.encoder.encode(
            lf, self.column_meta, self.target_col, df_sample=_df_sample
        )
        self.operation_log.extend(ops)

        # Hard rules — small files only; large files skip (rule engine needs pandas)
        if self._rule_engine and self._rule_engine.has_rules():
            if not self.loader.is_large_file:
                df_tmp = lf.collect().to_pandas()
                df_tmp, rule_violations = self._rule_engine.enforce(df_tmp)
                lf = pl.from_pandas(df_tmp).lazy()
                for v in rule_violations:
                    self.operation_log.append({
                        "operation": "HardRule", "column": v["column"],
                        "action": f"Rule: {v['rule']}",
                        "details": f"severity={v['severity']}",
                        "method": "rule_engine",
                        "rows_affected": v.get("violations", 0),
                    })
            else:
                logger.info("  [RuleEngine] Skipped for large file (needs pandas collect)")

        self.lf_cleaned = lf
        logger.info(
            f"  Plan built — {len(self.operation_log)} operations queued (still lazy)"
        )

        # ── 5 / 7  WRITE OUTPUT & VALIDATE ───────────────────────────
        logger.info("[5/7] VALIDATION & OUTPUT")

        if self.loader.is_large_file:
            # Stream raw file → per-chunk transforms → output CSV
            # Peak RAM = one 500 k-row chunk ≈ 200 MB
            self._stream_write_large(stats)
            # df_cleaned = sample (for validation metrics only)
            self.df_cleaned = self.df_original
        else:
            # Small file: safe to collect fully
            self.df_cleaned = self.lf_cleaned.collect()
            self._large_file_done = False
            logger.info(
                f"  Collected: {len(self.df_cleaned):,} rows × "
                f"{len(self.df_cleaned.columns)} cols"
            )


        logger.info(f"  Shape: {self.df_original.shape} → {self.df_cleaned.shape}")

        for op in self.operation_log:
            self.lineage.record_from_op_log(op)

        quality    = self.quality_checker.check(
            self.df_original, self.df_cleaned, self.operation_log
        )
        stat_tests = self.stat_validator.validate(
            self.df_original, self.df_cleaned, self.column_meta
        )
        integrity  = self.integrity_checker.check(
            self.df_cleaned, self.column_meta, constraints
        )
        self.quality_report = {
            "quality": quality,
            "statistical_tests": stat_tests,
            "integrity": integrity,
        }
        self._log_quality(quality)

        # ── 6 / 7  FEEDBACK ──────────────────────────────────────────
        logger.info("[6/7] FEEDBACK & LEARNING")
        if self.interactive:
            feedback = self.feedback_collector.collect(self.operation_log)
            self.knowledge_updater.update(feedback)
        else:
            logger.info("  Non-interactive mode — skipping feedback")

        # ── 7 / 7  REPORTING ─────────────────────────────────────────
        logger.info("[7/7] REPORTING & EXPORT")
        self._save_outputs()

        elapsed = time.time() - t0
        logger.info(f"\n[v4] Done in {elapsed:.1f}s — outputs → {self.output_dir}")

        return {
            "shape_before":  self.df_original.shape,
            "shape_after":   self.df_cleaned.shape,
            "operations":    len(self.operation_log),
            "quality_score": quality.get("overall_score", 0),
            "output_dir":    str(self.output_dir),
        }

    # ─────────────────────────────────────────────────────────────────────────
    # Large-file streaming write
    # ─────────────────────────────────────────────────────────────────────────

    def _stream_write_large(self, stats: dict):
        """
        Stream the original file (CSV or Parquet) through lightweight per-chunk
        transforms and write directly to output Parquet.  Only one chunk is in
        RAM at a time (peak ≈ CHUNK rows × row width).

        Pure Polars — no pandas dependency.

        Strategy:
          1. Open source as LazyFrame (scan_parquet or scan_csv).
          2. Pre-build fill/clip expressions from the profile stats dict
             (no data reads — all bounds already computed during profiling).
          3. Loop: lf.slice(offset, CHUNK).collect() → apply transforms →
             write chunk to parquet via PyArrow ParquetWriter.
          4. Close writer → single multi-row-group parquet file.
        """
        import shutil
        import io

        out_dir = self.output_dir / "cleaned_data"
        out_dir.mkdir(parents=True, exist_ok=True)
        out_csv = out_dir / "cleaned.csv"

        CHUNK   = 500_000
        file_mb = self.loader.chunked_processor._file_size_mb
        src     = str(self.loader.source_path)

        # ── Pre-flight disk space check ───────────────────────────────────────
        # CSV is typically larger than Parquet — estimate ~3× the parquet size
        # For CSV source, use file_mb directly as a rough upper bound.
        est_output_mb = file_mb * 3 if self.loader.source_is_parquet else file_mb * 1.1
        disk          = shutil.disk_usage(str(out_dir))
        free_mb       = disk.free / (1024 * 1024)
        logger.info(
            f"  Disk check: {free_mb:,.0f} MB free on output drive "
            f"| Est. output size: ~{est_output_mb:,.0f} MB"
        )
        if free_mb < est_output_mb * 1.15:  # 15% safety margin
            needed_gb = est_output_mb / 1024
            free_gb   = free_mb / 1024
            raise OSError(
                f"\n\n  *** DISK SPACE WARNING ***\n"
                f"  Not enough free space to write the cleaned CSV output!\n"
                f"  Estimated output: ~{needed_gb:.1f} GB\n"
                f"  Free on drive:     {free_gb:.1f} GB\n"
                f"  Free up at least {needed_gb - free_gb + 5:.0f} GB, or:\n"
                f"  → Use --output-dir D:\\more_space\\outputs to write to a different drive"
            )
        # ─────────────────────────────────────────────────────────────────────

        logger.info(f"  Streaming {file_mb:.0f} MB → {out_csv}")
        logger.info(f"  Chunk size: {CHUNK:,} rows  |  Output: CSV")

        NUMERIC = (
            pl.Int8, pl.Int16, pl.Int32, pl.Int64,
            pl.UInt8, pl.UInt16, pl.UInt32, pl.UInt64,
            pl.Float32, pl.Float64,
        )

        # Open source lazily — O(1)
        if self.loader.source_is_parquet:
            lf_src = pl.scan_parquet(src)
        else:
            from src.profiler.data_loader import NULL_VALUES
            from src.profiler.chunked_processor import INFER_SCHEMA_LEN
            lf_src = pl.scan_csv(
                src,
                infer_schema_length=INFER_SCHEMA_LEN,
                null_values=NULL_VALUES,
                ignore_errors=True,
                truncate_ragged_lines=True,
            )

        # Pre-compute transform expressions from profile stats (zero data reads)
        def _build_fill_clip(schema) -> tuple[list, list]:
            fills, clips = [], []
            for col in schema:
                cs    = stats.get(col, {})
                dtype = schema[col]
                if dtype not in NUMERIC:
                    continue
                med = cs.get("median")
                if med is not None and cs.get("null_count", 0) > 0:
                    fills.append(pl.col(col).fill_null(float(med)).alias(col))
                q1, q3 = cs.get("q1"), cs.get("q3")
                if q1 is not None and q3 is not None:
                    iqr = q3 - q1
                    clips.append(
                        pl.col(col).clip(q1 - 1.5 * iqr, q3 + 1.5 * iqr).alias(col)
                    )
            return fills, clips

        src_schema  = lf_src.collect_schema()
        fill_exprs, clip_exprs = _build_fill_clip(src_schema)

        def _transform(chunk: pl.DataFrame) -> pl.DataFrame:
            lf_c = chunk.lazy()
            if fill_exprs:
                lf_c = lf_c.with_columns(fill_exprs)
            if clip_exprs:
                lf_c = lf_c.with_columns(clip_exprs)
            return lf_c.collect()

        # Streaming write loop — write CSV chunk-by-chunk
        # First chunk writes header; subsequent chunks append without header.
        chunk_num    = 0
        total        = 0
        offset       = 0
        header_written = False

        with open(out_csv, "w", newline="", encoding="utf-8") as csv_fh:
            while True:
                chunk_num += 1
                chunk_pl = lf_src.slice(offset, CHUNK).collect()

                if len(chunk_pl) == 0:
                    break

                rows_in = len(chunk_pl)

                try:
                    chunk_pl = _transform(chunk_pl)
                except Exception as exc:
                    logger.warning(f"  Chunk {chunk_num} transform failed: {exc} — writing raw")

                # write_csv to a string buffer, strip header on subsequent chunks
                csv_bytes = chunk_pl.write_csv()
                if not header_written:
                    csv_fh.write(csv_bytes)
                    header_written = True
                else:
                    # Skip the header line for subsequent chunks
                    newline_pos = csv_bytes.find("\n")
                    if newline_pos != -1:
                        csv_fh.write(csv_bytes[newline_pos + 1:])

                total  += len(chunk_pl)
                offset += rows_in
                logger.info(
                    f"  Chunk {chunk_num}: +{len(chunk_pl):,} rows (total: {total:,})"
                )

                if rows_in < CHUNK:
                    break  # last partial chunk

        logger.info(f"  [OK] Cleaned CSV: {total:,} rows → {out_csv}")
        self._large_file_done = True
        self._out_csv_path    = out_csv
        logger.info(f"  Validation on profile sample ({len(self.df_original):,} rows)")

    # ─────────────────────────────────────────────────────────────────────────
    # Save outputs
    # ─────────────────────────────────────────────────────────────────────────

    def _save_outputs(self, _unused_sample_pd=None):
        cleaned_dir = self.output_dir / "cleaned_data"
        reports_dir = self.output_dir / "reports"
        viz_dir     = self.output_dir / "visualizations"
        pipe_dir    = self.output_dir / "pipelines"
        for d in [cleaned_dir, reports_dir, viz_dir, pipe_dir]:
            d.mkdir(parents=True, exist_ok=True)

        # 1. Cleaned CSV (primary output)
        out_csv = cleaned_dir / "cleaned.csv"
        if self._large_file_done:
            # Already streamed by _stream_write_large
            actual_csv = getattr(self, "_out_csv_path", out_csv)
            logger.info(f"  [OK] Cleaned CSV already streamed: {actual_csv}")
        else:
            self.df_cleaned.write_csv(out_csv)
            logger.info(f"  [OK] Cleaned CSV: {out_csv}")

        # 2. Train/test split (small files only) — written as CSV
        if not self.loader.is_large_file and self.target_col \
                and self.target_col in self.df_cleaned.columns:
            ratio = self.config.get("output", {}).get("train_test_split", 0.8)
            try:
                n        = len(self.df_cleaned)
                n_train  = int(n * ratio)
                shuffled = self.df_cleaned.sample(n=n, shuffle=True, seed=42)
                shuffled[:n_train].write_csv(cleaned_dir / "train.csv")
                shuffled[n_train:].write_csv(cleaned_dir / "test.csv")
                logger.info(f"  [OK] Train/test: {n_train:,} / {n - n_train:,} rows  (CSV)")
            except Exception as exc:
                logger.warning(f"  Train/test split failed: {exc}")
        elif self.loader.is_large_file:
            logger.info("  [Skipped] Train/test split — large file")

        # Pass Polars DataFrames directly — reporter and visualizer
        # accept pl.DataFrame (they use .shape, .columns, .null_count() etc.)
        df_orig_pl    = self.df_original
        df_cleaned_pl = self.df_cleaned

        # 3. Report
        rpt = reports_dir / "operations_log.txt"
        self.reporter.generate(
            df_orig_pl, df_cleaned_pl,
            self.operation_log, self.column_meta, self.quality_report, rpt
        )
        logger.info(f"  [OK] Report: {rpt}")

        # 4. Visualizations
        self.visualizer.generate_all(
            df_orig_pl, df_cleaned_pl, self.column_meta, viz_dir
        )
        logger.info(f"  [OK] Visualizations: {viz_dir}")

        # 5. Pipeline JSON
        pipe = pipe_dir / "pipeline.json"
        self.pipeline_exporter.export(self.operation_log, pipe)
        logger.info(f"  [OK] Pipeline: {pipe}")

        # 6. Column metadata
        meta_path = reports_dir / "column_metadata.json"
        with open(meta_path, "w") as f:
            json.dump(self.column_meta, f, indent=2, default=str)
        logger.info(f"  [OK] Column metadata: {meta_path}")

        # 7. Lineage
        lineage_path = reports_dir / "lineage.json"
        self.lineage.save(lineage_path)
        logger.info(f"  [OK] Lineage: {lineage_path}")
        logger.info("\n" + self.lineage.to_ascii())

    # ─────────────────────────────────────────────────────────────────────────
    # Helpers
    # ─────────────────────────────────────────────────────────────────────────

    def _log_column_summary(self):
        logger.info(
            f"  {'Column':<30} {'Semantic Type':<22} {'Null%':<8} Unique"
        )
        logger.info(f"  {'-'*28} {'-'*20} {'-'*6} {'-'*8}")
        for col, meta in self.column_meta.items():
            null_pct = f"{meta.get('null_pct', 0):.1f}%"
            unique   = str(meta.get("unique_count", "-"))
            logger.info(
                f"  {col:<30} {meta.get('semantic_type', '?'):<22}"
                f" {null_pct:<8} {unique}"
            )

    def _identify_target(self, user_provided: str | None, sample_pd) -> str | None:
        if user_provided:
            logger.info(f"  Target: {user_provided} (user-provided)")
            return user_provided
        candidates = self.type_inferencer.suggest_target(
            sample_pd, self.column_meta, self.ml_task
        )
        if not candidates:
            logger.info("  No target column identified")
            return None
        logger.info(f"  Target candidates: {candidates[:3]}")
        if self.interactive:
            print(f"\n  Suggested target: '{candidates[0]}'")
            ans = input("  Confirm? [Y/n/other]: ").strip()
            if ans.lower() in ("", "y", "yes"):
                return candidates[0]
            if ans.lower() in ("n", "no"):
                return None
            return ans
        logger.info(f"  Auto-selected target: {candidates[0]}")
        return candidates[0]

    def _log_quality(self, quality: dict):
        logger.info(f"  Quality Score: {quality.get('overall_score', 0):.1f}/100")
        for dim, score in quality.get("dimensions", {}).items():
            bar = "█" * int(score / 10) + "░" * (10 - int(score / 10))
            logger.info(f"    {dim:<16} [{bar}] {score:.0f}")
