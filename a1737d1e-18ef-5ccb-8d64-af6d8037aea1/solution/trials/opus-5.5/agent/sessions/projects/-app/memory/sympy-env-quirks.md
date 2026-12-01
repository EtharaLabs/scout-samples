---
name: sympy-env-quirks
description: "Environment facts for the /app SymPy tree (imports, mpmath 1.4, test runtimes)"
metadata:
  node_type: memory
  type: project
  originSessionId: 99150627-52d1-45a5-b3e4-3412cdbd2dc5
  modified: 2026-11-28T05:39:47.107Z
---

- /app is a SymPy source tree (1.14.dev, target 1.14.0 behaviour). SymPy is NOT installed:
  run python from /app or set PYTHONPATH=/app (scripts in /tmp/work need PYTHONPATH).
- No network access; numpy/scipy/torch/jax/lark/antlr are not installed.
- mpmath is 1.4.1: `mpmath.libmp.bitcount` is deprecated and its DeprecationWarning breaks
  tests that use sympy's `warns`; use `int(n).bit_length()` instead (fixed in core/evalf.py,
  core/numbers.py, physics/quantum/qubit.py as of 2026-11-28).
- Full suite: `python -m pytest sympy -q -p no:cacheprovider -n 6 -W ignore::DeprecationWarning`
  takes ~28 min (slow tests deselected by pyproject addopts). Use `python bin/doctest <files>`
  for doctests (pytest --doctest-modules fails on FLOAT_CMP).
- Tests under sympy/**/tests are replaced by the release versions when graded; don't edit them.

**Why:** these cost time to rediscover (import errors, spurious deprecation failures).
**How to apply:** set up commands accordingly before running tests or scripts.
