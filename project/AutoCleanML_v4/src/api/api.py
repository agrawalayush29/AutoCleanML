"""
api.py - FastAPI wrapper for AutoCleanML v3.

Exposes the cleaning pipeline as a REST API so other apps can
send CSVs and get back cleaned data programmatically.

Start server:
    uvicorn src.api.api:app --reload --port 8000

Endpoints:
    POST /clean          → Upload CSV, get cleaned CSV back
    POST /analyze        → Upload CSV, get semantic analysis only
    GET  /health         → Health check
    GET  /rules          → List active domain rules
    POST /rules/validate → Validate a CSV against rules only (no cleaning)

Example curl:
    curl -X POST "http://localhost:8000/clean" \
         -F "file=@data.csv" \
         -F "ml_task=classification" \
         -F "no_ui=true" \
         --output cleaned.csv
"""
import io
import os
import json
import yaml
import tempfile
from pathlib import Path
from datetime import datetime
from typing import Optional

ROOT = Path(__file__).parent.parent.parent

try:
    from fastapi import FastAPI, File, UploadFile, Form, HTTPException, BackgroundTasks
    from fastapi.responses import StreamingResponse, JSONResponse
    from fastapi.middleware.cors import CORSMiddleware
    import uvicorn
    FASTAPI_AVAILABLE = True
except ImportError:
    FASTAPI_AVAILABLE = False


if not FASTAPI_AVAILABLE:
    print("FastAPI not installed. Run: pip install fastapi uvicorn python-multipart")
