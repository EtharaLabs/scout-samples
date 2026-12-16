<p align="center"><img src="images/hero.svg" alt="scout" width="720"></p>

# scout: samples

<p align="center"><b>The scout samples lane: 5 of 5 Harbor task bundles.</b></p>

<p align="center"><a href="#task-overview"><img src="https://img.shields.io/badge/bundles-5_of_5-845EF7" alt="bundles: 5 of 5"></a> <a href="#task-overview"><img src="https://img.shields.io/badge/sealed-5-845EF7" alt="sealed: 5"></a> <a href="#task-overview"><img src="https://img.shields.io/badge/measured-5_of_5-845EF7" alt="measured: 5 of 5"></a> <a href="#task-overview"><img src="https://img.shields.io/badge/grandfathered--advisory-5-845EF7" alt="grandfathered-advisory: 5"></a></p>

<p align="center"><sub><a href="#research-paper">Research paper</a> | <a href="#research-problem-statement">Research problem statement</a> | <a href="#research-experimentation-design">Research experimentation design</a> | <a href="#task-overview">Task overview</a> | <a href="#harbor-format-walkthrough">Harbor format walkthrough</a> | <a href="#contact">Contact</a></sub></p>

## Research paper

_Not yet written._

## Research problem statement

_Not yet written._

## Research experimentation design

_Not yet written._

## Task overview

The public sample of this corpus: at most 5 Harbor task bundles, anchors first, then in seal order.

Each bundle is one Harbor task in a directory named by its content-derived uuid5, so the name doubles as an integrity check. This page is rendered from the resident bundles on every reconcile; a value a bundle does not carry reads `absent`, and the page never fills one in.

| Property | Value |
| --- | --- |
| Bundles | 5 of 5 |
| Sealed | 5 of 5 |
| Registrations | sample (5) |
| Audit verdicts | none (5) |
| Harbor schema | 1.4 (5) |

Pass rates are measured by the trials recorded in each bundle, not by a signed pilot, and no tier is claimed.

| Bundle | Model | Trials | Successes | pass@1 | pass@5 |
| --- | --- | --- | --- | --- | --- |
| 3e071ad5-e046-5c3e-b338-e0198e9610c9 | claude-opus-5-5 | 1 | 0 | 0.00 | - |
| a1737d1e-18ef-5ccb-8d64-af6d8037aea1 | claude-opus-5-5 | 1 | 0 | 0.00 | - |
| 56d0f64e-6551-5e09-a3bc-4321c7adbe8d | claude-opus-5-5 | 1 | 0 | 0.00 | - |
| 5d7082ac-26ac-513e-a5a6-34a08855476d | claude-opus-5-5 | 1 | 0 | 0.00 | - |
| 2f6f2341-d4af-5e1a-b2ed-f54d772e1ccb | claude-opus-5-5 | 1 | 0 | 0.00 | - |

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#131a33","primaryTextColor":"#e8ecff","primaryBorderColor":"#845EF7","lineColor":"#22d3ee","fontFamily":"monospace"}}}%%
xychart-beta
    x-axis ["claude-opus-5-5"]
    y-axis "pass@1" 0 --> 1
    bar [0.00]
```

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#131a33","primaryTextColor":"#e8ecff","primaryBorderColor":"#845EF7","lineColor":"#22d3ee","fontFamily":"monospace"}}}%%
xychart-beta
    x-axis ["horizon-length", "patch-scope", "python", "regression-surface", "release-evolution", "specification-length"]
    y-axis 0 --> 5
    bar [5, 5, 5, 5, 5, 5]
```

The verdict is the audit outcome recorded at the sealed digest, and `none` means no verdict has landed for that digest yet. Only an authoring run removes a bundle from this lane, so removal waits for the next one.

| uuid | Verdict | Sealed digest | Stream |
| --- | --- | --- | --- |
| 3e071ad5-e046-5c3e-b338-e0198e9610c9 | none | `472812411f3db020d5d9cbadf5cf6c52c1d2542c2da1aebfd4cc8f98180582dc` | forge-jaskaran-oberoi-ethara-a-20261026t205945z-7954a3 |
| a1737d1e-18ef-5ccb-8d64-af6d8037aea1 | none | `c289050142d63c968eac17d1dd5ad1b9ede29fa46510cd1d7b8420ef51b3d3fb` | forge-jaskaran-oberoi-ethara-a-20261026t205945z-7954a3 |
| 56d0f64e-6551-5e09-a3bc-4321c7adbe8d | none | `5d89738c8a80c2c77e594ed77dfd3d5fd9b03747aab56caf2cc98e4138d2d7cb` | forge-jaskaran-oberoi-ethara-a-20261026t205945z-7954a3 |
| 5d7082ac-26ac-513e-a5a6-34a08855476d | none | `3d59553413354c124635ad2a4374e2dd6370e831dad718602c076279c50f9baa` | forge-jaskaran-oberoi-ethara-a-20261026t205945z-7954a3 |
| 2f6f2341-d4af-5e1a-b2ed-f54d772e1ccb | none | `f90aee9e1647fc38e3f95e58316dfdc820c16b1a1ba16d448245523cc54dd234` | forge-jaskaran-oberoi-ethara-a-20261026t205945z-7954a3 |

