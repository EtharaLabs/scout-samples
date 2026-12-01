#!/usr/bin/env bash
# Alternate reference: same behaviour as solution/fix.patch, different structure.
# Verified at the full deterministic reward, so no single code shape is required to pass.
set -euo pipefail
cd "${1:-/app}"
patch -p1 --batch --forward --remove-empty-files < "$(dirname "$0")/fix.patch"
python -c "import sympy; print('sympy import ok', sympy.__version__)"
