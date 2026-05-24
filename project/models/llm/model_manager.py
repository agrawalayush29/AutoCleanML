"""
model_manager.py - Manages local LLM models via Ollama.
AutoCleanML v4 — NOW USED by src/semantic/llm_enhancer.py.

Centralises all Ollama interaction: availability checks, model listing,
pulling, and inference — replacing the duplicated subprocess calls that
were scattered across llm_enhancer.py.
"""
import subprocess
import json
from pathlib import Path
from src.core.logger import logger


SUPPORTED_MODELS = {
    "llama3.2":    {"size": "~2GB",  "speed": "fast",    "quality": "good"},
    "llama3.2:1b": {"size": "~1GB",  "speed": "fastest", "quality": "basic"},
    "llama3.1":    {"size": "~4GB",  "speed": "medium",  "quality": "better"},
    "mistral":     {"size": "~4GB",  "speed": "medium",  "quality": "better"},
    "phi3":        {"size": "~2GB",  "speed": "fast",    "quality": "good"},
    "gemma2":      {"size": "~5GB",  "speed": "slow",    "quality": "best"},
}


class LLMModelManager:
    """
    Single point of contact for all Ollama LLM operations in AutoCleanML v4.

    Setup:
        1. Install Ollama: https://ollama.ai
        2. Pull a model: ollama pull llama3.2
        3. Set use_llm: true in config/default_config.yaml
    """

    def __init__(self, config: dict):
        self.config = config
        self.model_name = config.get("intelligence", {}).get("llm_model", "llama3.2")
        self.timeout = config.get("intelligence", {}).get("timeout", 30)

    # ── Availability ────────────────────────────────────────────────

    def is_ollama_available(self) -> bool:
        """Check if Ollama CLI is installed and the daemon is running."""
        try:
            r = subprocess.run(
                ["ollama", "list"],
                capture_output=True, text=True, timeout=5
            )
            return r.returncode == 0
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return False

    def list_available_models(self) -> list:
        """Return list of model names currently pulled in Ollama."""
        try:
            r = subprocess.run(
                ["ollama", "list"],
                capture_output=True, text=True, timeout=5
            )
            if r.returncode != 0:
                return []
            lines = r.stdout.strip().split("\n")[1:]  # skip header
            return [line.split()[0] for line in lines if line.strip()]
        except Exception:
            return []

    def is_model_pulled(self, model_name: str = None) -> bool:
        """Check if a specific model is already downloaded."""
        name = model_name or self.model_name
        available = self.list_available_models()
        return any(name in m for m in available)

    # ── Model management ────────────────────────────────────────────

    def pull_model(self, model_name: str = None) -> bool:
        """Download a model from the Ollama registry."""
        name = model_name or self.model_name
        logger.info(f"  [LLM] Pulling model: {name} ...")
        try:
            r = subprocess.run(
                ["ollama", "pull", name],
                capture_output=False,
                timeout=600   # 10 min for large downloads
            )
            success = r.returncode == 0
            if success:
                logger.info(f"  [LLM] Model {name} ready")
            else:
                logger.error(f"  [LLM] Failed to pull {name}")
            return success
        except Exception as e:
            logger.error(f"  [LLM] Pull error: {e}")
            return False

    # ── Inference ────────────────────────────────────────────────────

    def infer(self, prompt: str, model_name: str = None) -> str:
        """
        Run a prompt through the local model and return the response text.
        Returns empty string if Ollama is unavailable or times out.
        """
        name = model_name or self.model_name
        try:
            r = subprocess.run(
                ["ollama", "run", name, prompt],
                capture_output=True, text=True,
                timeout=self.timeout
            )
            if r.returncode == 0:
                return r.stdout.strip()
            logger.debug(f"  [LLM] Non-zero return from ollama run: {r.stderr[:200]}")
            return ""
        except subprocess.TimeoutExpired:
            logger.debug(f"  [LLM] Inference timed out after {self.timeout}s")
            return ""
        except Exception as e:
            logger.debug(f"  [LLM] Inference error: {e}")
            return ""

    # ── Status & Info ─────────────────────────────────────────────────

    def get_model_info(self, model_name: str = None) -> dict:
        name = model_name or self.model_name
        base = name.split(":")[0]
        return SUPPORTED_MODELS.get(base, {
            "size": "unknown", "speed": "unknown", "quality": "unknown"
        })

    def status_report(self) -> dict:
        """Full status check dict — useful for UI display."""
        ollama_ok  = self.is_ollama_available()
        model_ok   = self.is_model_pulled() if ollama_ok else False
        available  = self.list_available_models() if ollama_ok else []
        return {
            "ollama_installed": ollama_ok,
            "model_pulled":     model_ok,
            "active_model":     self.model_name,
            "available_models": available,
            "ready":            ollama_ok and model_ok,
            "model_info":       self.get_model_info(),
        }

    @staticmethod
    def print_setup_guide():
        print("""
╔══════════════════════════════════════════════════════╗
║         AutoCleanML v4 — LLM Setup Guide             ║
╠══════════════════════════════════════════════════════╣
║  1. Install Ollama:                                  ║
║     https://ollama.ai/download                       ║
║                                                      ║
║  2. Pull a model (CMD / terminal):                   ║
║     ollama pull llama3.2        (~2GB, recommended)  ║
║     ollama pull llama3.2:1b     (~1GB, lightweight)  ║
║     ollama pull mistral         (~4GB, high quality) ║
║                                                      ║
║  3. Enable in config/default_config.yaml:            ║
║     intelligence:                                    ║
║       use_llm: true                                  ║
║       llm_model: "llama3.2"                          ║
║                                                      ║
║  Works 100% offline after initial download.          ║
╚══════════════════════════════════════════════════════╝
        """)
