"""
run.py - AutoCleanML Entry Point  (v4 — Parquet-first)
─────────────────────────────────────────────────────────────────────────────
HOW TO RUN:

1. Terminal / CMD (recommended):
       python run.py --input data/examples/sample_hr_1000.csv --no-ui

   With automatic CSV→Parquet conversion (10-30× faster on second run):
       python run.py --input data/big.csv --convert-to-parquet --no-ui

   With an already-converted parquet file:
       python run.py --input data/big.parquet --no-ui

2. Spyder / Jupyter — just press F5 or Run > Run File:
       Edit the SPYDER_CONFIG block below, then run the file.

3. Streamlit UI:
       streamlit run src/ui/app.py
─────────────────────────────────────────────────────────────────────────────
"""

# ┌─────────────────────────────────────────────────────────────────────────┐
# │  SPYDER / JUPYTER CONFIG  — edit these values, then press F5 / Run      │
# └─────────────────────────────────────────────────────────────────────────┘
SPYDER_CONFIG = {
    "input":               r"data/examples/college_students_habits_1M",
    "output_dir":          None,          # None = <project>/outputs
    "ml_task":             "auto",        # auto | classification | regression | clustering
    "target_col":          None,          # None = auto-detect
    "domain":              None,          # e.g. "healthcare", "finance", or None
    "config":              None,          # path to custom YAML, or None for defaults
    "no_ui":               True,          # True = skip interactive prompts
    "mode":                "balanced",    # fast | balanced | thorough
    "convert_to_parquet":  True,         # True = convert CSV→Parquet before processing
}
# ──────────────────────────────────────────────────────────────────────────

import sys
import yaml
import argparse
from pathlib import Path

ROOT = Path(__file__).parent.resolve()
sys.path.insert(0, str(ROOT))


def _load_yaml(config_path=None) -> dict:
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
    """
    Resolve input to an absolute path.
    If convert_to_parquet=True (or the .parquet sibling already exists),
    convert/reuse the parquet version and return its path.
    """
    p = Path(input_path)
    if not p.is_absolute():
        p = ROOT / p
    if not p.exists():
        raise FileNotFoundError(f"Input file not found: {p}")

    # If input is already parquet — use directly
    if p.suffix.lower() == ".parquet":
        return str(p)

    # Check for a cached .parquet sibling
    parquet_sibling = p.parent / (p.stem + ".parquet")
    if convert_to_parquet or parquet_sibling.exists():
        from src.profiler.csv_to_parquet import auto_convert_if_needed
        return auto_convert_if_needed(str(p), force=convert_to_parquet)

    return str(p)


def run_pipeline(
    input,                    # path to CSV or Parquet (matches SPYDER_CONFIG key)
    output_dir=None,
    ml_task="auto",
    target_col=None,
    domain=None,
    config=None,              # path to custom YAML (matches SPYDER_CONFIG key)
    no_ui=True,
    mode="balanced",
    convert_to_parquet=False, # new: convert CSV→Parquet before processing
):
    """
    Core pipeline runner.
    Called directly from SPYDER_CONFIG or from cli_main().
    Parameter names intentionally match SPYDER_CONFIG keys so **SPYDER_CONFIG works.
    """
    cfg = _load_yaml(config)
    _apply_mode(cfg, mode)

    out = Path(output_dir).resolve() if output_dir else ROOT / "outputs"
    out.mkdir(parents=True, exist_ok=True)

    # Resolve input → parquet if requested / available
    inp = _resolve_input(str(input), convert_to_parquet)

    from src.core.orchestrator import Orchestrator

    orch   = Orchestrator(config=cfg, output_dir=out, interactive=not no_ui)
    result = orch.run(
        input_path=inp,
        ml_task=ml_task,
        target_col=target_col,
        domain=domain,
    )

    print(f"\n{'='*52}")
    print(f"  AutoCleanML complete")
    print(f"  Shape  : {result['shape_before']} -> {result['shape_after']}")
    print(f"  Ops    : {result['operations']}")
    print(f"  Quality: {result['quality_score']:.1f}/100")
    print(f"  Output : {result['output_dir']}")
    print(f"{'='*52}\n")
    return result


def _is_ide_run() -> bool:
    """
    True when running from Spyder/Jupyter/F5 — i.e. --input is NOT in sys.argv.
    """
    if len(sys.argv) <= 1:
        return True
    argv_joined = " ".join(sys.argv[1:])
    return (
        "--input" not in argv_joined
        and "-h" not in argv_joined
        and "--help" not in argv_joined
    )


def cli_main():
    parser = argparse.ArgumentParser(
        description="AutoCleanML v4 - Intelligent Data Cleaning (Parquet-first)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Standard CSV run
  python run.py --input data/examples/sample_hr_1000.csv --no-ui

  # First run: convert CSV→Parquet cache (10-30× faster reads next time)
  python run.py --input data/big.csv --convert-to-parquet --no-ui

  # Second run: auto-detects data/big.parquet — no flag needed
  python run.py --input data/big.csv --no-ui

  # Direct parquet input
  python run.py --input data/big.parquet --no-ui
        """
    )
    parser.add_argument("--input",      required=True,
                        help="Path to input CSV or Parquet file")
    parser.add_argument("--output-dir", default=None,
                        help="Output directory (default: <project>/outputs)")
    parser.add_argument("--ml-task",    default="auto",
                        choices=["auto", "classification", "regression", "clustering"])
    parser.add_argument("--target-col", default=None,
                        help="Target column name (optional)")
    parser.add_argument("--domain",     default=None,
                        help="Domain hint e.g. healthcare, finance")
    parser.add_argument("--config",     default=None,
                        help="Custom config YAML path")
    parser.add_argument("--no-ui",      action="store_true",
                        help="Skip interactive prompts")
    parser.add_argument("--mode",       default="balanced",
                        choices=["fast", "balanced", "thorough"])
    parser.add_argument(
        "--convert-to-parquet", action="store_true",
        help=(
            "Convert input CSV to Parquet before processing. "
            "The .parquet file is cached next to the CSV — subsequent runs "
            "reuse it automatically (no flag needed)."
        ),
    )

    args = parser.parse_args()
    run_pipeline(
        input=args.input,
        output_dir=args.output_dir,
        ml_task=args.ml_task,
        target_col=args.target_col,
        domain=args.domain,
        config=args.config,
        no_ui=args.no_ui,
        mode=args.mode,
        convert_to_parquet=args.convert_to_parquet,
    )


def main():
    if _is_ide_run():
        print("[run.py] IDE mode detected — using SPYDER_CONFIG block.")
        print(f"         Input: {SPYDER_CONFIG['input']}")
        run_pipeline(**SPYDER_CONFIG)
    else:
        cli_main()


if __name__ == "__main__":
    main()
