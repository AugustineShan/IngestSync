#!/bin/bash

# Kill any existing process on port 8765
PID=$(lsof -ti:8765 2>/dev/null)
if [ -n "$PID" ]; then
    echo "Killing existing process $PID on port 8765..."
    kill -9 $PID 2>/dev/null
fi

echo "========================================"
echo "  IngestSync  http://localhost:8765"
echo "========================================"
echo ""
open http://localhost:8765 2>/dev/null || xdg-open http://localhost:8765 2>/dev/null
python3 -m uvicorn main:app --reload --port 8765
