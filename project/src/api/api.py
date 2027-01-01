"""
api.py — AutoCleanML v4 Full-Stack API
──────────────────────────────────────────────────────────────────
Start:
    uvicorn src.api.api:app --reload --port 8000

Endpoints:
    POST /pipeline/upload        → Upload CSV, get job_id + column preview
    POST /pipeline/start/{id}    → Start pipeline with config options
    GET  /pipeline/status/{id}   → Poll status + progress (stage, logs)
    GET  /pipeline/results/{id}  → Full results JSON
    GET  /pipeline/files/{id}    → List all output files
    GET  /pipeline/download/{id}/{filename} → Download any output file
    GET  /domains                → List available domains
    GET  /domains/{key}/rules    → Get business rules for a domain
    POST /pipeline/custom-rules/{id} → Save custom rules for a job
    GET  /health                 → Health check
"""
from __future__ import annotations
from pydantic import BaseModel

import io, os, json, yaml, uuid, time, tempfile, threading, traceback
from pathlib import Path
from datetime import datetime
from typing import Optional

ROOT = Path(__file__).parent.parent.parent

try:
    from fastapi import FastAPI, File, UploadFile, Form, HTTPException, Query
    from fastapi.responses import StreamingResponse, JSONResponse, FileResponse
    from fastapi.middleware.cors import CORSMiddleware
    import uvicorn
except ImportError:
    raise ImportError("Run: pip install fastapi uvicorn python-multipart")

import sys
sys.path.insert(0, str(ROOT))

# ── App ──────────────────────────────────────────────────────────────────────

