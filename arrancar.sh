#!/usr/bin/env bash
# Arranca o Social MCP + interface web SEM Docker (para testar rapidamente).
# Uso:  bash arrancar.sh
# Requer apenas Python 3.10+ instalado.
set -euo pipefail
cd "$(dirname "$0")"

verde() { printf '\033[32m%s\033[0m\n' "$*"; }
verm()  { printf '\033[31m%s\033[0m\n' "$*"; }

if [ ! -f .env ]; then
  verm "Falta o ficheiro .env"
  echo
  echo "Faça assim:"
  echo "  cp .env.example .env"
  echo "  nano .env      # preencher META_ACCESS_TOKEN, IG_USER_ID, FB_PAGE_ID, PUBLIC_BASE_URL"
  exit 1
fi

# Ler o .env para validar os campos obrigatórios (sem imprimir segredos)
set -a; . ./.env; set +a
falta=0
for v in META_ACCESS_TOKEN IG_USER_ID FB_PAGE_ID; do
  if [ -z "${!v:-}" ]; then verm "Falta $v no .env"; falta=1; fi
done
if [ "$falta" = "1" ]; then exit 1; fi
if [ -z "${PUBLIC_BASE_URL:-}" ]; then
  verm "Falta PUBLIC_BASE_URL no .env (o Instagram precisa de um URL HTTPS público)."
  exit 1
fi

mkdir -p data/images data/public data/posted data/scheduler

if [ ! -d .venv ]; then
  verde "→ A criar ambiente Python (só na primeira vez)…"
  python3 -m venv .venv
fi
# shellcheck disable=SC1091
. .venv/bin/activate

if [ ! -f .venv/.instalado ] || [ requirements.txt -nt .venv/.instalado ]; then
  verde "→ A instalar dependências…"
  pip install -q --upgrade pip
  pip install -q -r requirements.txt
  touch .venv/.instalado
fi

export DATA_DIR="$PWD/data"
export SCHEDULER_DB="$PWD/data/scheduler/scheduled.db"
export SCHEDULER_TZ="${SCHEDULER_TZ:-Europe/Lisbon}"
export MCP_TRANSPORT="${MCP_TRANSPORT:-streamable-http}"
export UI_ENABLED="${UI_ENABLED:-true}"
export UI_PORT="${UI_PORT:-3225}"

echo
verde "Interface web:  http://localhost:${UI_PORT}"
verde "Servidor MCP:   http://localhost:${MCP_PORT:-3224}/mcp"
echo "Pasta de entrada: $PWD/data/images"
echo "Ctrl+C para parar."
echo

exec python -u server.py
