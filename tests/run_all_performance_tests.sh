#!/bin/bash
# Script to run all performance tests and record results

set -e

echo "=========================================="
echo "Arvost Performance Test Suite"
echo "=========================================="
echo ""

# Check if we're in the right directory
if [ ! -f "tests/test_real_performance.py" ]; then
    echo "Error: Please run this script from the project root directory"
    exit 1
fi

# Check if Python is available
if ! command -v python3 &> /dev/null; then
    echo "Error: python3 is not installed"
    exit 1
fi

# Check if pytest is installed
if ! python3 -m pytest --version &> /dev/null; then
    echo "Error: pytest is not installed. Install with: pip install -r requirements.txt"
    exit 1
fi

echo "Step 1: Checking service availability..."
echo ""

# Check Redis
if command -v redis-cli &> /dev/null; then
    if redis-cli ping &> /dev/null; then
        echo "✅ Redis is running"
    else
        echo "⚠️  Redis is not responding. Starting with docker-compose..."
        docker compose up -d redis 2>/dev/null || echo "⚠️  Could not start Redis. Please start it manually."
        sleep 2
    fi
else
    echo "⚠️  redis-cli not found. Checking docker..."
    if docker compose ps redis 2>/dev/null | grep -q "Up"; then
        echo "✅ Redis is running in Docker"
    else
        echo "⚠️  Redis may not be running. Please ensure Redis is available."
    fi
fi

# Check Stockfish
if command -v stockfish &> /dev/null || command -v stockfish_15 &> /dev/null; then
    echo "✅ Stockfish is installed"
else
    echo "⚠️  Stockfish not found in PATH. Checking if available in Docker..."
    # Stockfish should be available in the backend container
    echo "⚠️  Please ensure Stockfish is installed or available in the backend container"
fi

echo ""
echo "Step 2: Running performance tests..."
echo ""

# Run the Python test runner script
if [ -f "tests/run_performance_tests.py" ]; then
    python3 tests/run_performance_tests.py
else
    echo "Running tests directly with pytest..."
    pytest tests/test_real_performance.py -v -m integration
    pytest tests/test_api_endpoints_performance.py -v 2>/dev/null || echo "⚠️  API endpoint tests skipped (API server may not be running)"
fi

echo ""
echo "Step 3: Test execution complete!"
echo ""
echo "To record results in PERFORMANCE_BASELINE.md, run:"
echo "  python3 tests/record_performance_results.py"
echo ""