app = FastAPI(
    title="AutoCleanML API",
    description="Full-stack pipeline API for autonomous data preparation",
    version="4.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── In-memory job store ──────────────────────────────────────────────────────

JOBS: dict[str, dict] = {}  # job_id → job dict


def _new_job(input_path: str, filename: str, columns: list, preview: list) -> str:
    job_id = str(uuid.uuid4())[:8]
    output_dir = ROOT / "outputs" / f"job_{job_id}"
    output_dir.mkdir(parents=True, exist_ok=True)

    JOBS[job_id] = {
        "id":            job_id,
        "status":        "uploaded",      # uploaded → configuring → running → done → failed
        "created":       datetime.now().isoformat(),
        "input_path":    input_path,
        "filename":      filename,
        "output_dir":    str(output_dir),
        "columns":       columns,
        "preview":       preview,          # first 20 rows as list of dicts
        "config":        {},               # filled on /start
        "stage":         None,             # "1/7 DATA PROFILER" etc.
        "stage_num":     0,
        "total_stages":  7,
        "logs":          [],               # log lines captured during run
        "progress_pct":  0,
        "result":        None,             # filled on completion
        "error":         None,
    }
    return job_id


# ── Helpers ──────────────────────────────────────────────────────────────────

def _load_config(config_path=None) -> dict:
    default = ROOT / "config" / "default_config.yaml"
    path = Path(config_path) if config_path else default
    with open(path) as f:
        return yaml.safe_load(f)


def _apply_mode(cfg: dict, mode: str):
    if mode == "fast":
        cfg.setdefault("validation", {})["run_statistical_tests"] = False
        cfg.setdefault("output", {})["save_visualizations"] = False
    elif mode == "thorough":
        cfg.setdefault("intelligence", {})["confidence_threshold"] = 0.90


def _resolve_input(input_path: str, convert_to_parquet: bool) -> str:
    p = Path(input_path)
    if not p.is_absolute():
        p = ROOT / p
    if not p.exists():
        raise FileNotFoundError(f"Input file not found: {p}")
    if p.suffix.lower() == ".parquet":
        return str(p)
    parquet_sibling = p.parent / (p.stem + ".parquet")
    if convert_to_parquet or parquet_sibling.exists():
        from src.profiler.csv_to_parquet import auto_convert_if_needed
        return auto_convert_if_needed(str(p), force=convert_to_parquet)
    return str(p)


# ── Pipeline runner (background thread) ────────────────────────────────────

def _run_pipeline_thread(job_id: str):
    """Run the AutoCleanML pipeline in a background thread, updating job status."""
    job = JOBS[job_id]
    try:
        cfg = _load_config()
        config = job["config"]
        mode = config.get("mode", "balanced")
        _apply_mode(cfg, mode)

        output_dir = Path(job["output_dir"])
        convert  = config.get("convert_to_parquet", False)
        inp_path = _resolve_input(job["input_path"], convert)

        # ── Patch the logger to capture log lines ──────────────────────
        import logging

        class JobLogHandler(logging.Handler):
            def emit(self, record):
                msg = self.format(record)
                job["logs"].append(msg)
                # Parse stage markers like "[1/7]"
                if "[" in msg and "/7]" in msg:
                    try:
                        stage_part = msg.split("[")[1].split("]")[0]
                        num_str = stage_part.split("/")[0]
                        stage_num = int(num_str)
                        job["stage_num"] = stage_num
                        job["stage"] = msg.strip()
                        job["progress_pct"] = int((stage_num / 7) * 100)
                    except (ValueError, IndexError):
                        pass

        from src.core.logger import logger
        handler = JobLogHandler()
        handler.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(handler)

        job["status"] = "running"
        job["stage"] = "Initializing..."
        job["progress_pct"] = 5

        from src.core.orchestrator import Orchestrator

        interactive = config.get("interactive", False)
        orch = Orchestrator(
            config=cfg,
            output_dir=output_dir,
            interactive=interactive,
        )
        result = orch.run(
            input_path=inp_path,
            ml_task=config.get("ml_task", "auto"),
            target_col=config.get("target_col"),
            domain=config.get("domain"),
        )

        # Build a rich result object
        job["result"] = {
            "shape_before":   result["shape_before"],
            "shape_after":    result["shape_after"],
            "operations":     result["operations"],
            "quality_score":  result["quality_score"],
            "output_dir":     result["output_dir"],
            "operation_log":  [
                {k: str(v) for k, v in op.items()}
                for op in (orch.operation_log or [])
            ],
            "quality_report": _safe_serialize(orch.quality_report),
            "column_meta":    _safe_serialize(orch.column_meta),
            "target_col":     orch.target_col,
            "ml_task":        orch.ml_task,
        }

        job["status"]       = "done"
        job["stage"]        = "Complete"
        job["progress_pct"] = 100

        logger.removeHandler(handler)

    except Exception as e:
        job["status"] = "failed"
        job["error"]  = f"{e}\n{traceback.format_exc()}"
        job["stage"]  = "Failed"


def _safe_serialize(obj):
    """Convert non-serializable objects to strings."""
    try:
        json.dumps(obj)
        return obj
    except (TypeError, ValueError):
        if isinstance(obj, dict):
            return {k: _safe_serialize(v) for k, v in obj.items()}
        if isinstance(obj, (list, tuple)):
            return [_safe_serialize(i) for i in obj]
        return str(obj)


# ═══════════════════════════════════════════════════════════════════════════════
#  ENDPOINTS
# ═══════════════════════════════════════════════════════════════════════════════

# ── Health ─────────────────────────────────────────────────────────────────────

@app.get("/health")
def health():
    return {
        "status": "ok",
        "version": "4.0.0",
        "timestamp": datetime.now().isoformat(),
        "active_jobs": len(JOBS),
    }


# ── Domains ────────────────────────────────────────────────────────────────────

@app.get("/domains")
def list_domains():
    """List available domain rule sets for the frontend dropdown."""
    try:
        from src.intelligence.domain_rules_library import DomainRulesLibrary
        lib = DomainRulesLibrary()
        domains = lib.get_available_domains()
        return {"domains": domains}
    except Exception:
        return {"domains": [
            {"key": "auto", "display_name": "Auto Detect", "icon": "🤖", "description": "Auto-detect domain"},
            {"key": "generic", "display_name": "Generic", "icon": "🌐", "description": "Universal rules"},
            {"key": "bfsi", "display_name": "BFSI", "icon": "🏦", "description": "Banking & Finance"},
            {"key": "healthcare", "display_name": "Healthcare", "icon": "🏥", "description": "Medical & Health"},
            {"key": "retail", "display_name": "Retail", "icon": "🛒", "description": "E-commerce & Retail"},
            {"key": "hr", "display_name": "HR", "icon": "👥", "description": "Human Resources"},
            {"key": "telecom", "display_name": "Telecom", "icon": "📡", "description": "Telecommunications"},
        ]}


@app.get("/domains/{domain_key}/rules")
def get_domain_rules(domain_key: str):
    """Return the list of business rules for a specific domain."""
    try:
        from src.intelligence.domain_rules_library import DomainRulesLibrary
        lib = DomainRulesLibrary()
        rules = lib.load_domain_rules(domain_key)
        # Find domain metadata
        domains = lib.get_available_domains()
        meta = next((d for d in domains if d["key"] == domain_key), {})
        return {
            "domain": domain_key,
            "display_name": meta.get("display_name", domain_key),
            "icon": meta.get("icon", ""),
            "rules": rules,
            "rule_count": len(rules),
        }
    except Exception as e:
        raise HTTPException(500, f"Failed to load rules: {e}")


class CustomRulesBody(BaseModel):
    custom_rules: list[dict] = []


@app.post("/pipeline/custom-rules/{job_id}")
async def save_custom_rules(job_id: str, body: CustomRulesBody):
    """Save custom business rules for a job (before starting the pipeline)."""
    if job_id not in JOBS:
        raise HTTPException(404, f"Job not found: {job_id}")
    JOBS[job_id]["custom_rules"] = body.custom_rules
    return {
        "job_id": job_id,
        "custom_rules_count": len(body.custom_rules),
        "message": "Custom rules saved",
    }


# ── Upload → Preview ──────────────────────────────────────────────────────────

@app.post("/pipeline/upload")
async def upload_file(file: UploadFile = File(...)):
    """
    Upload a CSV file. Returns job_id, column names, and a 20-row preview.
    The file is saved to a temp path for later pipeline execution.
    """
    if not file.filename or not (file.filename.endswith(".csv") or file.filename.endswith(".parquet")):
        raise HTTPException(400, "Only CSV and Parquet files are supported")

    # Stream to temp file in chunks (handles large files)
    suffix = ".csv" if file.filename.endswith(".csv") else ".parquet"
    (ROOT / "outputs").mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False, mode="wb", dir=str(ROOT / "outputs")) as tmp:
        CHUNK = 64 * 1024 * 1024  # 64 MB
        while True:
            chunk = await file.read(CHUNK)
            if not chunk:
                break
            tmp.write(chunk)
        tmp_path = tmp.name

    try:
        import pandas as pd
        # Read just a small sample for preview
        df_preview = pd.read_csv(tmp_path, nrows=100, low_memory=False) if suffix == ".csv" else pd.read_parquet(tmp_path)
        columns = list(df_preview.columns)
        preview = df_preview.head(20).fillna("").to_dict(orient="records")

        # Estimate file stats
        file_size = os.path.getsize(tmp_path)
        try:
            sample_bytes = 0
            with open(tmp_path, encoding="utf-8", errors="ignore") as _f:
                for _i, _line in enumerate(_f):
                    if _i == 0: continue
                    sample_bytes += len(_line.encode("utf-8"))
                    if _i > 500: break
            avg_row = sample_bytes / 500 if sample_bytes else 100
            est_rows = int(file_size / max(avg_row, 1))
        except Exception:
            est_rows = len(df_preview)

        # Compute basic stats per column from preview
        col_stats = {}
        for col in columns:
            s = df_preview[col]
            col_stats[col] = {
                "dtype": str(s.dtype),
                "null_count": int(s.isnull().sum()),
                "null_pct": round(float(s.isnull().mean() * 100), 1),
                "unique": int(s.nunique()),
                "sample_values": [str(v) for v in s.dropna().head(3).tolist()],
            }

        job_id = _new_job(tmp_path, file.filename, columns, preview)

        return JSONResponse({
            "job_id":     job_id,
            "filename":   file.filename,
            "file_size":  file_size,
            "est_rows":   est_rows,
            "columns":    columns,
            "col_stats":  col_stats,
            "preview":    preview,
        })

    except Exception as e:
        os.unlink(tmp_path)
        raise HTTPException(500, f"Failed to read file: {e}")


