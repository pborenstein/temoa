#!/bin/bash
# Install `temoa` on the PATH (~/.local/bin) as an editable uv tool, pinned to
# uv.lock. A plain `uv tool install` resolves dependencies fresh, so the CLI
# and cron can end up on newer torch/transformers than the launchd server and
# the tests (which use .venv, built from the lock).
set -euo pipefail

cd "$(dirname "$0")/.."

constraints=$(mktemp)
trap 'rm -f "$constraints"' EXIT

# Local path dependencies (nahuatl-frontmatter) can't be constraints;
# pyproject.toml already points at them.
uv export --frozen --no-hashes --no-emit-project --no-dev -q \
  | grep -v -e '^\.\./' -e 'file://' > "$constraints"

uv tool install --editable . --force -c "$constraints"
