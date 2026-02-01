#!/bin/bash
# Script to run performance tests and verify cache hits and response times

set -e

echo "=========================================="
echo "Running Cache Performance Tests"
echo "=========================================="
echo ""

# Check if running in Docker or locally
if [ -f /.dockerenv ] || [ -n "$DOCKER_CONTAINER" ]; then
    echo "Running tests in Docker container..."
    pytest tests/test_cache_performance.py -v --tb=short
else
    echo "Running tests locally..."
    # Check if virtual environment exists
    if [ -d "venv" ]; then
        source venv/bin/activate
    elif [ -d ".venv" ]; then
        source .venv/bin/activate
    fi
    
    pytest tests/test_cache_performance.py -v --tb=short
fi

echo ""
echo "=========================================="
echo "Running Response Time Tests"
echo "=========================================="
echo ""

if [ -f /.dockerenv ] || [ -n "$DOCKER_CONTAINER" ]; then
    pytest tests/test_response_times.py -v --tb=short
else
    if [ -d "venv" ] || [ -d ".venv" ]; then
        pytest tests/test_response_times.py -v --tb=short
    else
        pytest tests/test_response_times.py -v --tb=short
    fi
fi

echo ""
echo "=========================================="
echo "Test Summary"
echo "=========================================="
echo ""
echo "✅ Cache Performance Tests:"
echo "   - Cache hits should be <100ms"
echo "   - Cache misses should be <2s"
echo ""
echo "✅ Response Time Tests:"
echo "   - All responses should be <5s"
echo "   - Concurrent requests should all complete <5s"
echo ""

