#!/bin/sh
set -e
uvicorn src.api.main:app --host 127.0.0.1 --port 8000 &
tries=0
until python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')" 2>/dev/null; do
  tries=$((tries+1))
  if [ "$tries" -gt 90 ]; then echo "API did not start"; exit 1; fi
  sleep 2
done
exec streamlit run ui/app.py --server.port 7860 --server.address 0.0.0.0 --server.headless true --server.enableCORS false --server.enableXsrfProtection false