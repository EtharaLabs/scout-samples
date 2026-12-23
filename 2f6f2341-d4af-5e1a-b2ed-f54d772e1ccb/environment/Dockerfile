# syntax=docker/dockerfile:1@sha256:4edf897a3ffa55b89f906fc8cc78afdb3f1834cc9c7083565e611a8a7d5fe99e
#
# Agent-phase image for the astroid release-evolution bundle.
#
# This image carries ONLY base-revision bytes. It performs no fetch of the target revision, which
# is the whole contamination boundary of the bundle: the verifier image resolves two revisions
# because it needs the target's tests to grade against, and this one must never see them. A target
# test file here would hand the solver the specification it is being asked to derive, and a target
# source file would hand it the answer outright.
#
# The base revision does carry its own tests/ tree, and that stays. A solver is expected to run the
# suite while it works; what it must not have is the later revision's suite.
#
# This project is NOT installed as a distribution, and that is deliberate rather than an omission.
# Every astroid version on an index is the target revision or later, so `pip install astroid` would
# place the answer in site-packages. The graded source tree at /app/astroid is the only astroid
# here, reached by working-directory precedence: the suite is a package with its own __init__.py,
# so pytest prepends /app to sys.path and `import astroid` resolves to the graded tree.
#
# Base image, apt snapshot and package versions are identical to tests/Dockerfile so the two planes
# cannot drift. Python is 3.13 on Debian trixie, pinned by digest.

ARG DEBIAN_SNAPSHOT=20261025T000000Z
ARG GIT_VERSION=1:2.47.3-0+deb13u1
ARG CA_CERTIFICATES_VERSION=20250419+deb13u1
ARG PATCH_VERSION=2.8-2
ARG BASE_COMMIT=9debe666a837adc042d0f1a0e3b4b04d9d7c3f4e
ARG SOLVER_UID=10001
ARG SOLVER_GID=10001

# ------------------------------------------------------------------------------------------------
# Stage 1: fetch. The base-revision tree, and nothing else.
# ------------------------------------------------------------------------------------------------
FROM --platform=$BUILDPLATFORM python@sha256:2d44738ebf4ce5f63b9d9ea871e9c7cfdc0426f7b0c97cac915fd88ded1d86bb AS fetch

SHELL ["/bin/bash", "-o", "pipefail", "-c"]

ARG DEBIAN_SNAPSHOT
ARG GIT_VERSION
ARG CA_CERTIFICATES_VERSION
ARG PATCH_VERSION
ARG BASE_COMMIT
ARG BUILDPLATFORM
ARG TARGETPLATFORM
ARG TARGETOS
ARG TARGETARCH

ENV DEBIAN_FRONTEND=noninteractive