else:
    import sys
    sys.path.insert(0, str(ROOT))

    app = FastAPI(
        title="AutoCleanML API",
        description="Intelligent automated data cleaning as a service",
        version="3.0.0",
    )

    # CORS — allow all origins for local dev
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ─────────────────────────────────────────────────────────────
    # HEALTH
    # ─────────────────────────────────────────────────────────────

    @app.get("/health")
    def health():
        return {
            "status": "ok",
            "version": "3.0.0",
            "timestamp": datetime.now().isoformat(),
        }

    # ─────────────────────────────────────────────────────────────
    # CLEAN ENDPOINT
    # ─────────────────────────────────────────────────────────────

    @app.post("/clean")
    async def clean_csv(
        file: UploadFile = File(..., description="CSV file to clean"),
        ml_task: str = Form("auto", description="auto|classification|regression|clustering"),
        target_col: Optional[str] = Form(None, description="Target column name"),
        domain: Optional[str] = Form(None, description="Domain hint e.g. healthcare"),
        output_format: str = Form("csv", description="csv|json"),
    ):
        """
        Upload a CSV file and receive the cleaned version.

        Returns:
          - output_format=csv  → cleaned CSV file download
          - output_format=json → JSON with cleaned data + quality report
        """
        if not file.filename.endswith(".csv"):
            raise HTTPException(400, "Only CSV files are supported")

        # Save upload to temp file
        contents = await file.read()
        with tempfile.NamedTemporaryFile(suffix=".csv", delete=False, mode="wb") as tmp:
            tmp.write(contents)
            tmp_path = tmp.name

        try:
            config = _load_config()
            output_dir = Path(tempfile.mkdtemp())

            from src.core.orchestrator import Orchestrator
            orch = Orchestrator(config, output_dir=output_dir, interactive=False)
            result = orch.run(tmp_path, ml_task=ml_task,
                              target_col=target_col, domain=domain)

            cleaned_path = output_dir / "cleaned_data" / "cleaned.csv"

            if output_format == "json":
                import pandas as pd
                df = pd.read_csv(cleaned_path)
                return JSONResponse({
                    "status": "success",
                    "shape_before": result["shape_before"],
                    "shape_after":  result["shape_after"],
                    "quality_score": result["quality_score"],
                    "operations": result["operations"],
                    "data": df.to_dict(orient="records"),
                })
            else:
                content = cleaned_path.read_bytes()
                return StreamingResponse(
                    io.BytesIO(content),
                    media_type="text/csv",
                    headers={
                        "Content-Disposition":
                            f'attachment; filename="cleaned_{file.filename}"',
                        "X-Quality-Score": str(result["quality_score"]),
                        "X-Operations":    str(result["operations"]),
                        "X-Shape-Before":  str(result["shape_before"]),
                        "X-Shape-After":   str(result["shape_after"]),
                    }
                )

        except Exception as e:
            raise HTTPException(500, f"Cleaning failed: {str(e)}")
        finally:
            os.unlink(tmp_path)

    # ─────────────────────────────────────────────────────────────
    # ANALYZE ENDPOINT (semantic analysis only, no cleaning)
    # ─────────────────────────────────────────────────────────────

    @app.post("/analyze")
    async def analyze_csv(
        file: UploadFile = File(...),
        ml_task: str = Form("auto"),
    ):
        """
        Analyze a CSV and return semantic type inference + quality profile.
        Does NOT modify the data.
        """
        contents = await file.read()
        with tempfile.NamedTemporaryFile(suffix=".csv", delete=False, mode="wb") as tmp:
            tmp.write(contents)
            tmp_path = tmp.name

        try:
            import pandas as pd
            from src.profiler.data_loader import DataLoader
            from src.profiler.statistical_profiler import StatisticalProfiler
            from src.profiler.distribution_analyzer import DistributionAnalyzer
            from src.semantic.pattern_detector import PatternDetector
            from src.semantic.type_inferencer import TypeInferencer

            config = _load_config()
            df = DataLoader(config).load(tmp_path)
            if df is None:
                raise HTTPException(400, "Could not parse CSV")

            stats = StatisticalProfiler(config).profile(df)
            dists = DistributionAnalyzer(config).analyze(df)
            patterns = PatternDetector(config).detect(df)
            col_meta = TypeInferencer(config).infer(df, stats, patterns)
            inferred = TypeInferencer(config).suggest_target(df, col_meta, ml_task)

            return JSONResponse({
                "status": "success",
                "shape": list(df.shape),
                "suggested_target": inferred[0] if inferred else None,
                "columns": {
                    col: {
                        "semantic_type":   m["semantic_type"],
                        "is_numeric":      m["is_numeric"],
                        "is_categorical":  m["is_categorical"],
                        "is_id":           m["is_id"],
                        "null_pct":        round(m["null_pct"], 2),
                        "unique_count":    m["unique_count"],
                        "domain_bounds":   m["domain_bounds"],
                        "distribution":    dists.get(col, {}).get("shape"),
                    }
                    for col, m in col_meta.items()
                }
            })

        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(500, f"Analysis failed: {str(e)}")
        finally:
            os.unlink(tmp_path)

    # ─────────────────────────────────────────────────────────────
    # RULES ENDPOINTS
    # ─────────────────────────────────────────────────────────────

    @app.get("/rules")
    def list_rules():
        """Return all active domain rules from domain_rules.yaml."""
        try:
            from src.intelligence.rule_engine import RuleEngine
            engine = RuleEngine({})
            return {"rules": engine.get_rules_summary(), "count": len(engine.rules)}
        except Exception as e:
            return {"rules": [], "error": str(e)}

    @app.post("/rules/validate")
    async def validate_csv(file: UploadFile = File(...)):
        """
        Check a CSV against hard rules only. Returns violations report.
        Does NOT clean the data.
        """
        contents = await file.read()
        with tempfile.NamedTemporaryFile(suffix=".csv", delete=False, mode="wb") as tmp:
            tmp.write(contents)
            tmp_path = tmp.name

        try:
            import pandas as pd
            from src.intelligence.rule_engine import RuleEngine

            df = pd.read_csv(tmp_path)
            engine = RuleEngine({})
            _, violations = engine.enforce(df)

            return JSONResponse({
                "status": "ok" if not violations else "violations_found",
                "rows": len(df),
                "violation_count": len(violations),
                "violations": violations,
            })
        except Exception as e:
            raise HTTPException(500, str(e))
        finally:
            os.unlink(tmp_path)

    # ─────────────────────────────────────────────────────────────
    # HELPERS
    # ─────────────────────────────────────────────────────────────

    def _load_config() -> dict:
        config_path = ROOT / "config" / "default_config.yaml"
        with open(config_path) as f:
            return yaml.safe_load(f)

    # ─────────────────────────────────────────────────────────────
    # ENTRY POINT
    # ─────────────────────────────────────────────────────────────

    def start(host: str = "0.0.0.0", port: int = 8000, reload: bool = False):
        uvicorn.run("src.api.api:app", host=host, port=port, reload=reload)

    if __name__ == "__main__":
        start(reload=True)