| Keyword | Bundles |
| --- | --- |
| horizon-length | 5 |
| patch-scope | 5 |
| python | 5 |
| regression-surface | 5 |
| release-evolution | 5 |
| specification-length | 5 |

| Bundle | Task | Keywords | Registration | Sealed at |
| --- | --- | --- | --- | --- |
| [`3e071ad5-e046-5c3e-b338-e0198e9610c9`](3e071ad5-e046-5c3e-b338-e0198e9610c9/) | `scout/release-evolution-networkx-core` | horizon-length, patch-scope, python, regression-surface, release-evolution, specification-length | sample | 2026-11-27T16:24:32Z |
| [`a1737d1e-18ef-5ccb-8d64-af6d8037aea1`](a1737d1e-18ef-5ccb-8d64-af6d8037aea1/) | `scout/release-evolution-sympy-core` | horizon-length, patch-scope, python, regression-surface, release-evolution, specification-length | sample | 2026-11-27T16:24:40Z |
| [`56d0f64e-6551-5e09-a3bc-4321c7adbe8d`](56d0f64e-6551-5e09-a3bc-4321c7adbe8d/) | `scout/release-evolution-networkx` | horizon-length, patch-scope, python, regression-surface, release-evolution, specification-length | sample | 2026-11-27T16:24:47Z |
| [`5d7082ac-26ac-513e-a5a6-34a08855476d`](5d7082ac-26ac-513e-a5a6-34a08855476d/) | `scout/release-evolution-celery-backends` | horizon-length, patch-scope, python, regression-surface, release-evolution, specification-length | sample | 2026-11-27T16:24:54Z |
| [`2f6f2341-d4af-5e1a-b2ed-f54d772e1ccb`](2f6f2341-d4af-5e1a-b2ed-f54d772e1ccb/) | `scout/release-evolution-networkx-flow` | horizon-length, patch-scope, python, regression-surface, release-evolution, specification-length | sample | 2026-11-27T16:25:01Z |

## Harbor format walkthrough

| Entry | Role |
| --- | --- |
| `task.toml` | runner manifest |
| `instruction.md` | objective the agent reads |
| `environment/` | agent sandbox image |
| `tests/` | verifier, hidden from the agent |
| `solution/` | private oracle |
| `README.md` | - |
| `solution/trials/` | recorded trial outputs, hidden from the solver |

```mermaid
%%{init: {"theme":"base","themeVariables":{"primaryColor":"#131a33","primaryTextColor":"#e8ecff","primaryBorderColor":"#845EF7","lineColor":"#22d3ee","fontFamily":"monospace"}}}%%
flowchart LR
    bundle["&lt;uuid&gt;/"]
    bundle --> n0["task.toml<br/>runner manifest"]
    bundle --> n1["instruction.md<br/>objective the agent reads"]
    bundle --> n2["environment/<br/>agent sandbox image"]
    bundle --> n3["tests/<br/>verifier, hidden from the agent"]
    bundle --> n4["solution/<br/>private oracle"]
    bundle --> n5["README.md"]
```

1. `task.toml` declares the schema, the metadata, the agent, and the environment.
2. `instruction.md` is what the agent reads.
3. `environment/` builds the sandbox the agent works in.
4. `tests/` grades the result.
5. `solution/` is the private oracle.
6. Run one bundle with Harbor against its directory: `harbor run -p <bundle> -a <agent> -e docker`.

Each bundle directory is a complete Harbor task: `task.toml` is the runner manifest, `instruction.md` the objective, `environment/` the sandbox image, and `tests/` the verifier. Point a Harbor runner at one bundle directory to reproduce it; `solution/` stays private.

## Contact

[research@ethara.ai](mailto:research@ethara.ai)

Copyright (c) 2026 Green Rider Technology LLP (Ethara AI). All rights reserved.
