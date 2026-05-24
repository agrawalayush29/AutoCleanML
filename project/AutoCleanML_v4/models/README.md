# Models Directory — AutoCleanML v4

This folder contains ML models used by AutoCleanML v4.
All classical models are **now active** in the pipeline.

## models/llm/
Local LLM integration via Ollama — managed by `model_manager.py`.

- `model_manager.py` — Single point of contact for ALL Ollama operations
  (availability check, model listing, pulling, inference). Used by `llm_enhancer.py`.

### Setup
```bash
# 1. Install Ollama: https://ollama.ai
# 2. Pull a model
ollama pull llama3.2        # Recommended (~2GB)
ollama pull llama3.2:1b     # Lightweight (~1GB)
```

## models/classical/
Classical ML models for imputation and outlier detection — **now wired into the pipeline**.

- `classical_models.py` — KNN Imputer, IsolationForest, TargetEncoder

### Auto-activation thresholds

| Model              | Triggered when                                   | Saves to                          |
|--------------------|--------------------------------------------------|-----------------------------------|
| `KNNImputationModel`       | null% is 5–30% AND dataset has 50+ rows | `knn_imputer.joblib`              |
| `IsolationForestDetector`  | 100+ rows AND 3+ numeric columns        | `isolation_forest.joblib`         |
| `TargetEncoder`            | n_unique > 50 AND target column known   | `target_encoder.json`             |

### Saved artifacts (auto-generated after first run)
After running the pipeline, fitted models are saved here:
- `knn_imputer.joblib` — reusable for same-schema new data
- `isolation_forest.joblib` — fitted outlier detector
- `target_encoder.json` — category→target_mean mapping
