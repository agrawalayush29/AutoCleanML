"""
feedback_collector.py - Collects user feedback on each operation interactively
"""
import json
from pathlib import Path
from datetime import datetime
from src.core.logger import logger

ALTERNATIVES = {
    "Imputation":          ["mean", "median", "mode", "drop_row", "forward_fill", "backward_fill", "knn"],
    "OutlierCapping":      ["remove_row", "log_transform", "leave_as_is", "zscore_cap"],
    "DomainViolation":     ["remove_row", "leave_as_is", "custom_cap"],
    "OneHotEncoding":      ["label_encoding", "frequency_encoding", "binary_encoding"],
    "LabelEncoding":       ["one_hot", "frequency_encoding", "target_encoding"],
    "DropHighMissingCols": ["impute_anyway", "leave_and_flag"],
    "Deduplication":       ["keep_last", "keep_all"],
}


class FeedbackCollector:
    def __init__(self, config: dict, output_dir: Path):
        self.config = config
        self.feedback_dir = Path(output_dir) / "data" / "feedback"
        self.feedback_dir.mkdir(parents=True, exist_ok=True)

    def collect(self, operation_log: list) -> list:
        feedback = []
        print("\n" + "=" * 60)
        print("  FEEDBACK COLLECTION")
        print("=" * 60)
        print(f"  {len(operation_log)} operations were performed.")
        print("  Review the operations_log.txt first, then provide feedback.\n")

        go = input("  Provide feedback on operations? [y/N]: ").strip().lower()
        if go not in ("y", "yes"):
            return feedback

        for op in operation_log:
            print(f"\n  ── Step: {op['operation']} on '{op['column']}'")
            print(f"     Action  : {op['action']}")
            print(f"     Method  : {op.get('method', 'N/A')}")
            if op.get("rows_affected", 0) > 0:
                print(f"     Affected: {op['rows_affected']} rows")

            ans = input("  Correct? [Y/n/skip all]: ").strip().lower()
            if ans in ("s", "skip all"):
                break
            if ans in ("n", "no"):
                alts = ALTERNATIVES.get(op["operation"], [])
                correction = None
                if alts:
                    print("  Alternatives:")
                    for i, a in enumerate(alts):
                        print(f"    {i+1}. {a}")
                    choice = input("  Choose (number) or type custom: ").strip()
                    try:
                        correction = alts[int(choice) - 1]
                    except Exception:
                        correction = choice
                else:
                    correction = input("  Correct approach: ").strip()

                feedback.append({
                    "operation": op["operation"],
                    "column": op["column"],
                    "method_used": op.get("method"),
                    "rating": "wrong",
                    "correction": correction,
                    "timestamp": datetime.now().isoformat(),
                })
            else:
                feedback.append({
                    "operation": op["operation"],
                    "column": op["column"],
                    "method_used": op.get("method"),
                    "rating": "correct",
                    "correction": None,
                    "timestamp": datetime.now().isoformat(),
                })

        # Save feedback session
        if feedback:
            fname = self.feedback_dir / f"feedback_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            with open(fname, "w") as f:
                json.dump(feedback, f, indent=2)
            logger.info(f"  Feedback saved: {fname}")

        return feedback
