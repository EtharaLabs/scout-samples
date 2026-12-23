# syntax=docker/dockerfile:1@sha256:4edf897a3ffa55b89f906fc8cc78afdb3f1834cc9c7083565e611a8a7d5fe99e
#
# Separate verifier image for the astroid release-evolution bundle.
#
# This project keeps its tests in a separate top-level tests/ tree, outside the package under
# grade, so the fetch stage takes that one directory whole, test.sh replaces it with a single cp,
# and task.toml declares only /app/astroid as an artifact. The solver's test bytes therefore never
# reach this image at all, which makes the no-test-edit red line structurally unreachable rather
# than enforced.
#
# This project is NOT installed as a distribution, for the reason the agent image states: every
# astroid version on an index is the target revision or later. The suite is a package with its own
# __init__.py, so pytest prepends the graded tree's root to sys.path and `import astroid` resolves
# to the submission rather than to an installed answer. The project registers no pytest plugin
# through an entry point and declares no markers, so nothing else depends on the distribution.
#
# Python is 3.13 on Debian trixie, pinned by digest, matching the agent image.

ARG DEBIAN_SNAPSHOT=20261025T000000Z
ARG GIT_VERSION=1:2.47.3-0+deb13u1
ARG CA_CERTIFICATES_VERSION=20250419+deb13u1
ARG BASE_COMMIT=9debe666a837adc042d0f1a0e3b4b04d9d7c3f4e
ARG TARGET_COMMIT=f192c63f854bd03a7b04d098e15b2f123c7e87da
ARG HARBOR_COMMIT="fdba28fc411e47e8765420a1a063b4918fce3def"
ARG VERIFIER_UID=10002
ARG VERIFIER_GID=10002

# ------------------------------------------------------------------------------------------------
# Stage 1: fetch. Produces the base-revision tree and the target-revision test tree.
# ------------------------------------------------------------------------------------------------
FROM --platform=$BUILDPLATFORM python@sha256:2d44738ebf4ce5f63b9d9ea871e9c7cfdc0426f7b0c97cac915fd88ded1d86bb AS fetch

SHELL ["/bin/bash", "-o", "pipefail", "-c"]

ARG DEBIAN_SNAPSHOT
ARG GIT_VERSION
ARG CA_CERTIFICATES_VERSION
ARG BASE_COMMIT
ARG TARGET_COMMIT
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

# The target revision's tests/ tree, and nothing else from that revision. Fetched into a throwaway
# clone so no target-revision SOURCE file can reach the graded tree: the solver must write the
# implementation, and a stray target-revision module would hand it over.
# The fetch runs in a throwaway clone that this same RUN deletes, so a WORKDIR would leave it behind.
# hadolint ignore=DL3003
RUN mkdir -p /fetch-target \
 && cd /fetch-target \
 && git init -q . \
 && git remote add origin https://github.com/pylint-dev/astroid.git \
 && git fetch -q --depth 1 origin "${TARGET_COMMIT}" \
 && git checkout -q FETCH_HEAD \
 && cp -R tests /authoritative-tests \
 && git rev-parse HEAD > /authoritative-tests/.fetched-commit \
 && cd / && rm -rf /fetch-target

# Fails the build rather than the grade if the test tree is empty, lost its layout, or is actually
# the base revision's. The first two anchors are modules the graded sets draw required nodes from;
# the third is the fetched revision itself, so a fetch that resolved the wrong commit fails here
# instead of silently measuring base tests against base source and reporting a no-op as a pass.
RUN test -f /authoritative-tests/test_constraint.py \
 && test -f /authoritative-tests/test_transforms.py \
 && test "$(cat /authoritative-tests/.fetched-commit)" = "${TARGET_COMMIT}" \
 && printf 'authoritative_test_files=%s\n' "$(find /authoritative-tests -name '*test_*.py' | wc -l)" > /authoritative-tests/.tree-info

RUN printf 'base_commit=%s\ntarget_commit=%s\nbuild_platform=%s\ntarget_platform=%s\ntarget_os=%s\ntarget_arch=%s\n' \
      "${BASE_COMMIT}" "${TARGET_COMMIT}" "${BUILDPLATFORM}" "${TARGETPLATFORM}" "${TARGETOS}" "${TARGETARCH}" \
      > /src/.build-info

# ------------------------------------------------------------------------------------------------
# Stage 2: runtime. The image the verifier phase actually runs.
# ------------------------------------------------------------------------------------------------
FROM python@sha256:2d44738ebf4ce5f63b9d9ea871e9c7cfdc0426f7b0c97cac915fd88ded1d86bb AS runtime

SHELL ["/bin/bash", "-o", "pipefail", "-c"]

ARG DEBIAN_SNAPSHOT
ARG GIT_VERSION
ARG CA_CERTIFICATES_VERSION
ARG BASE_COMMIT
ARG TARGET_COMMIT
ARG HARBOR_COMMIT
ARG VERIFIER_UID
ARG VERIFIER_GID

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    LITELLM_LOCAL_MODEL_COST_MAP=True

