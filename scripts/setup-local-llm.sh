#!/usr/bin/env bash
# Verify Ollama is reachable and pull the default model for local diagnostic agents.
set -euo pipefail

OLLAMA_HOST="${OLLAMA_BASE_URL:-http://localhost:11434}"
MODEL="${OLLAMA_MODEL:-llama3.2}"

echo "Checking Ollama at ${OLLAMA_HOST}..."
curl -sf "${OLLAMA_HOST}/api/tags" >/dev/null || {
  echo "Ollama not running. Start with: ollama serve  (or docker compose -f docker-compose.ollama.yml up -d)"
  exit 1
}

echo "Pulling model ${MODEL} (may take a few minutes)..."
curl -sf "${OLLAMA_HOST}/api/pull" -d "{\"name\": \"${MODEL}\"}" >/dev/null &
PULL_PID=$!

# Stream progress if available
wait $PULL_PID || true

echo "Done. Set in .env:"
echo "  LLM_PROVIDER=ollama"
echo "  OLLAMA_BASE_URL=${OLLAMA_HOST}"
echo "  OLLAMA_MODEL=${MODEL}"
