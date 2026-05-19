#!/usr/bin/env bash
set -euo pipefail

BASE="${BASE:-http://127.0.0.1:8000}"

if [ ! -f .env ]; then
  echo "Error: .env not found. Run 'ansible-playbook ansible/up.yaml' first." >&2
  exit 1
fi

_token() {
  local user pass
  user="$(grep ^ROLLER_ADMIN_USERNAME .env | cut -d= -f2)"
  pass="$(grep ^ROLLER_ADMIN_PASSWORD .env | cut -d= -f2)"
  curl -sSf -X POST "$BASE/auth/login" \
    -H 'Content-Type: application/json' \
    -d "{\"username\":\"$user\",\"password\":\"$pass\"}" | jq -r .access_token
}

cmd="${1:-}"; shift || true

case "$cmd" in
  token)
    _token
    ;;
  run)
    target="${1:?usage: run <target> <role>}"
    role="${2:?usage: run <target> <role>}"
    curl -sSf -X POST "$BASE/run" \
      -H "Authorization: Bearer $(_token)" \
      -H 'Content-Type: application/json' \
      -d "{\"target_name\":\"$target\",\"role_name\":\"$role\"}" | jq -r .id
    ;;
  logs)
    run_id="${1:?usage: logs <run_id>}"
    curl -sSf "$BASE/logs?run_id=$run_id" \
      -H "Authorization: Bearer $(_token)" | jq -r '.[].line'
    ;;
  status)
    path="status${1:+/$1}"
    curl -sSf "$BASE/$path" \
      -H "Authorization: Bearer $(_token)" | jq
    ;;
  *)
    echo "usage: $0 {token | run <target> <role> | logs <run_id> | status [run_id]}" >&2
    exit 2
    ;;
esac
