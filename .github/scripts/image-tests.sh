#!/usr/bin/env bash
# Runs the test suite inside a built image, on its Python and the tools its
# Debian packages install, which are not devenv's: the suite starts every tool
# reelbarrow does, so a tool missing from the image, or a version that
# behaves differently, fails a test here.
#
# The checkout is mounted read-only and the dev dependencies installed in the
# container's /tmp, so nothing is written to the checkout and the image is
# used as built.
#
# Usage: image-tests.sh IMAGE (from the checkout's root)
set -euo pipefail

image=$1

docker run --rm \
  --volume "$PWD:/src:ro" \
  --workdir /src \
  --env HOME=/tmp \
  --env UV_PROJECT_ENVIRONMENT=/tmp/venv \
  --env UV_CACHE_DIR=/tmp/uv-cache \
  --env PYTHONDONTWRITEBYTECODE=1 \
  --env HYPOTHESIS_STORAGE_DIRECTORY=/tmp/hypothesis \
  --entrypoint "" \
  "$image" \
  uv run --locked pytest -q -p no:cacheprovider
