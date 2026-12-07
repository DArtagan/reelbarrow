#!/usr/bin/env bash
# Starts a built image as the deployment does, with nothing set, and checks
# what the test suite can't: that its command brings the server up, and that
# the server comes up in dry run. The suite, run in the image by
# image-tests.sh, covers the tools.
#
# Usage: image-smoke.sh IMAGE
set -euo pipefail

image=$1

container=$(docker run --detach --publish 127.0.0.1::8000 "$image")
trap 'docker rm --force "$container" >/dev/null' EXIT
port=$(docker port "$container" 8000/tcp | head -n 1 | sed 's/.*://')

health=""
for _ in $(seq 30); do
  if health=$(curl --fail --silent "http://127.0.0.1:${port}/healthz"); then
    break
  fi
  sleep 1
done
if [ -z "$health" ]; then
  echo "image-smoke: /healthz never answered" >&2
  docker logs "$container" >&2
  exit 1
fi

# The library's first protection: an image started with nothing set must not
# be able to change the share.
if [ "$(jq -r .dry_run <<<"$health")" != "true" ]; then
  echo "image-smoke: the image starts with dry run off: $health" >&2
  exit 1
fi

echo "image-smoke: ok"
