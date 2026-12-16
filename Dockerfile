FROM ghcr.io/astral-sh/uv:0.13 AS uv

FROM docker.io/library/python:3.13-slim

# Unpinned: Debian drops a package's old version from the archive on an update,
# so a pinned one stops building. The base image's tag fixes the release.
# hadolint ignore=DL3008
RUN apt-get update \
  && apt-get install -y --no-install-recommends ffmpeg libchromaprint-tools lsdvd mkvtoolnix \
  && rm -rf /var/lib/apt/lists/*

COPY --from=uv /uv /usr/local/bin/uv

ENV UV_COMPILE_BYTECODE=1 \
  UV_LINK_MODE=copy \
  UV_PROJECT_ENVIRONMENT=/opt/venv \
  PATH=/opt/venv/bin:$PATH

WORKDIR /app

# Dependencies in their own layer, so a source change does not reinstall them.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

COPY src ./src
RUN uv sync --locked --no-dev --no-editable

# Owned by the runtime user, so a named volume mounted here inherits that
# ownership. Kubernetes can fix ownership with fsGroup; Compose cannot.
RUN mkdir /data && chown 1000:1000 /data

USER 1000:1000
# One run over every manifest, then it exits: started on a schedule, by a
# CronJob or a timer.
CMD ["reelbarrow", "file"]
