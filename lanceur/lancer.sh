#!/bin/bash
# Ouvre l'app de facturation d'Oumami Records : la démarre en arrière-plan si elle ne tourne pas,
# la redémarre si son code a changé depuis, puis l'ouvre dans le navigateur.
# Appelé par l'icône « Facturation Oumami » et par Facturation.command.
DEPOT="$(cd "$(dirname "$0")/.." && pwd)"
PORT=5170
URL="http://localhost:$PORT"
JOURNAL="$HOME/Library/Logs/Oumami Facturation.log"
REPERE="$DEPOT/lanceur/.demarree"

pid=$(lsof -t -iTCP:$PORT -sTCP:LISTEN 2>/dev/null | head -1)
if [ -n "$pid" ] && [ -f "$REPERE" ] && [ -n "$(find "$DEPOT/facturation" -type f -newer "$REPERE" 2>/dev/null | head -1)" ]; then
  kill "$pid"
  for i in $(seq 1 20); do lsof -iTCP:$PORT -sTCP:LISTEN >/dev/null 2>&1 || break; sleep 0.25; done
  pid=""
fi
if [ -z "$pid" ]; then
  cd "$DEPOT" || exit 1
  touch "$REPERE"
  nohup "$HOME/.local/bin/uv" run flask --app "facturation.app:app_par_defaut()" run --port $PORT --without-threads \
    >>"$JOURNAL" 2>&1 &
  for i in $(seq 1 80); do curl -s -o /dev/null "$URL" && break; sleep 0.25; done
fi
open "$URL"
