#!/bin/bash
# Start the system for a demo: double-click this file in Finder.
# 1. resets the demo data, 2. starts the server, 3. opens the browser.
# Press Ctrl+C in this window to stop the server.

cd "$(dirname "$0")"

if [ ! -d venv ]; then
  echo "First start: creating the virtual environment (about 1 minute)..."
  python3 -m venv venv
  ./venv/bin/pip install -q -r requirements.txt
fi

if [ ! -f ml/models/model.pkl ]; then
  ./venv/bin/python ml/train_model.py
fi

./venv/bin/python scripts/init_db.py

PORT=5001
( sleep 2 && open "http://127.0.0.1:$PORT" ) &
echo "Server running at http://127.0.0.1:$PORT  (Ctrl+C to stop)"
PORT=$PORT ./venv/bin/python run.py
