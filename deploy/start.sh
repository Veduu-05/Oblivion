#!/usr/bin/env bash
# Prepares the database, starts the API and then the website. If either stops, so does the container, and the host restarts it.
set -e
root="$(cd "$(dirname "$0")" && pwd)"
export WEB_ORIGIN="${WEB_ORIGIN:-$RENDER_EXTERNAL_URL}"

cd "${API_DIR:-$root/api}"
python -m alembic upgrade head
# One worker, because the limits on sign-ins and questions are counted in memory.
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1 &
api=$!
trap 'kill $(jobs -p) 2>/dev/null; wait; exit 0' TERM INT

# The website waits for the API, so the first visitor after a start doesn't see an error page.
until (exec 3<>/dev/tcp/127.0.0.1/8000) 2>/dev/null; do
  kill -0 "$api" 2>/dev/null || { echo "The API did not start. The reason is in the lines above."; exit 1; }
  sleep 1
done

cd "${WEB_DIR:-$root/web}"
HOSTNAME=0.0.0.0 PORT="${PORT:-3000}" node --max-old-space-size=128 server.js &
wait -n || true
echo "The API or the website stopped, so the container stops too."
kill $(jobs -p) 2>/dev/null || true
exit 1
