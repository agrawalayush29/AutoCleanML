"""
orchestrator.py - AutoCleanML v4 — native Polars pipeline.

Internal contract: pl.LazyFrame flows through every module.
.collect() called exactly ONCE: when writing cleaned.csv in _save_all_outputs().

Exceptions (unavoidable numpy/pandas):
  - profiler modules: collect the profile sample once to compute stats → return dicts
  - semantic modules: receive pl.DataFrame sample (already collected for profiling)
  - KNN/IsoForest: collect only the numeric columns they need as numpy arrays
  - TargetEncoder: collect only two Series (feature + target)
  - scipy: receives np.ndarray via series.to_numpy() (zero-copy)
  - visualizer: receives pl.DataFrame after the final collect()
  - sklearn train_test_split: receives pl.DataFrame after final collect()
"""
import json
import time
import polars as pl
from pathlib import Path
from datetime import datetime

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
        self.config      = config
        self.output_dir  = Path(output_dir)
        self.interactive = interactive

        self.operation_log: list        = []
        self.lf_original:   pl.LazyFrame | None = None   # stays lazy
        self.lf_cleaned:    pl.LazyFrame | None = None   # stays lazy
        self.df_original:   pl.DataFrame | None = None   # profile sample only
        self.df_cleaned:    pl.DataFrame | None = None   # materialised after collect
        self.column_meta:   dict        = {}
        self.profile:       dict        = {}
        self.quality_report:dict        = {}
        self.target_col:    str | None  = None
        self.ml_task:       str         = "auto"
        self.lineage        = LineageTracker()

        # ── MODULE 1: Profiler ────────────────────────────────────────
        self.loader           = DataLoader(config)
        self.stat_profiler    = StatisticalProfiler(config)
        self.dist_analyzer    = DistributionAnalyzer(config)
        self.corr_analyzer    = CorrelationAnalyzer(config)

        # ── MODULE 2: Semantic ────────────────────────────────────────
        self.pattern_detector    = PatternDetector(config)
        self.type_inferencer     = TypeInferencer(config)
        self.relationship_detector = RelationshipDetector(config)
        self.llm_enhancer        = LLMEnhancer(config)

        # ── MODULE 3: Intelligence ────────────────────────────────────
        self.knowledge_base     = KnowledgeBase(config)
        self.constraint_learner = ConstraintLearner(config, self.knowledge_base)
        self.confidence_scorer  = ConfidenceScorer(config)
        self.strategy_selector  = StrategySelector(config, self.knowledge_base,
                                                    self.confidence_scorer)

        # ── MODULE 4: Transformation ──────────────────────────────────
        self.type_converter    = TypeConverter(config)
        self.missing_handler   = MissingHandler(config, self.strategy_selector)
        self.outlier_processor = OutlierProcessor(config, self.strategy_selector)
        self.dup_resolver      = DuplicateResolver(config)
        self.feature_engineer  = FeatureEngineer(config)
        self.encoder           = Encoder(config)

        # ── MODULE 5: Validation ──────────────────────────────────────
        self.quality_checker = QualityChecker(config)
        self.stat_validator  = StatisticalValidator(config)
        self.integrity_checker = IntegrityChecker(config)

        # ── MODULE 6: Feedback ────────────────────────────────────────
        self.feedback_collector = FeedbackCollector(config, output_dir)
        self.knowledge_updater  = KnowledgeUpdater(config, self.knowledge_base)

        # ── MODULE 7: Reporting ───────────────────────────────────────
        self.reporter          = ReportGenerator(config, output_dir)
        self.visualizer        = Visualizer(config, output_dir)
        self.pipeline_exporter = PipelineExporter(config, output_dir)

    # ─────────────────────────────────────────────────────────────────────────
    # Main pipeline
    # ─────────────────────────────────────────────────────────────────────────

    def run(self, input_path: str, ml_task: str = "auto",
            target_col: str = None, domain: str = None) -> dict:
        self.ml_task = ml_task
        start = time.time()

        logger.info("=" * 60)
        logger.info("  AutoCleanML v4 — native Polars pipeline")
        logger.info("=" * 60)

        # ── MODULE 1: DATA PROFILER ───────────────────────────────────
        logger.info("[1/7] DATA PROFILER")

        # load() returns a LazyFrame. No data in RAM yet.
        self.lf_original = self.loader.load(input_path)

        # For profiling: use the pre-collected sample (large files) or
        # collect the full LazyFrame (small files).
        profile_data = (
            self.loader._profile_sample      # pl.DataFrame, already collected
            if self.loader.is_large_file
            else self.lf_original             # pl.LazyFrame, profilers collect internally
        )

        stats         = self.stat_profiler.profile(profile_data)
        distributions = self.dist_analyzer.analyze(profile_data)
        correlations  = self.corr_analyzer.analyze(profile_data)

        self.profile = {
            "stats": stats,
            "distributions": distributions,
            "correlations": correlations,
        }

        # Expose a pl.DataFrame sample for semantic modules (they need actual values)
        if self.loader.is_large_file:
            self.df_original = self.loader._profile_sample
        else:
            self.df_original = self.lf_original.collect()

        schema = self.lf_original.schema
        logger.info(f"  Schema: {len(schema)} cols | Sample: {len(self.df_original):,} rows")
        self.lineage.record_original(list(schema.keys()), self.df_original.shape)

        # Convert sample to pandas ONCE and cache — reused by all legacy modules
        # (semantic, report_generator, visualizer). Never called again after this.
        self._df_original_pd = self.df_original.to_pandas()

        # ── MODULE 2: SEMANTIC ANALYZER ───────────────────────────────
        logger.info("[2/7] SEMANTIC ANALYZER")

        df_sample_pd = self._df_original_pd  # cached — no repeated conversion
        patterns      = self.pattern_detector.detect(df_sample_pd)
        self.column_meta = self.type_inferencer.infer(df_sample_pd, stats, patterns, domain)
        relationships = self.relationship_detector.detect(df_sample_pd, self.column_meta)

        # Inject unique_count from profile stats into column_meta (used by encoder)
        for col, meta in self.column_meta.items():
            if "unique_count" not in meta:
                meta["unique_count"] = stats.get(col, {}).get("unique_count", 999)

        if self.config.get("intelligence", {}).get("use_llm", False):
            self.column_meta = self.llm_enhancer.enhance(
                df_sample_pd, self.column_meta, self.profile
            )

        self._log_column_summary()
        self.target_col = self._identify_target(target_col)

        # ── MODULE 3: INTELLIGENCE ────────────────────────────────────
        logger.info("[3/7] INTELLIGENT DECISION ENGINE")

        self._rule_engine = None
        try:
            from src.intelligence.rule_engine import RuleEngine
            self._rule_engine = RuleEngine(self.config)
            n = len(self._rule_engine.rules)
            logger.info(f"  Hard rules: {n} loaded" if n else "  Hard rules: none")
        except Exception:
            pass

        constraints = self.constraint_learner.learn(df_sample_pd, self.column_meta, self.profile)
        strategies  = self.strategy_selector.select_all(
            df_sample_pd, self.column_meta, constraints, self.profile
        )
        logger.info(f"  Constraints: {len(constraints)} | Strategies: {len(strategies)}")

        # ── MODULE 4: TRANSFORMATION — all lazy ───────────────────────
        logger.info("[4/7] TRANSFORMATION ENGINE  (lazy — no collect yet)")

        lf = self.lf_original

        lf, ops = self.type_converter.convert(lf, self.column_meta)
        self.operation_log.extend(ops)

        lf, ops = self.dup_resolver.resolve(lf, self.column_meta)
        self.operation_log.extend(ops)

        lf, ops = self.missing_handler.handle(lf, self.column_meta, strategies, self.profile)
        self.operation_log.extend(ops)

        lf, ops = self.outlier_processor.process(lf, self.column_meta, strategies,
                                                  constraints, self.profile)
        self.operation_log.extend(ops)

        lf, ops = self.feature_engineer.engineer(lf, self.column_meta, self.target_col)
        self.operation_log.extend(ops)

        lf, ops = self.encoder.encode(lf, self.column_meta, self.target_col)
        self.operation_log.extend(ops)

        # Hard rules (applied on a collected slice if needed)
        if self._rule_engine and self._rule_engine.has_rules():
            # Rule engine uses pandas — collect, apply, re-wrap
            df_tmp = lf.collect().to_pandas()
            df_tmp, rule_violations = self._rule_engine.enforce(df_tmp)
            lf = pl.from_pandas(df_tmp).lazy()
            for v in rule_violations:
                self.operation_log.append({
                    "operation": "HardRule", "column": v["column"],
                    "action": f"Rule violation fixed: {v['rule']}",
                    "details": f"severity={v['severity']}",
                    "method": "rule_engine", "rows_affected": v["violations"],
                })

        self.lf_cleaned = lf

        logger.info(
            f"  Transformation plan built — {len(self.operation_log)} operations queued"
        )
        logger.info("  Data still lazy — nothing materialised yet")

        # ── MODULE 5: VALIDATION ─────────────────────────────────────
        # This is where the first (and only) full collect() happens.
        logger.info("[5/7] VALIDATION & QUALITY  (first collect here)")

        self.df_cleaned = self.lf_cleaned.collect()   # ← THE ONE collect()
        logger.info(
            f"  Collected: {len(self.df_cleaned):,} rows × "
            f"{len(self.df_cleaned.columns)} cols"
        )
        logger.info(
            f"  Shape: {self.df_original.shape} → {self.df_cleaned.shape}"
        )

        # Record lineage
        for op in self.operation_log:
            self.lineage.record_from_op_log(op)

        quality    = self.quality_checker.check(self.df_original, self.df_cleaned,
                                                self.operation_log)
        stat_tests = self.stat_validator.validate(self.df_original, self.df_cleaned,
                                                   self.column_meta)
        integrity  = self.integrity_checker.check(self.df_cleaned, self.column_meta,
                                                   constraints)
        self.quality_report = {
            "quality": quality,
            "statistical_tests": stat_tests,
            "integrity": integrity,
        }
        self._log_quality(quality)

        # ── MODULE 6: FEEDBACK ────────────────────────────────────────
        logger.info("[6/7] FEEDBACK & LEARNING")
        if self.interactive:
            feedback = self.feedback_collector.collect(self.operation_log)
            self.knowledge_updater.update(feedback)
        else:
            logger.info("  Skipping interactive feedback (non-interactive mode)")

        # ── MODULE 7: REPORTING ───────────────────────────────────────
        logger.info("[7/7] REPORTING & EXPORT")
        self._save_all_outputs()

        elapsed = time.time() - start
        logger.info(f"\n[v4] Done in {elapsed:.1f}s — outputs → {self.output_dir}")

        return {
            "shape_before":  self.df_original.shape,
            "shape_after":   self.df_cleaned.shape,
            "operations":    len(self.operation_log),
            "quality_score": quality.get("overall_score", 0),
            "output_dir":    str(self.output_dir),
        }

    # ─────────────────────────────────────────────────────────────────────────
    # Helpers
    # ─────────────────────────────────────────────────────────────────────────

    def _log_column_summary(self):
        logger.info(f"  {'Column':<30} {'Semantic Type':<22} {'Null%':<8} {'Unique'}")
        logger.info(f"  {'-'*28} {'-'*20} {'-'*6} {'-'*8}")
        for col, meta in self.column_meta.items():
            null_pct = f"{meta.get('null_pct', 0):.1f}%"
            unique   = str(meta.get("unique_count", "-"))
            logger.info(
                f"  {col:<30} {meta.get('semantic_type','?'):<22} {null_pct:<8} {unique}"
            )

    def _identify_target(self, user_provided: str) -> str:
        if user_provided:
            logger.info(f"  Target: {user_provided} (user-provided)")
            return user_provided
        candidates = self.type_inferencer.suggest_target(
            self._df_original_pd, self.column_meta, self.ml_task
        )
        if not candidates:
            logger.info("  No target column identified")
            return None
        logger.info(f"  Target candidates: {candidates[:3]}")
        if self.interactive:
            print(f"\n  Suggested target: '{candidates[0]}'")
            ans = input("  Confirm? [Y/n/other]: ").strip()
            if ans.lower() in ("", "y", "yes"):  return candidates[0]
            if ans.lower() in ("n", "no"):        return None
            return ans
        logger.info(f"  Auto-selected target: {candidates[0]}")
        return candidates[0]

    def _log_quality(self, quality: dict):
        logger.info(f"  Quality Score: {quality.get('overall_score', 0):.1f}/100")
        for dim, score in quality.get("dimensions", {}).items():
            bar = "█" * int(score / 10) + "░" * (10 - int(score / 10))
            logger.info(f"    {dim:<16} [{bar}] {score:.0f}")

    def _save_all_outputs(self):
        cleaned_dir = self.output_dir / "cleaned_data"
        reports_dir = self.output_dir / "reports"
        viz_dir     = self.output_dir / "visualizations"
        pipe_dir    = self.output_dir / "pipelines"
        for d in [cleaned_dir, reports_dir, viz_dir, pipe_dir]:
            d.mkdir(parents=True, exist_ok=True)

        # 1. Cleaned CSV — write from pl.DataFrame (already collected)
        out_csv = cleaned_dir / "cleaned.csv"
        self.df_cleaned.write_csv(out_csv)   # Polars write_csv, no pandas
        logger.info(f"  [OK] Cleaned CSV: {out_csv}")

        # 2. Train/test split (skip for very large files)
        if self.loader.is_large_file:
            logger.info("  [Chunked] Skipping in-memory train/test split (file too large)")
        elif self.target_col and self.target_col in self.df_cleaned.columns:
            ratio = self.config.get("output", {}).get("train_test_split", 0.8)
            try:
                # Polars native train/test split
                n      = len(self.df_cleaned)
                n_train = int(n * ratio)
                shuffled = self.df_cleaned.sample(n=n, shuffle=True, seed=42)
                train   = shuffled[:n_train]
                test    = shuffled[n_train:]
                train.write_csv(cleaned_dir / "train.csv")
                test.write_csv(cleaned_dir  / "test.csv")
                logger.info(f"  [OK] Train: {len(train):,} | Test: {len(test):,} rows")
            except Exception as e:
                logger.warning(f"  Train/test split failed: {e}")

        # 3. Text report (uses pandas compat layer in report_generator)
        self._df_cleaned_pd = self.df_cleaned.to_pandas()  # ONE conversion for reporting/viz
        rpt = reports_dir / "operations_log.txt"
        self.reporter.generate(
            self._df_original_pd, self._df_cleaned_pd,
            self.operation_log, self.column_meta, self.quality_report, rpt
        )
        logger.info(f"  [OK] Report: {rpt}")

        # 4. Visualizations (matplotlib requires pandas/numpy)
        self.visualizer.generate_all(
            self._df_original_pd, self._df_cleaned_pd,
            self.column_meta, viz_dir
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

        # 7. Lineage graph
        lineage_path = reports_dir / "lineage.json"
        self.lineage.save(lineage_path)
        logger.info(f"  [OK] Lineage: {lineage_path}")
        logger.info("\n" + self.lineage.to_ascii())
