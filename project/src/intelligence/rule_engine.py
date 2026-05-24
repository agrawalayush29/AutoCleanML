"""
rule_engine.py - Hard Logic Engine for AutoCleanML v3.

Immutable rules defined by the user in config/domain_rules.yaml.
These ALWAYS override statistical learning — no exceptions.

Rule types supported:
  - range:      column must be between min and max
  - not_null:   column must never be null
  - positive:   column must be > 0
  - date_order: date column A must be before date column B
  - regex:      column values must match a pattern
  - enum:       column values must be from an allowed set
  - custom:     arbitrary Python expression
"""
import re
import yaml
import pandas as pd
import numpy as np
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional, List, Any
from src.core.logger import logger

RULES_YAML_PATH = Path(__file__).parent.parent.parent / "config" / "domain_rules.yaml"


@dataclass
class Rule:
    column: str
    rule_type: str          # range | not_null | positive | date_order | regex | enum | custom
    severity: str = "error" # error (fix it) | warning (flag only)
    # rule_type-specific params
    min_val: Optional[float] = None
    max_val: Optional[float] = None
    pattern: Optional[str] = None
    allowed_values: List[Any] = field(default_factory=list)
    compare_column: Optional[str] = None   # for date_order
    expression: Optional[str] = None       # for custom rules
    fix_strategy: str = "set_null"         # set_null | clip | drop_row

    def describe(self) -> str:
        if self.rule_type == "range":
            return f"{self.column} ∈ [{self.min_val}, {self.max_val}]"
        if self.rule_type == "positive":
            return f"{self.column} > 0"
        if self.rule_type == "not_null":
            return f"{self.column} must not be null"
        if self.rule_type == "date_order":
            return f"{self.column} < {self.compare_column}"
        if self.rule_type == "regex":
            return f"{self.column} matches /{self.pattern}/"
        if self.rule_type == "enum":
            return f"{self.column} ∈ {self.allowed_values}"
        if self.rule_type == "custom":
            return f"{self.column}: {self.expression}"
        return f"{self.column}: {self.rule_type}"


