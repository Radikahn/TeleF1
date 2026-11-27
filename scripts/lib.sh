# Shared helpers for the shell scripts. Source this file; don't run it.
# psql runs inside the database container, so no local PostgreSQL client is needed.

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

# psql against a database (default: f1). Reads SQL from stdin or takes -c/-f arguments.
psql_db() {
  local db="${PGDATABASE_TARGET:-f1}"
  docker compose exec -T -e PGOPTIONS='-c client_min_messages=warning' db \
    psql -U f1 -d "$db" -X -q -v ON_ERROR_STOP=1 "$@"
}

# psql against the maintenance database, for CREATE/DROP DATABASE.
psql_admin() {
  PGDATABASE_TARGET=postgres psql_db "$@"
}

wait_for_db() {
  for _ in $(seq 1 60); do
    if docker compose exec -T db pg_isready -U f1 -d postgres >/dev/null 2>&1; then
      return 0
    fi
    sleep 1
  done
  echo "PostgreSQL did not become ready. Is 'docker compose up -d' running?" >&2
  return 1
}

sha256() {
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum "$1" | awk '{print $1}'
  else
    shasum -a 256 "$1" | awk '{print $1}'
  fi
}
