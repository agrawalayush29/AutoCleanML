"""
pipeline_exporter.py - Exports reproducible JSON pipeline
"""
import json
from pathlib import Path
from datetime import datetime


class PipelineExporter:
    def __init__(self, config: dict, output_dir: Path):
        self.config = config
        self.output_dir = output_dir

    def export(self, operation_log: list, pipeline_path: Path):
        pipeline = {
            "version": "2.0",
            "tool": "AutoCleanML",
            "created_at": datetime.now().isoformat(),
            "total_steps": len(operation_log),
            "steps": []
        }
        for i, op in enumerate(operation_log, 1):
            pipeline["steps"].append({
                "step": i,
                "operation": op["operation"],
                "column": op["column"],
                "action": op["action"],
                "method": op.get("method"),
                "details": op["details"],
                "rows_affected": op.get("rows_affected", 0),
            })
        with open(pipeline_path, "w") as f:
            json.dump(pipeline, f, indent=2, default=str)
        return pipeline_path
