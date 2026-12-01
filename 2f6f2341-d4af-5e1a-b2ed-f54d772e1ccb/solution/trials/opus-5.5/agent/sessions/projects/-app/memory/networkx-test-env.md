---
name: networkx-test-env
description: How to run networkx tests in /app (not pip-installed; loopback backend needs a fake entry point)
metadata:
  node_type: memory
  type: reference
  originSessionId: eb487e46-f757-475c-b48c-cc74a6841658
  modified: 2026-11-28T01:35:18.664Z
---

/app is a networkx source tree (3.6 base) that is NOT pip-installed and is not a git repo.

- Run tests from /app: `python -m pytest -p no:cacheprovider -n 8 networkx ...` (pytest-xdist available); scripts elsewhere need `PYTHONPATH=/app`.
- The "Mixed NetworkX configuration" warning at test start is expected (no `nx_loopback` entry point).
- To run tests under the loopback backend (`--backend nx_loopback`), put a throwaway dist-info dir on PYTHONPATH whose entry_points.txt has `[networkx.backends]` / `nx_loopback = networkx.classes.tests.dispatch_interface:backend_interface`.
- No network access, no ruff/flake8; there is no pristine copy of the base, so back up files before editing if a diff will be needed.
