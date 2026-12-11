#!/usr/bin/env bash
# One command to run the FridgeGraph demo: SQLite + the committed Relate store.
# Needs Python 3.10+ and Node 18+. No Docker, no OpenAI key required.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$(pwd)"
PYTHON="${PYTHON:-python3}"

echo "==> Backend: virtualenv and dependencies"
cd "$ROOT/backend"
[ -d .venv ] || "$PYTHON" -m venv .venv
.venv/bin/pip install -q --upgrade pip
.venv/bin/pip install -q -r requirements.txt

if [ ! -f .env ]; then
  echo "==> Creating backend/.env (SQLite, no OpenAI key: offline graph mode)"
  SECRET="$(.venv/bin/python -c 'import secrets; print(secrets.token_urlsafe(50))')"
  cat > .env <<ENV
DJANGO_SECRET_KEY=$SECRET
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
# Optional: add a key to let the AI write recipes (the graph still checks them).
OPENAI_API_KEY=
OPENAI_MODEL=gpt-4o-mini
ENV
fi

# The demo always uses SQLite and the committed single-file store.
export DB_ENGINE="${DB_ENGINE:-sqlite}"
export RELATE_STORE_PATH="${DEMO_STORE_PATH:-data/kitchen.rl}"

echo "==> Database migrations (SQLite: backend/db.sqlite3)"
.venv/bin/python manage.py migrate -v 0
echo "==> Relate store: shared knowledge (idempotent)"
.venv/bin/python manage.py seed_graph
echo "==> Demo user, products (dates relative to today), people, history"
.venv/bin/python manage.py seed_demo

echo "==> Frontend: dependencies"
cd "$ROOT/frontend"
[ -d node_modules ] || npm install --silent

# The backend only allows the frontend at port 5173 (CORS). If Vite silently moved to 5174,
# login would fail with "Load failed", so both ports must be free and Vite must not move.
port_busy() {
  "$ROOT/backend/.venv/bin/python" - "$1" <<'PY'
import socket, sys
s = socket.socket()
try:
    s.bind(("127.0.0.1", int(sys.argv[1])))
except OSError:
    sys.exit(0)
finally:
    s.close()
sys.exit(1)
PY
}
for PORT in 8000 5173; do
  if port_busy "$PORT"; then
    echo
    echo "ERROR: port $PORT is already in use (another FridgeGraph or Vite/Django server?)."
    echo "       Stop it first, for example:  lsof -nP -iTCP:$PORT -sTCP:LISTEN   then   kill <PID>"
    exit 1
  fi
done

API_URL="${VITE_API_URL:-http://localhost:8000}"
# Our VITE_API_URL is exported to Vite and wins over .env files; still warn so nobody is surprised
# when running "npm run dev" by hand later.
for ENV_FILE in "$ROOT/frontend/.env.local" "$ROOT/frontend/.env"; do
  if [ -f "$ENV_FILE" ]; then
    FILE_URL="$(grep -E '^VITE_API_URL=' "$ENV_FILE" | tail -1 | cut -d= -f2- | tr -d '"'"'"' ')"
    if [ -n "$FILE_URL" ] && [ "$FILE_URL" != "$API_URL" ]; then
      echo "WARNING: $(basename "$ENV_FILE") sets VITE_API_URL=$FILE_URL; this demo uses $API_URL."
      echo "         (Plain 'npm run dev' would use $FILE_URL. Fix or remove that line if login fails.)"
    fi
  fi
done

echo
echo "Open http://localhost:5173 and log in as demo / demo12345"
echo "Press Ctrl+C to stop both servers."
echo

cd "$ROOT/backend"
.venv/bin/python manage.py runserver 127.0.0.1:8000 &
BACKEND_PID=$!
trap 'kill $BACKEND_PID 2>/dev/null || true' EXIT INT TERM
cd "$ROOT/frontend"
VITE_API_URL="$API_URL" npm run dev -- --host 127.0.0.1 --port 5173 --strictPort
