#!/usr/bin/env bash
# Build one app's Docker image, start it and check its home page loads.
# Usage: tools/docker_smoke_test.sh <app folder>
# Extra `docker build` options can go in DOCKER_BUILD_OPTS.
set -euo pipefail

app="${1:?usage: tools/docker_smoke_test.sh <app folder>}"
cd "$(dirname "$0")/.."
image="trivial-things-smoke-$app"
port="$(sed -n 's/^EXPOSE \([0-9]*\).*/\1/p' "$app/Dockerfile" | tail -1)"

# shellcheck disable=SC2086 # DOCKER_BUILD_OPTS holds several options
docker build ${DOCKER_BUILD_OPTS:-} -t "$image" "$app"
container="$(docker run -d -p "127.0.0.1::$port" "$image")"
trap 'docker rm -f "$container" >/dev/null' EXIT

address="$(docker port "$container" "$port/tcp" | head -1)"
for _ in $(seq 30); do
    if curl --noproxy '*' -fsS -o /dev/null --max-time 20 "http://$address/" 2>/dev/null; then
        echo "$app: home page loads"
        exit 0
    fi
    sleep 1
done

echo "$app: home page did not load. Container log:"
docker logs "$container"
exit 1
