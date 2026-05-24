#!/bin/bash
# docker-entrypoint.sh — Smart entrypoint for AutoCleanML Docker image

set -e

case "$1" in
  streamlit)
    echo "Starting AutoCleanML Streamlit UI on port 8501..."
    exec streamlit run src/ui/app.py \
      --server.port=8501 \
      --server.address=0.0.0.0 \
      --server.headless=true
    ;;

  api)
    echo "Starting AutoCleanML FastAPI server on port 8000..."
    exec uvicorn src.api.api:app \
      --host 0.0.0.0 \
      --port 8000 \
      --workers 2
    ;;

  python|run)
    # Pass all remaining args to run.py
    shift
    echo "Running AutoCleanML CLI: $@"
    exec python run.py "$@"
    ;;

  bash|sh)
    exec bash
    ;;

  *)
    # Default: pass everything as a command
    exec "$@"
    ;;
esac
