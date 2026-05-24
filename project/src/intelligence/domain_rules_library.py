"""
domain_rules_library.py — AutoCleanML v4
Loads domain-specific business rule sets and merges them with user custom rules.
"""
from __future__ import annotations

import yaml
from pathlib import Path
from typing import Any

# ── Root paths ──────────────────────────────────────────────────────────────
_HERE = Path(__file__).parent
_RULES_DIR = _HERE.parent.parent / "config" / "business_rules"


# ── Domain catalogue ─────────────────────────────────────────────────────────
DOMAIN_CATALOG: dict[str, dict] = {
    "generic": {
        "display_name": "Generic / Universal",
        "icon": "🌐",
        "description": "Common cross-domain constraints applicable to any dataset.",
        "color": "#3d6080",
        "yaml": "generic.yaml",
    },
    "bfsi": {
        "display_name": "Banking, Financial Services & Insurance",
        "icon": "🏦",
        "description": "RBI/Basel III aligned constraints for banking, lending, insurance and capital markets data.",
        "color": "#0062ff",
        "yaml": "bfsi.yaml",
    },
    "healthcare": {
        "display_name": "Healthcare & Clinical",
        "icon": "🏥",
        "description": "HIPAA-aligned clinical data constraints for patient records, lab results and hospital datasets.",
        "color": "#00cc88",
        "yaml": "healthcare.yaml",
    },
    "retail": {
        "display_name": "Retail & E-commerce",
        "icon": "🛒",
        "description": "Business constraints for retail, e-commerce, inventory, and supply-chain datasets.",
        "color": "#ff6b35",
        "yaml": "retail.yaml",
    },
    "hr": {
        "display_name": "Human Resources",
        "icon": "👥",
        "description": "Labour-law aligned constraints for employee, payroll and workforce datasets.",
        "color": "#9b59b6",
        "yaml": "hr.yaml",
    },
    "telecom": {
        "display_name": "Telecommunications",
        "icon": "📡",
        "description": "Constraints for telecom subscriber, usage, billing and churn datasets.",
        "color": "#e74c3c",
        "yaml": "telecom.yaml",
    },
}


class DomainRulesLibrary:
    """
    Loads and manages domain-specific business rules.

    Usage
    -----
    lib = DomainRulesLibrary()
    rules = lib.load_domain_rules("bfsi")
    merged = lib.merge_rules(rules, custom_rules_list)
    """

    def __init__(self, rules_dir: Path | None = None):
        self._dir = Path(rules_dir) if rules_dir else _RULES_DIR

    # ── Public API ──────────────────────────────────────────────────────────

    def get_available_domains(self) -> list[dict]:
        """Return list of domain info dicts for the UI selector."""
        domains = []
        for key, info in DOMAIN_CATALOG.items():
            yaml_path = self._dir / info["yaml"]
            domains.append({
                "key": key,
                "display_name": info["display_name"],
                "icon": info["icon"],
                "description": info["description"],
                "color": info["color"],
                "available": yaml_path.exists(),
                "rule_count": self._count_rules(yaml_path),
            })
        return domains

    def load_domain_rules(self, domain: str) -> list[dict]:
        """Load the rule list for the given domain key. Returns [] if not found."""
        if not domain or domain.lower() == "none":
            return []

        domain = domain.lower().strip()
        info = DOMAIN_CATALOG.get(domain)
        if not info:
            return []

        yaml_path = self._dir / info["yaml"]
        if not yaml_path.exists():
            return []

        try:
            with open(yaml_path, encoding="utf-8") as f:
                data = yaml.safe_load(f)
            return data.get("rules", []) if isinstance(data, dict) else []
        except Exception:
            return []

    def merge_rules(
        self,
        domain_rules: list[dict],
        custom_rules: list[dict],
    ) -> list[dict]:
        """
        Merge domain rules with user-supplied custom rules.
        Custom rules take priority: if a custom rule has the same
        (column, type) pair as a domain rule, the custom rule wins.
        Custom-only rules are appended after domain rules.
        """
        if not custom_rules:
            return list(domain_rules)

        # Build lookup of custom rules by (column, type) for O(1) override check
        custom_index: dict[tuple, dict] = {}
        for r in custom_rules:
            key = (r.get("column", ""), r.get("type", ""))
            custom_index[key] = r

        merged: list[dict] = []
        seen_custom_keys: set[tuple] = set()

        for rule in domain_rules:
            key = (rule.get("column", ""), rule.get("type", ""))
            if key in custom_index:
                merged.append(custom_index[key])   # override with custom
                seen_custom_keys.add(key)
            else:
                merged.append(rule)

        # Append any custom rules that aren't overriding a domain rule
        for r in custom_rules:
            key = (r.get("column", ""), r.get("type", ""))
            if key not in seen_custom_keys:
                merged.append(r)

        return merged

    def rules_to_yaml(self, rules: list[dict], domain: str = "custom") -> str:
        """Serialise a rule list to YAML string for download."""
        header = (
            f"# AutoCleanML — Active Business Rules\n"
            f"# Domain: {domain}\n"
            f"# Rules: {len(rules)}\n\n"
        )
        return header + yaml.dump({"rules": rules}, default_flow_style=False, allow_unicode=True)

    # ── Internal ────────────────────────────────────────────────────────────

    def _count_rules(self, yaml_path: Path) -> int:
        try:
            with open(yaml_path, encoding="utf-8") as f:
                data = yaml.safe_load(f)
            return len(data.get("rules", [])) if isinstance(data, dict) else 0
        except Exception:
            return 0
