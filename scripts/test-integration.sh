#!/usr/bin/env bash
# Run PostgreSQL integration tests using Docker Compose.
#
# Usage:
#   ./scripts/test-integration.sh
#
# Requires: Docker Compose, Python 3.12+ with the API venv activated.

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$REPO_ROOT"

POSTGRES_TEST_URL="postgresql+psycopg://network_compass:network_compass_local@localhost:5432/network_compass"

cleanup() {
  echo "--- Stopping Docker Compose ---"
  docker compose down -v
}
trap cleanup EXIT

echo "--- Starting PostgreSQL via Docker Compose ---"
docker compose up -d db

echo "--- Waiting for PostgreSQL to be healthy ---"
until docker compose exec -T db pg_isready -U network_compass -d network_compass >/dev/null 2>&1; do
  sleep 2
done
echo "PostgreSQL is ready."

echo "--- Running integration tests ---"
cd services/api
POSTGRES_TEST_URL="$POSTGRES_TEST_URL" \
  python -m pytest tests/integration/ -m integration -v

echo "--- Integration tests passed ---"