# ── Upload via path (for large local files) ───────────────────────────────────

@app.post("/pipeline/upload-path")
async def upload_local_path(
    file_path: str = Form(..., description="Absolute path to CSV/Parquet on disk"),
):
    """Use a local file path instead of uploading through the browser."""
    p = Path(file_path)
    if not p.exists():
        raise HTTPException(404, f"File not found: {file_path}")
    if p.suffix.lower() not in (".csv", ".parquet"):
        raise HTTPException(400, "Only .csv and .parquet files are supported")

    try:
        import pandas as pd
        if p.suffix.lower() == ".csv":
            df_preview = pd.read_csv(str(p), nrows=100, low_memory=False)
        else:
            df_preview = pd.read_parquet(str(p))

        columns = list(df_preview.columns)
        preview = df_preview.head(20).fillna("").to_dict(orient="records")
        file_size = p.stat().st_size

        try:
            sample_bytes = 0
            with open(str(p), encoding="utf-8", errors="ignore") as _f:
                for _i, _line in enumerate(_f):
                    if _i == 0: continue
                    sample_bytes += len(_line.encode("utf-8"))
                    if _i > 500: break
            avg_row = sample_bytes / 500 if sample_bytes else 100
            est_rows = int(file_size / max(avg_row, 1))
        except Exception:
            est_rows = len(df_preview)

        col_stats = {}
        for col in columns:
            s = df_preview[col]
            col_stats[col] = {
                "dtype": str(s.dtype),
                "null_count": int(s.isnull().sum()),
                "null_pct": round(float(s.isnull().mean() * 100), 1),
                "unique": int(s.nunique()),
                "sample_values": [str(v) for v in s.dropna().head(3).tolist()],
            }

        job_id = _new_job(str(p), p.name, columns, preview)

        return JSONResponse({
            "job_id":     job_id,
            "filename":   p.name,
            "file_size":  file_size,
            "est_rows":   est_rows,
            "columns":    columns,
            "col_stats":  col_stats,
            "preview":    preview,
        })
    except Exception as e:
        raise HTTPException(500, f"Failed to read file: {e}")


