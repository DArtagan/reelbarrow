#!/usr/bin/env bash
# Runs a built image's own command as the deployment does, and checks what the
# test suite can't: that the command is `reelbarrow file`, that it runs over a
# manifest and exits 0, and that with nothing set but the two keys it is in
# dry run. The suite, run in the image by image-tests.sh, covers the rest.
#
# The share is one manifest, the `failed-before-any-folder` fixture's: a
# failed job that left nothing, so its plan asks no service, and the run needs
# no network, which it is given none of.
#
# Usage: image-smoke.sh IMAGE (from the checkout's root)
set -euo pipefail

image=$1
fixture=tests/fixtures/failed-before-any-folder/reelbarrow.json

share=$(mktemp -d)
trap 'rm -rf "$share"' EXIT
manifests="$share/import/automatic-ripping-machine/manifests"
mkdir -p "$manifests"
name=$(jq -r '.manifest | "manifest-\(.source)-\(.id).json"' "$fixture")
jq .manifest "$fixture" >"$manifests/$name"
# The image runs as uid 1000, which the runner's own files may not be.
chmod -R a+rX "$share"

status=0
output=$(docker run --rm --network none \
  --volume "$share:/video:ro" \
  --env REELBARROW_TMDB_TOKEN=not-a-token \
  --env REELBARROW_FANART_KEY=not-a-key \
  "$image" 2>&1) || status=$?

if [ "$status" -ne 0 ]; then
  echo "image-smoke: the image's command exited $status:" >&2
  echo "$output" >&2
  exit 1
fi

# The library's first protection: an image run with nothing set must not be
# able to change the share.
first=$(head -n 1 <<<"$output")
if [ "$first" != "Dry run: every change is refused." ]; then
  echo "image-smoke: the run isn't in dry run, its first line: $first" >&2
  echo "$output" >&2
  exit 1
fi

echo "image-smoke: ok"
