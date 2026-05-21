#!/usr/bin/env bash
# Open the unified coverage dashboard (run test-all.sh first).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
INDEX="$ROOT/coverage/index.html"

if [[ ! -f "$INDEX" ]]; then
  echo "No dashboard yet. Run: ./scripts/test-all.sh"
  exit 1
fi

case "$(uname -s)" in
  Darwin) open "$INDEX" ;;
  Linux) xdg-open "$INDEX" 2>/dev/null || sensible-browser "$INDEX" ;;
  *) echo "Open in browser: file://$INDEX" ;;
esac
