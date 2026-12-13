#!/usr/bin/env bash
# Needs: python3, Flask, openpyxl, and LibreOffice (soffice on PATH) for the verification step.
cd "$(dirname "$0")"
export PORT="${PORT:-8080}"
# Optional AI mode (key stays on the server, never sent to the browser):
#   export ANTHROPIC_API_KEY=sk-ant-...      export TUWAIQ_MODEL=claude-sonnet-5-5
# Optional: export TUWAIQ_MONTHLY_LIMIT=30   export TUWAIQ_DATA=/path/to/storage
exec python3 app.py
