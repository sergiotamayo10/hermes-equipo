#!/usr/bin/env bash
# Create or update one person's assistant in the team's Railway account.
#
#   scripts/alta.sh <name> <workspace> [google-client.json]   new project, volume, password, deploy
#   scripts/alta.sh --actualizar <name>                       redeploy the latest commit
#
# Each person gets a separate project "asistente-<name>" with its own /data volume. The code is
# uploaded from the last local commit, so Railway needs no access to GitHub. The Railway link is
# kept per folder, under ALTAS_DIR (default: ../hermes-equipo-altas).
set -euo pipefail

die() { echo "error: $*" >&2; exit 1; }
usage() { sed -n '2,9p' "$0" | sed 's/^# \{0,1\}//'; exit 2; }

repo=$(cd "$(dirname "$0")/.." && pwd)
base=${ALTAS_DIR:-"$repo/../hermes-equipo-altas"}

update=0
if [ "${1:-}" = "--actualizar" ]; then update=1; shift; fi
name=${1:-}
[ -n "$name" ] || usage
[[ "$name" =~ ^[a-z0-9][a-z0-9-]{1,19}$ ]] || die "name must be 2-20 lowercase letters, digits or dashes"
project="asistente-$name"
dir="$base/$name"

export_code() {
  mkdir -p "$dir"
  find "$dir" -mindepth 1 -delete
  git -C "$repo" archive HEAD | tar -x -C "$dir"
}

# Never act on another project: the CLI falls back to a parent folder's link.
# Read the whole status before matching: "railway status | grep -q" closes the pipe early, the CLI
# aborts, and pipefail then reports a good link as missing.
require_link() {
  local status
  status=$(railway status 2>/dev/null) || die "railway status failed in $dir"
  grep -Eq "Project: +$project\$" <<< "$status" || die "$dir is not linked to $project"
}

deploy() {
  require_link
  railway up --service hermes --detach --json
}

if [ "$update" = 1 ]; then
  [ -d "$dir" ] || die "no folder for $name: create it first"
  export_code
  cd "$dir"
  deploy
  exit 0
fi

workspace=${2:-}
client=${3:-}
[ -n "$workspace" ] || usage
[ ! -e "$dir" ] || die "$dir already exists (use --actualizar)"
if [ -n "$client" ]; then
  [ -f "$client" ] || die "no such file: $client"
  client=$(cd "$(dirname "$client")" && pwd)/$(basename "$client")
fi

export_code
cd "$dir"
railway init --name "$project" --workspace "$workspace" --json
require_link
railway add --service hermes --variables "ADMIN_USERNAME=admin" --json
railway service link hermes
python3 -c 'import secrets; print(secrets.token_urlsafe(24), end="")' |
  railway variable set ADMIN_PASSWORD --stdin --service hermes --skip-deploys >/dev/null
if [ -n "$client" ]; then
  railway variable set GOOGLE_OAUTH_CLIENT_JSON --stdin --service hermes --skip-deploys < "$client" >/dev/null
fi
railway volume add --mount-path /data --json
deploy
railway domain --service hermes --json

echo
echo "Listo: $project. La contraseña está en Railway, servicio hermes, variable ADMIN_PASSWORD."
