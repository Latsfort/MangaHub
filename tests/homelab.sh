#!/usr/bin/env bash
# Disposable CI runner only. Never use host defaults.
set -euo pipefail
test "${GITHUB_ACTIONS:-}" = true || { echo "CI only"; exit 1; }
tmp=$(mktemp -d)
export CONFIG_DIR="$tmp/config" LIBRARY_DIR="$tmp/library" TLS_DIR="$tmp/tls"
export LAN_IP=127.0.0.1 LAN_PORT=18443 PUID=$(id -u) PGID=$(id -g)
export COMPOSE_FILE=compose.homelab.yaml:compose.imports.yaml COMPOSE_PROJECT_NAME=hubcheck
export IMPORT_DIR="$tmp/external"
mkdir -p "$IMPORT_DIR/Partage/Vague"
export VERSION=ci
mkdir -p "$CONFIG_DIR" "$LIBRARY_DIR/inbox/Atlas/FR/1" "$TLS_DIR"
docker build -t mangahub:ci .
docker build -f Dockerfile.gateway -t mangahub-gateway:ci .
password=$(openssl rand -hex 18)
export LAN_HASH=$(docker run --rm caddy:2-alpine caddy hash-password --plaintext "$password")
trap 'docker compose logs mangahub; docker compose down' EXIT
docker compose config --quiet
docker compose up --wait
test "$(docker compose exec -T mangahub id -u)" = "$PUID"
test "$(docker compose exec -T mangahub id -g)" = "$PGID"
url=https://127.0.0.1:18443/api
docker compose cp gateway:/data/caddy/pki/authorities/local/root.crt "$tmp/ca.pem"
api() { curl --cacert "$tmp/ca.pem" -fsS -u "manga:$password" -H 'Content-Type: application/json' "$@"; }
test "$(curl --cacert "$tmp/ca.pem" -s -o /dev/null -w '%{http_code}' "$url/health")" = 401
uv run python -c "from PIL import Image; import os; Image.new('RGB',(16,20),'red').save(os.environ['LIBRARY_DIR']+'/inbox/Atlas/FR/1/1.png')"
api "$url/follow" -d '{"title":"Atlas","edition":"FR","provider":"local","lang":"fr","auto":true,"minutes":15,"quality":"original"}'
for n in {1..25}; do
  if api "$url/catalog" | grep -q '"status":"done"'; then break; fi
  sleep 1
done
test "$(find "$LIBRARY_DIR/exports" -name '*.cbz' | wc -l)" = 1
file=$(find "$LIBRARY_DIR/exports" -name '*.cbz' -print -quit)
test "$(stat -c '%u:%g:%a' "$file")" = "$PUID:$PGID:640"
unzip -t "$file"
cp "$file" "$IMPORT_DIR/Partage/Vague/1.cbz"
docker inspect "$(docker compose ps -q mangahub)" | jq -e '.[0].Mounts[] | select(.Destination=="/imports" and .RW==false)'
api "$url/imports" -d '{"folder":"Partage","layout":"series","edition":"FR - Externe"}'
api "$url/imports/1/scan" -d '{}' | grep -q '1 importée'
api "$url/catalog" | grep -q 'Vague'
cmp "$file" "$IMPORT_DIR/Partage/Vague/1.cbz"
docker compose down
tar -C "$tmp" -cf "$tmp/copy.tar" config library
mkdir "$tmp/restore"
tar -C "$tmp/restore" -xf "$tmp/copy.tar"
export CONFIG_DIR="$tmp/restore/config" LIBRARY_DIR="$tmp/restore/library"
docker compose up --wait
api "$url/automation" | grep -q 'Atlas'
api "$url/catalog" | grep -q '"status":"done"'
docker stats --no-stream --format '{{.Name}} {{.MemUsage}} {{.CPUPerc}}' $(docker compose ps -q)
