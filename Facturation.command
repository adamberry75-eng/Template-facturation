#!/bin/zsh
# Double-clic : lance l'app de facturation d'Oumami Records et l'ouvre dans le navigateur.
cd "$(dirname "$0")"
PORT=5170
if ! lsof -iTCP:$PORT -sTCP:LISTEN >/dev/null 2>&1; then
  ~/.local/bin/uv run flask --app "facturation.app:app_par_defaut()" run --port $PORT --without-threads &
  for i in {1..60}; do curl -s "http://localhost:$PORT" >/dev/null && break; sleep 0.25; done
fi
open "http://localhost:$PORT"
echo "L'app de facturation tourne. Fermer cette fenêtre l'arrête."
wait
