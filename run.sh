#!/bin/bash

echo "======================================"
echo "  Carbon Footprint Tracker"
echo "======================================"

cd "$(dirname "$0")"

# Use the project venv created by ./setup.sh if there is one
if [ -d "venv" ]; then
    source venv/bin/activate
    PYTHON=python
else
    PYTHON=python3
fi

# Kill any existing instances
pkill -f "uvicorn backend.main" 2>/dev/null
pkill -f "streamlit run frontend" 2>/dev/null
sleep 1

# Start backend
echo "Starting backend..."
$PYTHON -m uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload > backend.log 2>&1 &

# Wait for backend
sleep 3

# Start frontend
echo "Starting frontend..."
echo "Opening at: http://localhost:8501"
echo ""
$PYTHON -m streamlit run frontend/app.py

# Cleanup on exit
pkill -f "uvicorn backend.main" 2>/dev/null