# git and ca-certificates are build-time requirements of the Reward Kit install below, which
# resolves the pinned Harbor commit. They stay in the shipped layer because removing them is not
# possible within a single stage; the grading toolchain is their only user and the verifier phase
# reaches only the model route task.toml allows.
RUN printf 'deb [check-valid-until=no] http://snapshot.debian.org/archive/debian/%s trixie main\n' "${DEBIAN_SNAPSHOT}" > /etc/apt/sources.list \
 && printf 'deb [check-valid-until=no] http://snapshot.debian.org/archive/debian-security/%s trixie-security main\n' "${DEBIAN_SNAPSHOT}" >> /etc/apt/sources.list \
 && rm -f /etc/apt/sources.list.d/* \
 && apt-get -o Acquire::Check-Valid-Until=false update \
 && apt-get install -y --no-install-recommends \
      "git=${GIT_VERSION}" \
      "ca-certificates=${CA_CERTIFICATES_VERSION}" \
 && rm -rf /var/lib/apt/lists/* /var/log/apt /var/log/dpkg.log

RUN groupadd --gid "${VERIFIER_GID}" verifier \
 && useradd --uid "${VERIFIER_UID}" --gid "${VERIFIER_GID}" --create-home --shell /bin/bash verifier

# Every transitive dependency, including Reward Kit's own, comes from a hash-locked manifest. The
# lock is resolved universally rather than for one platform, because task.toml declares both
# linux/amd64 and linux/arm64 and a single-platform lock would install on only one of them.
#
# litellm is present here and absent from the agent lock. Omitting it does not fail loudly: Reward
# Kit raises inside the judged channel and suppresses the WHOLE reward.json, including the
# deterministic channel that carries nine tenths of the score, and the loss is invisible until a
# grading run.
#
# Every package the agent lock carries is carried here at the same version, so the suite runs
# against an identical test stack on both planes.
COPY requirements.lock.txt /opt/requirements.lock.txt
RUN python -m pip install --require-hashes --no-deps -r /opt/requirements.lock.txt

# Reward Kit at exactly the version the pinned Harbor commit names. That release is not published to
# an index, so it is installed from the Harbor repository at the immutable 40-hex commit the bundle
# pins, with --no-deps because every dependency is already hash-locked above.
RUN python -m pip install --no-deps \
      "harbor-rewardkit @ git+https://github.com/harbor-framework/harbor@${HARBOR_COMMIT}#subdirectory=packages/rewardkit" \
 && python -c "import importlib.metadata as m, sys; v = m.version('harbor-rewardkit'); sys.exit(0 if v == '0.2.4' else 1)"

# The base-revision tree. The declared artifact overlays its own paths on top of this at verify
# time, so anything the solver did not produce is pristine base-revision bytes here.
COPY --from=fetch /src /app

# The target-revision test tree. test.sh replaces /app's copy with this before any test runs. It is
# kept OUTSIDE /app so an uploaded artifact cannot overwrite the thing it is graded against.
COPY --from=fetch /authoritative-tests /opt/authoritative/tests

# The base-revision package tree, kept so test.sh can produce final.diff. Every criterion in
# judge.toml declares that diff as its evidence, and a rubric whose evidence has no producer is
# documentation rather than a channel. The diff is the submitted tree against these bytes.
RUN mkdir -p /opt/pristine \
 && cp -R /app/astroid /opt/pristine/astroid

# Reward Kit reads its criteria and scoring config from /tests. Harbor does not upload this tree
# when the verifier image is built from it, so the bytes are baked here.
COPY . /tests
RUN rm -rf /tests/Dockerfile /tests/.dockerignore /tests/requirements.lock.txt

RUN mkdir -p /logs/verifier /logs/artifacts \
 && chown -R "${VERIFIER_UID}:${VERIFIER_GID}" /app /logs /tests

# Parity with the agent image. The grading plane runs agent-authored code during collection, so a
# setuid-root surface reachable by the verifier uid is an asymmetry with no upside.
RUN find / -xdev -type f \( -perm -4000 -o -perm -2000 \) -exec chmod -s {} + 2>/dev/null; true

WORKDIR /app

LABEL org.opencontainers.image.title="scout release-evolution verifier (astroid)" \
      org.opencontainers.image.description="Separate verifier image: base-revision tree, target-revision tests/ tree, and the pinned Harbor Reward Kit." \
      org.opencontainers.image.source="https://github.com/pylint-dev/astroid" \
      org.opencontainers.image.revision="${BASE_COMMIT}" \
      org.opencontainers.image.licenses="LGPL-2.1-or-later" \
      org.opencontainers.image.base.name="python@sha256:2d44738ebf4ce5f63b9d9ea871e9c7cfdc0426f7b0c97cac915fd88ded1d86bb" \
      org.opencontainers.image.base.digest="sha256:2d44738ebf4ce5f63b9d9ea871e9c7cfdc0426f7b0c97cac915fd88ded1d86bb"

# The image ends on the verifier uid, matching task.toml [verifier].user = "10002:10002", so the
# grader cannot write outside its closure and the final stage holds no root privilege.
USER ${VERIFIER_UID}:${VERIFIER_GID}
