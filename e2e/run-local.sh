#!/usr/bin/env bash
# Run the browser tests on your computer, against a fresh copy of the app.
#   bash e2e/run-local.sh            (from the project folder)
# It builds the frontend, starts the backend on port 8000 with a throw-away database
# and the demo data, runs the tests, then stops the backend again.
set -e
cd "$(dirname "$0")/.."
ROOT="$(pwd)"
DB="$ROOT/e2e/e2e.db"

echo "1/4 Building the frontend..."
(cd frontend && npx ng build > /dev/null)
rm -rf backend/static && cp -r frontend/dist/frontend/browser backend/static

echo "2/4 Preparing a fresh database with demo data..."
rm -f "$DB"
cd backend
export DATABASE_URL="sqlite:///$DB"
.venv/bin/alembic upgrade head > /dev/null 2>&1
.venv/bin/python -m app.seed > /dev/null

echo "3/4 Starting the app on http://localhost:8000 ..."
RECURRING_CHECK_HOURS=0 .venv/bin/uvicorn app.main:app --port 8000 > "$ROOT/e2e/server.log" 2>&1 &
SERVER=$!
trap 'kill $SERVER 2>/dev/null; rm -rf "$ROOT/backend/static" "$DB"' EXIT
for _ in $(seq 1 30); do curl -sf http://localhost:8000/api/health > /dev/null && break; sleep 1; done

echo "4/4 Running the browser tests..."
cd "$ROOT/e2e"
"${PYTHON:-$ROOT/backend/.venv/bin/python}" -m pytest "$@"