# ──  Start Pipeline ───────────────────────────────────────────────────────────

@app.post("/pipeline/start/{job_id}")
async def start_pipeline(
    job_id: str,
    ml_task:            str  = Form("auto"),
    target_col:         Optional[str]  = Form(None),
    domain:             Optional[str]  = Form(None),
    mode:               str  = Form("balanced"),
    convert_to_parquet: bool = Form(False),
    interactive:        bool = Form(False),
):
    """Start the pipeline in a background thread with the given configuration."""
    if job_id not in JOBS:
        raise HTTPException(404, f"Job not found: {job_id}")

    job = JOBS[job_id]
    if job["status"] not in ("uploaded", "failed"):
        raise HTTPException(400, f"Job is already {job['status']}")

    # Store config (include any custom rules saved earlier)
    job["config"] = {
        "ml_task":            ml_task,
        "target_col":         target_col if target_col else None,
        "domain":             domain if domain and domain != "auto" else None,
        "mode":               mode,
        "convert_to_parquet": convert_to_parquet,
        "interactive":        interactive,
        "custom_rules":       job.get("custom_rules", []),
    }
    job["status"] = "running"
    job["logs"]   = []
    job["error"]  = None

    # Start in background thread
    thread = threading.Thread(target=_run_pipeline_thread, args=(job_id,), daemon=True)
    thread.start()

    return {"job_id": job_id, "status": "running", "message": "Pipeline started"}


