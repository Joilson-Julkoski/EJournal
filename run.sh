#!/usr/bin/env bash
# Alvo do cron: ativa a venv e roda o EJournal, com log datado.
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

# shellcheck disable=SC1091
source "$DIR/venv/bin/activate"

mkdir -p "$DIR/logs"
python -m ejournal.main "$@" >> "$DIR/logs/run-$(date +%F).log" 2>&1
