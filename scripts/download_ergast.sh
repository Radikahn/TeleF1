#!/usr/bin/env bash
# Download the Ergast F1 PostgreSQL dump (data through the end of 2023) at a pinned commit
# and verify checksums. Safe to re-run: existing files that match are kept.
set -euo pipefail
source "$(dirname "$0")/lib.sh"

REPO="svenvc/f1-mrd-database-psql"
COMMIT="04c19c563a4f6f711c6fb25e57f079f2c0771a5d"   # 2024-11-06, final 2023-season dump
DEST="data/raw/ergast"

# file  sha256
FILES=(
  "f1db_dump.sql.bz2 9dbacb19256ccb33c57894957b5c8035afa4bac50150ae332c5963c53a95f040"
  "f1db_constraints.sql cc59198a005c71bfe709124e21c91c685b346a3659386ef9f6d9fa2de4b5ad0b"
)

mkdir -p "$DEST"
for entry in "${FILES[@]}"; do
  read -r name expected <<<"$entry"
  path="$DEST/$name"
  if [[ -f "$path" && "$(sha256 "$path")" == "$expected" ]]; then
    echo "ok       $path"
    continue
  fi
  echo "fetch    $path"
  curl -fsSL -o "$path.tmp" "https://raw.githubusercontent.com/$REPO/$COMMIT/$name"
  actual="$(sha256 "$path.tmp")"
  if [[ "$actual" != "$expected" ]]; then
    rm -f "$path.tmp"
    echo "checksum mismatch for $name: expected $expected, got $actual" >&2
    exit 1
  fi
  mv "$path.tmp" "$path"
done