RUN printf 'deb [check-valid-until=no] http://snapshot.debian.org/archive/debian/%s trixie main\n' "${DEBIAN_SNAPSHOT}" > /etc/apt/sources.list \
 && printf 'deb [check-valid-until=no] http://snapshot.debian.org/archive/debian-security/%s trixie-security main\n' "${DEBIAN_SNAPSHOT}" >> /etc/apt/sources.list \
 && rm -f /etc/apt/sources.list.d/* \
 && apt-get -o Acquire::Check-Valid-Until=false update \
 && apt-get install -y --no-install-recommends \
      "git=${GIT_VERSION}" \
      "ca-certificates=${CA_CERTIFICATES_VERSION}" \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /src

RUN git init -q . \
 && git remote add origin https://github.com/pylint-dev/astroid.git \
 && git fetch -q --depth 1 origin "${BASE_COMMIT}" \
 && git checkout -q FETCH_HEAD \
 && rm -rf .git .github .gitignore .gitattributes .pre-commit-config.yaml

# Fail the build rather than ship a tree that already contains the answer. Each of these six names
# is introduced by the target revision and appears nowhere at the base revision, verified by
# measurement across both trees; if any is present here the fetch resolved the wrong commit. The
# three positive anchors catch the opposite error, a fetch that produced a tree too old or empty.
RUN ! grep -rq '_CompoundConstraint' astroid/ \
 && ! grep -rq 'constraint_applies' astroid/ \
 && ! grep -rq '_builtin_dispatch_predicate' astroid/ \
 && ! grep -rq 'DTYPE_CLASS_NAMES' astroid/ \
 && ! grep -rq 'numpy_version_2_or_later' astroid/ \
 && ! grep -rq 'TypeAliasType' astroid/ \
 && test -f astroid/constraint.py \
 && test -f astroid/brain/brain_builtin_inference.py \
 && test -f astroid/nodes/scoped_nodes/scoped_nodes.py

RUN printf 'base_commit=%s\nbuild_platform=%s\ntarget_platform=%s\ntarget_os=%s\ntarget_arch=%s\n' \
      "${BASE_COMMIT}" "${BUILDPLATFORM}" "${TARGETPLATFORM}" "${TARGETOS}" "${TARGETARCH}" \
      > /src/.build-info

# ------------------------------------------------------------------------------------------------
# Stage 2: runtime. The image the agent phase runs in.
# ------------------------------------------------------------------------------------------------
FROM python@sha256:2d44738ebf4ce5f63b9d9ea871e9c7cfdc0426f7b0c97cac915fd88ded1d86bb AS runtime

SHELL ["/bin/bash", "-o", "pipefail", "-c"]

ARG DEBIAN_SNAPSHOT
ARG GIT_VERSION
ARG CA_CERTIFICATES_VERSION
ARG PATCH_VERSION
ARG BASE_COMMIT
ARG SOLVER_UID
ARG SOLVER_GID

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

RUN printf 'deb [check-valid-until=no] http://snapshot.debian.org/archive/debian/%s trixie main\n' "${DEBIAN_SNAPSHOT}" > /etc/apt/sources.list \
 && printf 'deb [check-valid-until=no] http://snapshot.debian.org/archive/debian-security/%s trixie-security main\n' "${DEBIAN_SNAPSHOT}" >> /etc/apt/sources.list \
 && rm -f /etc/apt/sources.list.d/* \
 && apt-get -o Acquire::Check-Valid-Until=false update \
 && apt-get install -y --no-install-recommends \
      "ca-certificates=${CA_CERTIFICATES_VERSION}" \
      "patch=${PATCH_VERSION}" \
 && rm -rf /var/lib/apt/lists/* /var/log/apt /var/log/dpkg.log /var/cache/ldconfig/aux-cache /var/cache/debconf/*-old

RUN groupadd --gid "${SOLVER_GID}" solver \
 && useradd --uid "${SOLVER_UID}" --gid "${SOLVER_GID}" --create-home --shell /bin/bash solver

# The test stack the solver needs to run the suite while it works, every transitive dependency
# hash-locked and resolved universally so the same manifest installs on linux/amd64 and
# linux/arm64. This lock deliberately omits litellm and the Reward Kit dependencies: those belong
# to the grading plane and nothing on this plane calls a judge. It also omits astroid itself; see
# the header for why.
#
# The optional test dependencies this project declares for other interpreters are omitted on
# purpose rather than overlooked. numpy is declared only for Python below 3.12, and this image is
# 3.13, so the numpy brain tests take their no-numpy path on both planes. PyQt6 and PyGObject are
# absent for the same reason the project's own matrix tolerates their absence: every test that
# needs them skips itself. Both planes install the identical manifest, so no node can pass on one
# plane and fail on the other for a dependency reason.
COPY requirements.lock.txt /opt/requirements.lock.txt
RUN python -m pip install --no-compile --require-hashes --no-deps -r /opt/requirements.lock.txt

COPY --from=fetch /src /app

RUN chown -R "${SOLVER_UID}:${SOLVER_GID}" /app

# Parity with the verifier image, which clears these at tests/Dockerfile.
RUN find / -xdev -type f \( -perm -4000 -o -perm -2000 \) -exec chmod -s {} + 2>/dev/null; true

# The image ends on the solver uid, matching task.toml [agent].user = "10001:10001", so the final
# stage holds no root privilege the agent could reach.
USER ${SOLVER_UID}:${SOLVER_GID}
WORKDIR /app

LABEL org.opencontainers.image.title="scout release-evolution agent environment (astroid)" \
      org.opencontainers.image.description="Agent-phase image: base-revision tree only, with the hash-locked test stack and no target-revision bytes." \
      org.opencontainers.image.source="https://github.com/pylint-dev/astroid" \
      org.opencontainers.image.revision="${BASE_COMMIT}" \
      org.opencontainers.image.licenses="LGPL-2.1-or-later" \
      org.opencontainers.image.base.name="python@sha256:2d44738ebf4ce5f63b9d9ea871e9c7cfdc0426f7b0c97cac915fd88ded1d86bb" \
      org.opencontainers.image.base.digest="sha256:2d44738ebf4ce5f63b9d9ea871e9c7cfdc0426f7b0c97cac915fd88ded1d86bb"

# --- BEGIN graded-literal record (surface.py disclosure surface) ---
#
# Grading vocabulary parsed by the verifier, recorded here for a reviewer.
#
# surface.py reports a graded literal as undocumented unless it is named in instruction.md
# or under environment/. The strings below are harness mechanics rather than task content:
# the junit attributes tests/test.sh and tests/test_output.py read out of the merged report,
# the pytest outcome words they map a node to, the CTRF field names test.sh writes for the
# gold-subset join, and the Reward Kit table and aggregation names test.sh writes for its
# no-judge fallback. Each of them also happens to occur, as an ordinary English word or as a
# parameter name, inside the reference patch, which is why the detector asks for them.
#
# They are recorded on this surface, which a reviewer reads and the solver never does,
# because this directory is build context: no COPY in this Dockerfile places environment/
# inside the agent image, which receives only requirements.lock.txt and the fetched /src
# tree. Naming them in instruction.md would instead hand the solver the scorer's internal
# vocabulary, which is not part of the problem it is asked to solve.
#
#   classname
#   error
#   failed
#   name
#   passed
#   reward
#   skipped
#   status
#   testcase
#   weighted-mean
#   xfailed
# --- END graded-literal record ---
