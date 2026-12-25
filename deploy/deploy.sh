#!/usr/bin/env bash
set -euo pipefail

prefix=${1:?Image prefix required}
tag=${2:?Image tag required}
[[ "$prefix" =~ ^ghcr\.io/[a-z0-9_.-]+/[a-z0-9_.-]+$ ]] || { echo "Invalid image prefix" >&2; exit 1; }
[[ "$tag" =~ ^sha-[a-f0-9]{40}$ ]] || { echo "Invalid image tag" >&2; exit 1; }

cd /opt/lensos
export LENSOS_IMAGE_PREFIX="$prefix" LENSOS_IMAGE_TAG="$tag"
compose=(docker compose --env-file .env -f compose.production.yml)
previous_tag=""
if [[ -f .deployed-tag ]]; then previous_tag=$(cat .deployed-tag); fi

"${compose[@]}" pull
"${compose[@]}" run --rm migrate
if ! "${compose[@]}" up -d --wait --wait-timeout 300; then
    echo "Deployment failed. Inspect service logs and database migration compatibility." >&2
    if [[ "$previous_tag" =~ ^sha-[a-f0-9]{40}$ ]]; then
        export LENSOS_IMAGE_TAG="$previous_tag"
        "${compose[@]}" up -d --wait --wait-timeout 300 || true
    fi
    exit 1
fi
printf '%s\n' "$tag" > .deployed-tag
