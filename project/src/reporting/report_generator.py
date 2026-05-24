"""
report_generator.py - Generates formatted text operations report
"""
from pathlib import Path
from datetime import datetime
import numpy as np


class ReportGenerator:
    def __init__(self, config: dict, output_dir: Path):
        self.config = config
        self.output_dir = output_dir

    def generate(self, df_before, df_after, operation_log, col_meta,
                 quality_report, report_path: Path):
        lines = []
        SEP = "=" * 72
        THIN = "-" * 72

        lines += [SEP,
                  "  AutoCleanML — OPERATIONS REPORT",
                  f"  Generated : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
                  f"  Input     : {df_before.shape[0]} rows × {df_before.shape[1]} columns",
                  f"  Output    : {df_after.shape[0]} rows × {df_after.shape[1]} columns",
                  SEP]

        # Quality scores
        qr = quality_report.get("quality", {})
        lines += ["", "📈  DATA QUALITY SCORES", THIN]
        lines.append(f"  Overall : {qr.get('overall_score', 0):.1f} / 100")
        for dim, sc in qr.get("dimensions", {}).items():
            bar = "█" * int(sc / 10) + "░" * (10 - int(sc / 10))
            lines.append(f"  {dim:<16} [{bar}] {sc:.1f}")

        # Summary
        summary = qr.get("summary", {})
        lines += ["", "📊  CHANGE SUMMARY", THIN,
                  f"  Rows removed      : {summary.get('rows_removed', 0)}",
                  f"  Columns changed   : {summary.get('cols_changed', 0)}",
                  f"  Total operations  : {summary.get('total_operations', 0)}"]

        # Column analysis
        lines += ["", "🔍  COLUMN SEMANTIC ANALYSIS", THIN,
                  f"  {'Column':<30} {'Type':<22} {'Null%':<8} {'Unique':<8} {'Bounds'}"]
        lines.append(f"  {'-'*28} {'-'*20} {'-'*6} {'-'*6} {'-'*15}")
        for col, meta in col_meta.items():
            bounds = meta.get("domain_bounds")
            bound_str = f"{bounds[0]}-{bounds[1]}" if bounds else "-"
            lines.append(
                f"  {col:<30} {meta.get('semantic_type','?'):<22} "
                f"{meta.get('null_pct',0):.1f}%  {str(meta.get('unique_count','-')):<8} {bound_str}"
            )

        # Statistical tests
        stat_tests = quality_report.get("statistical_tests", {})
        if stat_tests:
            lines += ["", "📉  STATISTICAL VALIDATION (KS Test: distribution preserved?)", THIN]
            for col, res in stat_tests.items():
                preserved = "✓ YES" if res.get("distribution_preserved") else "⚠ NO"
                p = res.get("ks_pvalue", -1)
                lines.append(f"  {col:<30} {preserved}  (p={p:.3f})")

        # Integrity issues
        integrity = quality_report.get("integrity", {})
        issues = integrity.get("integrity_issues", [])
        if issues:
            lines += ["", "⚠️   REMAINING INTEGRITY ISSUES", THIN]
            for issue in issues:
                lines.append(f"  {issue['column']}: {issue['count']} values outside {issue['bounds']}")

        # All operations
        lines += ["", f"⚙️   ALL OPERATIONS ({len(operation_log)})", THIN]
        for i, op in enumerate(operation_log, 1):
            lines.append(
                f"  [{i:02d}] {op['operation']:<26} {str(op['column']):<30} {op['action']}"
            )
            if op.get("method"):
                lines.append(f"       Method: {op['method']}")
            if op.get("rows_affected", 0) > 0:
                lines.append(f"       Rows affected: {op['rows_affected']}")

        lines += ["", SEP, "  END OF REPORT", SEP]

        with open(report_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
