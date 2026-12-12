#!/usr/bin/env bash
# Pornire DineMatch (WSL / Linux)
set -e
cd "$(dirname "$0")"

VENV="venv"
if [ ! -x "$VENV/bin/python" ]; then
  echo "Creez mediul virtual ($VENV)..."
  python3 -m venv "$VENV" || { echo "Rulează: sudo apt install python3-venv"; exit 1; }
fi

# Instalează doar dacă lipsește ceva din requirements.txt
if ! "$VENV/bin/python" -c "import flask, recombee_api_client" 2>/dev/null; then
  echo "Instalez dependențele..."
  "$VENV/bin/pip" install -r requirements.txt
fi

exec "$VENV/bin/python" server.py
