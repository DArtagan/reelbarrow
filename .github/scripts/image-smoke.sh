#!/usr/bin/env bash
# Runs a built image the way the deployment does and checks what only the
# image can show: that every tool the code starts is on its PATH, as the
# Debian packages install them, and that the server comes up, in dry run with
# nothing set.
#
# Usage: image-smoke.sh IMAGE
set -euo pipefail

image=$1

# The tools reelbarrow starts: the analysis's readers and the executor's
# mkvpropedit, with an argument each answers without reading a file.
while read -r -a tool; do
  # Only a missing binary fails: a tool's own exit status for a version
  # differs between releases, and isn't what's being checked.
  status=0
  docker run --rm --entrypoint "" "$image" "${tool[@]}" >/dev/null 2>&1 ||
    status=$?
  if [ "$status" -eq 126 ] || [ "$status" -eq 127 ]; then
    echo "image-smoke: ${tool[0]} is missing from the image" >&2
    exit 1
  fi
done <<'EOF'
ffmpeg -version
ffprobe -version
fpcalc -version
lsdvd -V
mkvextract --version
mkvinfo --version
mkvpropedit --version
EOF

docker run --rm "$image" reelbarrow --help >/dev/null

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
