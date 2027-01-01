#!/bin/bash

echo "======================================"
echo "  Carbon Footprint Tracker Startup"
echo "======================================"
echo ""

# Check if we're in the right directory
if [ ! -f "backend/main.py" ]; then
    echo "Error: Please run this from the CarbonFootprint-Tracker directory"
    echo "Run: cd /home/user/CarbonFootprint-Tracker"
    exit 1
fi

# Use the project venv created by ./setup.sh if there is one, otherwise python3
if [ -d "venv" ]; then
    source venv/bin/activate
    PYTHON=python
else
    PYTHON=python3
fi

# Fail fast with a clear message instead of a silent backend crash
if ! $PYTHON -c "import uvicorn, streamlit" 2>/dev/null; then
    echo "Error: uvicorn/streamlit are not installed for $($PYTHON -c 'import sys; print(sys.executable)')"
    echo "Run ./setup.sh (or: pip install -r requirements.txt) and try again."
    exit 1
fi

# Kill any existing instances
echo "Stopping any existing instances..."
pkill -f "uvicorn backend.main" 2>/dev/null
pkill -f "streamlit run frontend" 2>/dev/null
sleep 2

# Start backend
echo "Starting backend server..."
$PYTHON -m uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload > backend.log 2>&1 &
BACKEND_PID=$!
echo "  Backend started (PID: $BACKEND_PID)"

# Wait for backend to be ready
echo "Waiting for backend to start..."
for i in {1..10}; do
    if curl -s http://localhost:8000/ > /dev/null 2>&1; then
        echo "  ✓ Backend is ready!"
        break
    fi
    sleep 1
done

# Check if backend is actually running
if ! curl -s http://localhost:8000/ > /dev/null 2>&1; then
    echo "  ✗ Backend failed to start!"
    echo "  Check backend.log for errors"
    exit 1
fi

# Start frontend
echo ""
echo "Starting frontend..."
echo "  Frontend will open at: http://localhost:8501"
echo ""
echo "======================================"
echo "  Press Ctrl+C to stop both services"
echo "======================================"
echo ""

# Run streamlit in foreground
$PYTHON -m streamlit run frontend/app.py

# When streamlit exits, kill backend
echo ""
echo "Shutting down..."
kill $BACKEND_PID 2>/dev/null
echo "Done!"