class RuleEngine:
    """
    Loads and enforces hard business rules that override all statistical logic.

    See config/domain_rules.yaml for full example configuration.
    """

    def __init__(self, config: dict):
        self.config = config
        self.rules: List[Rule] = []
        self._load_rules()

    def _load_rules(self):
        if not RULES_YAML_PATH.exists():
            logger.info("  [RuleEngine] No domain_rules.yaml found — using domain_rules.json only")
            return

        try:
            with open(RULES_YAML_PATH) as f:
                data = yaml.safe_load(f)

            if not data or "rules" not in data:
                return

            for r in data["rules"]:
                rule = Rule(
                    column=r["column"],
                    rule_type=r.get("type", "range"),
                    severity=r.get("severity", "error"),
                    min_val=r.get("min"),
                    max_val=r.get("max"),
                    pattern=r.get("pattern"),
                    allowed_values=r.get("values", []),
                    compare_column=r.get("before"),
                    expression=r.get("expression"),
                    fix_strategy=r.get("fix", "set_null"),
                )
                self.rules.append(rule)

            logger.info(f"  [RuleEngine] Loaded {len(self.rules)} hard rules from domain_rules.yaml")
        except Exception as e:
            logger.warning(f"  [RuleEngine] Failed to load domain_rules.yaml: {e}")

    def add_rule(self, rule: Rule):
        """Programmatically add a rule (e.g. from UI or tests)."""
        self.rules.append(rule)

    @classmethod
    def from_rule_list(cls, config: dict, rules_list: list[dict]) -> "RuleEngine":
        """
        Create a RuleEngine from a plain list of rule dicts
        (as returned by DomainRulesLibrary.merge_rules).
        Skips loading from domain_rules.yaml.
        """
        engine = cls.__new__(cls)
        engine.config = config
        engine.rules = []
        for r in rules_list:
            try:
                rule = Rule(
                    column=r["column"],
                    rule_type=r.get("type", "range"),
                    severity=r.get("severity", "error"),
                    min_val=r.get("min"),
                    max_val=r.get("max"),
                    pattern=r.get("pattern"),
                    allowed_values=r.get("values", []),
                    compare_column=r.get("before"),
                    expression=r.get("expression"),
                    fix_strategy=r.get("fix", "set_null"),
                )
                engine.rules.append(rule)
            except Exception as e:
                logger.warning(f"  [RuleEngine] Skipping bad rule dict: {e}")
        logger.info(f"  [RuleEngine] Loaded {len(engine.rules)} rules from supplied list")
        return engine

    def get_violations_summary(self, violations: list[dict]) -> dict:
        """Return a structured summary of violations for UI display."""
        errors   = [v for v in violations if v.get("severity") == "error"]
        warnings = [v for v in violations if v.get("severity") == "warning"]
        total_cells = sum(v.get("violations", 0) for v in violations)
        return {
            "total_rules_triggered": len(violations),
            "errors": len(errors),
            "warnings": len(warnings),
            "total_violations": total_cells,
            "details": violations,
        }

    def enforce(self, df: pd.DataFrame) -> tuple:
        """
        Apply all rules to the DataFrame.
        Returns (df_fixed, violations_report)
        """
        if not self.rules:
            return df, []

        df = df.copy()
        violations = []

        for rule in self.rules:
            if rule.column not in df.columns:
                logger.warning(f"  [RuleEngine] Column '{rule.column}' not found — skipping rule")
                continue

            viol_mask, description = self._check_rule(df, rule)
            n_violations = int(viol_mask.sum())

            if n_violations == 0:
                continue

            violations.append({
                "rule": rule.describe(),
                "column": rule.column,
                "severity": rule.severity,
                "violations": n_violations,
                "fix_applied": rule.fix_strategy if rule.severity == "error" else "flagged_only",
            })

            pct = n_violations / len(df) * 100
            level = "ERROR" if rule.severity == "error" else "WARN "
            logger.info(f"  [RuleEngine] {level} | {rule.describe()} | "
                        f"{n_violations} violations ({pct:.1f}%)")

            # Apply fix for errors only
            if rule.severity == "error":
                df = self._apply_fix(df, rule, viol_mask)

        return df, violations

    def _check_rule(self, df: pd.DataFrame, rule: Rule):
        """Returns (violation_boolean_mask, description)."""
        col = df[rule.column]

        if rule.rule_type == "range":
            mask = pd.Series(False, index=df.index)
            if rule.min_val is not None:
                mask |= col.notna() & (pd.to_numeric(col, errors="coerce") < rule.min_val)
            if rule.max_val is not None:
                mask |= col.notna() & (pd.to_numeric(col, errors="coerce") > rule.max_val)
            return mask, f"out of range [{rule.min_val}, {rule.max_val}]"

        elif rule.rule_type == "positive":
            numeric = pd.to_numeric(col, errors="coerce")
            mask = col.notna() & (numeric <= 0)
            return mask, "not positive"

        elif rule.rule_type == "not_null":
            return col.isnull(), "is null"

        elif rule.rule_type == "date_order":
            if rule.compare_column not in df.columns:
                return pd.Series(False, index=df.index), "compare column missing"
            try:
                a = pd.to_datetime(col, errors="coerce")
                b = pd.to_datetime(df[rule.compare_column], errors="coerce")
                mask = a.notna() & b.notna() & (a >= b)
                return mask, f"{rule.column} >= {rule.compare_column}"
            except Exception:
                return pd.Series(False, index=df.index), "date parse error"

        elif rule.rule_type == "regex":
            mask = col.notna() & ~col.astype(str).str.match(rule.pattern, na=False)
            return mask, f"doesn't match pattern"

        elif rule.rule_type == "enum":
            allowed = [str(v) for v in rule.allowed_values]
            mask = col.notna() & ~col.astype(str).isin(allowed)
            return mask, f"not in allowed values"

        elif rule.rule_type == "custom":
            try:
                result = df.eval(rule.expression)
                mask = ~result.fillna(True)
                return mask, f"custom rule violated"
            except Exception as e:
                logger.warning(f"  [RuleEngine] Custom rule eval failed: {e}")
                return pd.Series(False, index=df.index), "eval error"

        return pd.Series(False, index=df.index), "unknown rule type"

    def _apply_fix(self, df: pd.DataFrame, rule: Rule, mask: pd.Series) -> pd.DataFrame:
        """Apply the fix strategy to violating rows."""
        if rule.fix_strategy == "set_null":
            df.loc[mask, rule.column] = np.nan

        elif rule.fix_strategy == "clip":
            if rule.rule_type == "range":
                numeric = pd.to_numeric(df[rule.column], errors="coerce")
                df.loc[mask, rule.column] = numeric[mask].clip(
                    lower=rule.min_val, upper=rule.max_val
                )
            elif rule.rule_type == "positive":
                df.loc[mask, rule.column] = np.nan

        elif rule.fix_strategy == "drop_row":
            df = df[~mask].copy()

        return df

    def get_rules_summary(self) -> list:
        return [{"rule": r.describe(), "severity": r.severity,
                 "fix": r.fix_strategy} for r in self.rules]

    def has_rules(self) -> bool:
        return len(self.rules) > 0
