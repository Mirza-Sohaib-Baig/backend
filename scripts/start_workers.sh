#!/bin/bash
# Bash script to start RQ workers
# Usage: ./scripts/start_workers.sh [queue_name]
# If no queue name provided, starts workers for all queues

set -e

QUEUE_NAME="${1:-}"

echo "========================================"
echo "Starting RQ Workers"
echo "========================================"
echo ""

# Check if Redis is accessible
echo "Checking Redis connection..."
if ! python -c "import redis; r = redis.Redis(host='localhost', port=6379, db=0); r.ping(); print('OK')" 2>/dev/null; then
    echo "ERROR: Cannot connect to Redis!"
    echo "Please ensure Redis is running:"
    echo "  - On Linux: sudo systemctl start redis"
    echo "  - On macOS: brew services start redis"
    exit 1
fi
echo "✓ Redis connection OK"
echo ""

# Determine which queues to start
if [ -n "$QUEUE_NAME" ]; then
    QUEUES=("$QUEUE_NAME")
    echo "Starting worker for queue: $QUEUE_NAME"
else
    QUEUES=("fannie_mae" "housingwire" "reggora")
    echo "Starting workers for all queues:"
    echo "  - fannie_mae"
    echo "  - housingwire"
    echo "  - reggora"
fi

echo ""

# Start workers in background
PIDS=()
for queue in "${QUEUES[@]}"; do
    echo "Starting worker for queue: $queue..."
    python -m app.workers.worker "$queue" &
    PID=$!
    PIDS+=($PID)
    echo "  ✓ Worker started (PID: $PID)"
    sleep 1
done

echo ""
echo "========================================"
echo "Workers Started Successfully!"
echo "========================================"
echo ""
echo "Workers are now processing jobs from the queue."
echo "Check logs/scraper.log for execution logs."
echo ""
echo "To stop workers, press Ctrl+C"
echo ""

# Function to cleanup on exit
cleanup() {
    echo ""
    echo "Stopping workers..."
    for pid in "${PIDS[@]}"; do
        if kill -0 "$pid" 2>/dev/null; then
            kill "$pid" 2>/dev/null || true
        fi
    done
    echo "Workers stopped."
    exit 0
}

# Trap Ctrl+C
trap cleanup INT TERM

# Wait for all background processes
wait











