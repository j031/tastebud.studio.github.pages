#!/usr/bin/env bash
# Serve the Jekyll site locally in Docker, matching the .devcontainer image.
#
# Usage:
#   scripts/serve.sh              # livereload + drafts on http://localhost:4000
#   scripts/serve.sh --no-drafts  # published posts only
#   scripts/serve.sh --build      # one-off build into docs/_site, no server
#
# Requires Docker Desktop running. The repo is bind-mounted at /srv/jekyll, so
# edits on the host are picked up without rebuilding the image.

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
IMAGE="mcr.microsoft.com/devcontainers/jekyll:latest"
BUNDLER_VERSION="4.0.8" # must match BUNDLED WITH in docs/Gemfile.lock

DRAFTS="--drafts"
MODE="serve"
for arg in "$@"; do
  case "$arg" in
    --no-drafts) DRAFTS="" ;;
    --build) MODE="build" ;;
    -h|--help) sed -n '2,11p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "unknown argument: $arg" >&2; exit 2 ;;
  esac
done

if ! command -v docker >/dev/null 2>&1; then
  for candidate in "$HOME/.docker/bin" "/Applications/Docker.app/Contents/Resources/bin"; do
    if [ -x "$candidate/docker" ]; then
      PATH="$candidate:$PATH"
      break
    fi
  done
fi

if ! command -v docker >/dev/null 2>&1; then
  echo "docker CLI not found. Start Docker Desktop, or add ~/.docker/bin to PATH." >&2
  exit 1
fi

if ! docker info >/dev/null 2>&1; then
  echo "Docker daemon not reachable. Is Docker Desktop running?" >&2
  exit 1
fi

# The lockfile pins Bundler 4.0.8; install it if the image ships an older one.
PREP="gem list -i bundler -v ${BUNDLER_VERSION} >/dev/null 2>&1 || gem install bundler -v ${BUNDLER_VERSION} --no-document; bundle _${BUNDLER_VERSION}_ install"

if [ "$MODE" = "build" ]; then
  exec docker run --rm \
    -v "$REPO_ROOT/docs:/srv/jekyll" \
    -w /srv/jekyll \
    "$IMAGE" \
    bash -lc "$PREP && bundle _${BUNDLER_VERSION}_ exec jekyll build ${DRAFTS}"
fi

# -it only when attached to a terminal; otherwise Docker refuses to start.
TTY_FLAGS=""
if [ -t 0 ] && [ -t 1 ]; then
  TTY_FLAGS="-it"
fi

exec docker run --rm $TTY_FLAGS \
  -v "$REPO_ROOT/docs:/srv/jekyll" \
  -w /srv/jekyll \
  -p 4000:4000 \
  -p 35729:35729 \
  "$IMAGE" \
  bash -lc "$PREP && bundle _${BUNDLER_VERSION}_ exec jekyll serve --host 0.0.0.0 --livereload ${DRAFTS}"
