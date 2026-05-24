"""
run.py - AutoCleanML Entry Point
─────────────────────────────────────────────────────────────────────────────
HOW TO RUN:

1. Terminal / CMD (recommended):
       python run.py --input data/examples/sample_hr_1000.csv --no-ui

2. Spyder / Jupyter — just press F5 or Run > Run File:
       Edit the SPYDER_CONFIG block below, then run the file.
       No %runfile magic needed.

3. Streamlit UI:
       streamlit run src/ui/app.py
─────────────────────────────────────────────────────────────────────────────
"""

# ┌─────────────────────────────────────────────────────────────────────────┐
# │  SPYDER / JUPYTER CONFIG  — edit these values, then press F5 / Run      │
# └─────────────────────────────────────────────────────────────────────────┘
SPYDER_CONFIG = {
    "input":      r"data/examples/CAvideos.csv",  # path to CSV
    "output_dir": None,        # None = <project>/outputs
    "ml_task":    "auto",      # auto | classification | regression | clustering
    "target_col": None,        # None = auto-detect
    "domain":     None,        # e.g. "healthcare", "finance", or None
    "config":     None,        # path to custom YAML, or None for defaults
    "no_ui":      True,        # True = skip interactive prompts
    "mode":       "balanced",  # fast | balanced | thorough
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


def run_pipeline(
    input,        # path to CSV  (matches SPYDER_CONFIG key)
    output_dir=None,
    ml_task="auto",
    target_col=None,
    domain=None,
    config=None,  # path to custom YAML  (matches SPYDER_CONFIG key)
    no_ui=True,
    mode="balanced",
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

    inp = Path(input)
    if not inp.is_absolute():
        inp = ROOT / inp
    if not inp.exists():
        raise FileNotFoundError(f"Input file not found: {inp}")

    from src.core.orchestrator import Orchestrator

    orch = Orchestrator(config=cfg, output_dir=out, interactive=not no_ui)
    result = orch.run(
        input_path=str(inp),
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
    return "--input" not in argv_joined and "-h" not in argv_joined and "--help" not in argv_joined


def cli_main():
    parser = argparse.ArgumentParser(
        description="AutoCleanML - Intelligent Data Cleaning",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python run.py --input data/examples/sample_hr_1000.csv --no-ui
  python run.py --input my_data.csv --ml-task classification --target-col Attrition
  python run.py --input my_data.csv --mode thorough --domain healthcare
        """
    )
    parser.add_argument("--input",      required=True,
                        help="Path to input CSV")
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