# ── Status (poll) ─────────────────────────────────────────────────────────────

@app.get("/pipeline/status/{job_id}")
def pipeline_status(
    job_id: str,
    log_offset: int = Query(0, description="Return logs starting from this index"),
):
    """Poll pipeline status. Returns current stage, progress, and new log lines."""
    if job_id not in JOBS:
        raise HTTPException(404, "Job not found")

    job = JOBS[job_id]
    new_logs = job["logs"][log_offset:]

    return {
        "job_id":       job_id,
        "status":       job["status"],
        "stage":        job["stage"],
        "stage_num":    job["stage_num"],
        "total_stages": job["total_stages"],
        "progress_pct": job["progress_pct"],
        "logs":         new_logs,
        "log_offset":   log_offset + len(new_logs),
        "error":        job["error"],
    }


# ── Results ───────────────────────────────────────────────────────────────────

@app.get("/pipeline/results/{job_id}")
def pipeline_results(job_id: str):
    """Full results after pipeline completes."""
    if job_id not in JOBS:
        raise HTTPException(404, "Job not found")

    job = JOBS[job_id]
    if job["status"] == "running":
        raise HTTPException(202, "Pipeline still running")
    if job["status"] == "failed":
        return {"status": "failed", "error": job["error"]}

    return {
        "status":  "done",
        "job_id":  job_id,
        "config":  job["config"],
        "result":  job["result"],
    }


# ── List output files ─────────────────────────────────────────────────────────

@app.get("/pipeline/files/{job_id}")
def list_output_files(job_id: str):
    """List all files in the job's output directory."""
    if job_id not in JOBS:
        raise HTTPException(404, "Job not found")

    job = JOBS[job_id]
    output_dir = Path(job["output_dir"])
    if not output_dir.exists():
        return {"files": []}

    files = []
    for f in output_dir.rglob("*"):
        if f.is_file():
            rel = f.relative_to(output_dir)
            files.append({
                "name":     f.name,
                "path":     str(rel).replace("\\", "/"),
                "size":     f.stat().st_size,
                "category": _categorize_file(str(rel)),
            })

    return {"job_id": job_id, "files": files}


def _categorize_file(rel_path: str) -> str:
    if "cleaned_data" in rel_path:
        return "data"
    if "report" in rel_path:
        return "report"
    if "visualization" in rel_path:
        return "visualization"
    if "pipeline" in rel_path:
        return "pipeline"
    return "other"


# ── Download file ─────────────────────────────────────────────────────────────

@app.get("/pipeline/download/{job_id}/{file_path:path}")
def download_file(job_id: str, file_path: str):
    """Download a specific output file."""
    if job_id not in JOBS:
        raise HTTPException(404, "Job not found")

    output_dir = Path(JOBS[job_id]["output_dir"])
    full_path  = output_dir / file_path

    if not full_path.exists() or not full_path.is_file():
        raise HTTPException(404, f"File not found: {file_path}")

    # Security: ensure the file is within the output dir
    try:
        full_path.resolve().relative_to(output_dir.resolve())
    except ValueError:
        raise HTTPException(403, "Access denied")

    return FileResponse(
        str(full_path),
        filename=full_path.name,
        media_type="application/octet-stream",
    )


# ── List all jobs ─────────────────────────────────────────────────────────────

@app.get("/jobs")
def list_jobs():
    """List all jobs (for the dashboard)."""
    return {
        "jobs": [
            {
                "id":       j["id"],
                "filename": j["filename"],
                "status":   j["status"],
                "created":  j["created"],
                "stage":    j["stage"],
                "progress_pct": j["progress_pct"],
            }
            for j in JOBS.values()
        ]
    }


# ── Entry point ───────────────────────────────────────────────────────────────

def start(host: str = "0.0.0.0", port: int = 8000, reload: bool = False):
    uvicorn.run("src.api.api:app", host=host, port=port, reload=reload)

if __name__ == "__main__":
    start(reload=True)
