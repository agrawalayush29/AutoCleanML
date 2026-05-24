"""
lineage_tracker.py - Data Lineage Graph for AutoCleanML v4.
NOW WIRED INTO src/core/orchestrator.py.

Records every transformation as a directed acyclic graph:
    original_column → [operation_nodes] → output_column(s)

After a pipeline run you can ask:
    tracker.get_column_history("age")    → full chain of operations
    tracker.to_ascii()                   → terminal-printable tree
    tracker.to_mermaid()                 → paste into mermaid.live
    tracker.save(path)                   → persist as JSON

The tracker is saved to outputs/reports/lineage.json automatically.
"""
import json
from pathlib import Path
from datetime import datetime
from dataclasses import dataclass, field
from typing import List, Optional

from src.core.logger import logger


@dataclass
class LineageNode:
    node_id: str
    column: str
    stage: str          # original | profiled | cleaned | engineered | encoded | dropped
    operation: str      # what happened to get here
    parent_ids: List[str] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)


class LineageTracker:
    """
    Tracks the full transformation history of every column as a graph.
    Integrated into Orchestrator.run() — records each pipeline step automatically.
    """

    def __init__(self):
        self.nodes: List[LineageNode] = []
        self.node_map: dict = {}
        self._counter = 0

    # ── Internal helpers ──────────────────────────────────────────────

    def _new_id(self, column: str, stage: str) -> str:
        self._counter += 1
        safe = column.replace(" ", "_").replace("/", "_").replace("-", "_")
        return f"{safe}__{stage}__{self._counter}"

    def _find_latest(self, column: str) -> Optional[LineageNode]:
        """Most recent node for a given column."""
        matches = [n for n in self.nodes if n.column == column]
        return matches[-1] if matches else None

    # ── Recording API ─────────────────────────────────────────────────

    def record_original(self, columns: list, shape: tuple):
        """Register all columns at load time (stage = 'original')."""
        for col in columns:
            nid = self._new_id(col, "original")
            node = LineageNode(
                node_id=nid, column=col, stage="original",
                operation="loaded_from_csv",
                metadata={"shape": list(shape)}
            )
            self.nodes.append(node)
            self.node_map[nid] = node
        logger.debug(f"  [Lineage] Registered {len(columns)} original columns")

    def record_operation(
        self, column: str, operation: str, stage: str,
        parent_column: Optional[str] = None,
        details: dict = None
    ) -> str:
        """Record a single transformation step. Returns new node_id."""
        ref_col = parent_column or column
        parent = self._find_latest(ref_col)
        parent_ids = [parent.node_id] if parent else []

        nid = self._new_id(column, stage)
        node = LineageNode(
            node_id=nid, column=column, stage=stage,
            operation=operation, parent_ids=parent_ids,
            metadata=details or {}
        )
        self.nodes.append(node)
        self.node_map[nid] = node
        return nid

    def record_from_op_log(self, op: dict):
        """
        Convenience method: create a lineage node directly from an
        operation_log entry dict (as produced by the transformation modules).
        """
        col = str(op.get("column", "ALL"))
        operation = op.get("operation", "unknown")
        action = op.get("action", "")
        method = op.get("method", "")

        # Map operation types to stages
        stage_map = {
            "TypeConversion":        "cleaned",
            "Deduplication":         "cleaned",
            "DropHighMissingCols":   "cleaned",
            "DropHighMissingRows":   "cleaned",
            "Imputation":            "cleaned",
            "OutlierCapping":        "cleaned",
            "DomainViolation":       "cleaned",
            "IsolationForestOutlier":"cleaned",
            "HardRule":              "cleaned",
            "DateFeatureExtraction": "engineered",
            "AggregateFeatures":     "engineered",
            "BinaryEncoding":        "encoded",
            "OneHotEncoding":        "encoded",
            "LabelEncoding":         "encoded",
            "FrequencyEncoding":     "encoded",
            "TargetEncoding":        "encoded",
            "FormatStandardize":     "cleaned",
        }
        stage = stage_map.get(operation, "cleaned")
        self.record_operation(
            column=col, operation=operation, stage=stage,
            details={"action": action, "method": method}
        )

    def record_split(self, source_column: str, output_columns: list, operation: str, stage: str):
        """Record one column splitting into multiple (e.g. date → year, month, day)."""
        parent = self._find_latest(source_column)
        parent_ids = [parent.node_id] if parent else []
        for col in output_columns:
            nid = self._new_id(col, stage)
            node = LineageNode(
                node_id=nid, column=col, stage=stage,
                operation=operation, parent_ids=parent_ids,
                metadata={"source": source_column}
            )
            self.nodes.append(node)
            self.node_map[nid] = node

    def record_drop(self, column: str, reason: str):
        """Record that a column was dropped and why."""
        parent = self._find_latest(column)
        parent_ids = [parent.node_id] if parent else []
        nid = self._new_id(column, "dropped")
        node = LineageNode(
            node_id=nid, column=column, stage="dropped",
            operation=f"dropped: {reason}",
            parent_ids=parent_ids
        )
        self.nodes.append(node)
        self.node_map[nid] = node

    # ── Query API ─────────────────────────────────────────────────────

    def get_column_history(self, column: str) -> list:
        """Return the full transformation chain for a column (oldest → newest)."""
        history = []
        node = self._find_latest(column)
        visited = set()

        while node and node.node_id not in visited:
            history.insert(0, {
                "stage":     node.stage,
                "operation": node.operation,
                "metadata":  node.metadata,
            })
            visited.add(node.node_id)
            node = self.node_map.get(node.parent_ids[0]) if node.parent_ids else None

        return history

    def get_summary(self) -> dict:
        stages = {}
        for node in self.nodes:
            stages[node.stage] = stages.get(node.stage, 0) + 1
        return {
            "total_nodes":       len(self.nodes),
            "stages":            stages,
            "columns_tracked":   len(set(n.column for n in self.nodes)),
            "dropped_columns":   [n.column for n in self.nodes if n.stage == "dropped"],
        }

    # ── Export ────────────────────────────────────────────────────────

    def to_mermaid(self) -> str:
        """Mermaid LR diagram — paste at mermaid.live to visualise."""
        COLORS = {
            "original":   "fill:#e8f4f8",
            "profiled":   "fill:#fff3cd",
            "cleaned":    "fill:#d4edda",
            "engineered": "fill:#cce5ff",
            "encoded":    "fill:#f8d7da",
            "dropped":    "fill:#e2e3e5",
        }
        lines = ["graph LR"]
        for node in self.nodes:
            sid = node.node_id.replace("-", "_")
            label = f"{node.column}\\n({node.stage})"
            lines.append(f'    {sid}["{label}"]')
            lines.append(f"    style {sid} {COLORS.get(node.stage, 'fill:#fff')}")
            for pid in node.parent_ids:
                spid = pid.replace("-", "_")
                op_label = node.operation[:30]
                lines.append(f'    {spid} -->|"{op_label}"| {sid}')
        return "\n".join(lines)

    def to_ascii(self) -> str:
        """Compact ASCII lineage tree per column."""
        seen_cols, seen_set = [], set()
        for n in self.nodes:
            if n.column not in seen_set:
                seen_cols.append(n.column)
                seen_set.add(n.column)

        lines = ["DATA LINEAGE SUMMARY", "=" * 60]
        for col in seen_cols:
            history = self.get_column_history(col)
            if not history:
                continue
            lines.append(f"\n  {col}")
            for i, step in enumerate(history):
                prefix = "  └─ " if i == len(history) - 1 else "  ├─ "
                lines.append(f"{prefix}[{step['stage']}] {step['operation']}")
        return "\n".join(lines)

    def save(self, path: Path):
        """Persist full lineage graph as JSON (outputs/reports/lineage.json)."""
        data = {
            "generated_at": datetime.now().isoformat(),
            "summary":      self.get_summary(),
            "nodes": [
                {
                    "node_id":    n.node_id,
                    "column":     n.column,
                    "stage":      n.stage,
                    "operation":  n.operation,
                    "parent_ids": n.parent_ids,
                    "metadata":   n.metadata,
                }
                for n in self.nodes
            ],
            "mermaid": self.to_mermaid(),
        }
        with open(path, "w") as f:
            json.dump(data, f, indent=2, default=str)
        logger.info(f"  [Lineage] Saved → {path}")
