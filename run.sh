#!/usr/bin/env bash
# Launch Agent Studio.  Usage: ./run.sh   (override port: PORT=8502 ./run.sh)
set -euo pipefail
cd "$(dirname "$0")"
PORT="${PORT:-8501}"
exec streamlit run app.py \
  --server.address=0.0.0.0 \
  --server.port="$PORT" \
  --server.headless=true \
  --browser.gatherUsageStats=false
