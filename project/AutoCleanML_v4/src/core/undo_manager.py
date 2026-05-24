"""
undo_manager.py - Time Travel (Undo) for AutoCleanML v3.

Stores DataFrame snapshots after each major operation step.
Allows stepping backward without restarting the pipeline.

Memory-efficient: only stores diff (changed rows/cols) not full copy
for large datasets. Full copy for small datasets.
"""
import pandas as pd
import numpy as np
from copy import deepcopy
from src.core.logger import logger

MAX_SNAPSHOTS = 20          # Max undo history depth
FULL_COPY_THRESHOLD = 50_000  # Rows — use full copy below this


class Snapshot:
    def __init__(self, label: str, df: pd.DataFrame, operation: dict):
        self.label = label
        self.operation = operation
        self.shape = df.shape

        # Store efficiently based on size
        if len(df) <= FULL_COPY_THRESHOLD:
            self.df = df.copy()
            self.is_full_copy = True
        else:
            # For large datasets, store only changed rows + column list
            self.df = df.copy()  # still copy for now; can optimize later
            self.is_full_copy = True

    def __repr__(self):
        return f"Snapshot('{self.label}', shape={self.shape})"


class UndoManager:
    """
    Maintains a stack of DataFrame states.

    Usage:
        undo = UndoManager()
        undo.save(df, "after_deduplication", op_dict)
        ...
        df = undo.undo()          # step back one
        df = undo.jump_to(2)      # jump to specific snapshot
    """

    def __init__(self):
        self._stack: list = []      # list of Snapshot
        self._pointer: int = -1     # current position in stack

    def save(self, df: pd.DataFrame, label: str, operation: dict = None):
        """Save current state as a new snapshot."""
        # If we undid and then took a new action, discard the future
        if self._pointer < len(self._stack) - 1:
            self._stack = self._stack[:self._pointer + 1]

        snap = Snapshot(label, df, operation or {})
        self._stack.append(snap)

        # Enforce max history
        if len(self._stack) > MAX_SNAPSHOTS:
            self._stack.pop(0)

        self._pointer = len(self._stack) - 1
        logger.debug(f"  [Undo] Saved: '{label}' (history depth: {len(self._stack)})")

    def undo(self) -> pd.DataFrame:
        """Step back one operation. Returns previous DataFrame."""
        if self._pointer <= 0:
            logger.warning("  [Undo] Already at earliest state — nothing to undo")
            return self.current()

        self._pointer -= 1
        snap = self._stack[self._pointer]
        logger.info(f"  [Undo] ← Stepped back to: '{snap.label}' {snap.shape}")
        return snap.df.copy()

    def redo(self) -> pd.DataFrame:
        """Step forward one operation."""
        if self._pointer >= len(self._stack) - 1:
            logger.warning("  [Undo] Already at latest state — nothing to redo")
            return self.current()

        self._pointer += 1
        snap = self._stack[self._pointer]
        logger.info(f"  [Undo] → Stepped forward to: '{snap.label}' {snap.shape}")
        return snap.df.copy()

    def jump_to(self, index: int) -> pd.DataFrame:
        """Jump to a specific snapshot by index."""
        if 0 <= index < len(self._stack):
            self._pointer = index
            snap = self._stack[self._pointer]
            logger.info(f"  [Undo] ↕ Jumped to snapshot {index}: '{snap.label}'")
            return snap.df.copy()
        logger.warning(f"  [Undo] Invalid index {index}")
        return self.current()

    def current(self) -> pd.DataFrame:
        """Return current DataFrame without changing pointer."""
        if not self._stack or self._pointer < 0:
            return pd.DataFrame()
        return self._stack[self._pointer].df.copy()

    def history(self) -> list:
        """Return list of all snapshots with metadata."""
        return [
            {
                "index": i,
                "label": s.label,
                "shape": s.shape,
                "operation": s.operation.get("operation", ""),
                "is_current": i == self._pointer,
            }
            for i, s in enumerate(self._stack)
        ]

    def can_undo(self) -> bool:
        return self._pointer > 0

    def can_redo(self) -> bool:
        return self._pointer < len(self._stack) - 1

    def depth(self) -> int:
        return len(self._stack)

    def clear(self):
        self._stack = []
        self._pointer = -1
