#!/usr/bin/env bash
# Reference solution: apply the release's source-side change set.
# The patch touches only astroid/ ; the tests/ test tree is supplied by the verifier.
set -euo pipefail
cd "${1:-/app}"
patch -p1 --batch --forward --remove-empty-files < "$(dirname "$0")/fix.patch"
python -c "import astroid; print('astroid import ok', astroid.__version__)"
