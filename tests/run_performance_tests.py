#!/usr/bin/env python3
"""
Script to run real performance tests and record results.

This script runs integration tests with actual Redis and Stockfish services
and records performance measurements to PERFORMANCE_BASELINE.md.

Usage:
    python3 tests/run_performance_tests.py
"""
import subprocess
import sys
import json
import time
from datetime import datetime
from pathlib import Path


def run_tests(test_file: str, test_class: str = None) -> dict:
    """Run pytest tests and capture results."""
    cmd = [
        sys.executable, "-m", "pytest",
        test_file,
        "-v",
        "--tb=short",
        "-m", "integration",
        "--json-report",
        "--json-report-file=/tmp/pytest_report.json"
    ]
    
    if test_class:
        cmd.extend(["-k", test_class])
    
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=300  # 5 minute timeout
        )
        
        # Try to parse JSON report if it exists
        report = {}
        try:
            with open("/tmp/pytest_report.json", "r") as f:
                report = json.load(f)
        except FileNotFoundError:
            pass
        
        return {
            "returncode": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr,
            "report": report
        }
    except subprocess.TimeoutExpired:
        return {
            "returncode": -1,
            "stdout": "",
            "stderr": "Test timeout after 5 minutes",
            "report": {}
        }
    except Exception as e:
        return {
            "returncode": -1,
            "stdout": "",
            "stderr": str(e),
            "report": {}
        }


def extract_performance_metrics(stdout: str) -> dict:
    """Extract performance metrics from test output."""
    metrics = {
        "cache_hit_times": [],
        "cache_miss_times": [],
        "api_response_times": [],
        "concurrent_times": [],
        "high_load_times": []
    }
    
    lines = stdout.split("\n")
    for line in lines:
        # Look for timing information in assertions
        if "took" in line.lower() and "ms" in line.lower():
            # Extract milliseconds
            try:
                parts = line.split("took")
                if len(parts) > 1:
                    time_part = parts[1].split()[0]
                    if "ms" in time_part:
                        ms = float(time_part.replace("ms", "").replace(",", ""))
                        if "cache hit" in line.lower():
                            metrics["cache_hit_times"].append(ms)
                        elif "cache miss" in line.lower():
                            metrics["cache_miss_times"].append(ms)
            except (ValueError, IndexError):
                pass
        
        if "took" in line.lower() and "s" in line.lower() and "ms" not in line.lower():
            # Extract seconds
            try:
                parts = line.split("took")
                if len(parts) > 1:
                    time_part = parts[1].split()[0]
                    if "s" in time_part and "ms" not in time_part:
                        seconds = float(time_part.replace("s", "").replace(",", ""))
                        if "request" in line.lower() or "response" in line.lower():
                            metrics["api_response_times"].append(seconds)
                        elif "concurrent" in line.lower():
                            metrics["concurrent_times"].append(seconds)
                        elif "load" in line.lower():
                            metrics["high_load_times"].append(seconds)
            except (ValueError, IndexError):
                pass
    
    return metrics


def format_performance_results(metrics: dict) -> str:
    """Format performance metrics as markdown table."""
    results = []
    
    # Cache performance
    if metrics["cache_hit_times"]:
        avg_hit = sum(metrics["cache_hit_times"]) / len(metrics["cache_hit_times"])
        max_hit = max(metrics["cache_hit_times"])
        results.append(f"| Cache Hit (single) | <100ms | {avg_hit:.2f}ms (avg), {max_hit:.2f}ms (max) | {'✅' if max_hit < 100 else '❌'} |")
    
    if metrics["cache_miss_times"]:
        avg_miss = sum(metrics["cache_miss_times"]) / len(metrics["cache_miss_times"])
        max_miss = max(metrics["cache_miss_times"])
        results.append(f"| Cache Miss (shallow) | <2000ms | {avg_miss:.2f}ms (avg), {max_miss:.2f}ms (max) | {'✅' if max_miss < 2000 else '❌'} |")
    
    # API response times
    if metrics["api_response_times"]:
        avg_api = sum(metrics["api_response_times"]) / len(metrics["api_response_times"])
        max_api = max(metrics["api_response_times"])
        results.append(f"| Single Request | <5s | {avg_api:.2f}s (avg), {max_api:.2f}s (max) | {'✅' if max_api < 5.0 else '❌'} |")
    
    if metrics["concurrent_times"]:
        avg_conc = sum(metrics["concurrent_times"]) / len(metrics["concurrent_times"])
        max_conc = max(metrics["concurrent_times"])
        results.append(f"| Concurrent (3 requests) | <5s max | {avg_conc:.2f}s (avg), {max_conc:.2f}s (max) | {'✅' if max_conc < 5.0 else '❌'} |")
    
    if metrics["high_load_times"]:
        sorted_times = sorted(metrics["high_load_times"])
        p95 = sorted_times[int(len(sorted_times) * 0.95)] if sorted_times else 0
        avg_load = sum(metrics["high_load_times"]) / len(metrics["high_load_times"])
        max_load = max(metrics["high_load_times"])
        results.append(f"| High Load (10 requests) | <5s max, <3s avg | Max: {max_load:.2f}s, Avg: {avg_load:.2f}s, P95: {p95:.2f}s | {'✅' if max_load < 5.0 and avg_load < 3.0 else '❌'} |")
        results.append(f"| P95 Response Time | <4s | {p95:.2f}s | {'✅' if p95 < 4.0 else '❌'} |")
    
    return "\n".join(results)


def main():
    """Main function to run performance tests and record results."""
    print("=" * 80)
    print("Running Real Performance Tests")
    print("=" * 80)
    print()
    
    # Check if services are available
    print("Checking service availability...")
    try:
        from app.cache.redis_client import redis_client
        from app.core.stockfish_client import stockfish_client
        
        redis_health = redis_client.health_check()
        redis_ok = redis_health.get("status") == "healthy"
        
        stockfish_ok = stockfish_client.engine is not None
        
        if not redis_ok:
            print("❌ Redis is not available")
            sys.exit(1)
        if not stockfish_ok:
            print("❌ Stockfish is not available")
            sys.exit(1)
        
        print("✅ Redis: Available")
        print("✅ Stockfish: Available")
        print()
    except Exception as e:
        print(f"❌ Error checking services: {e}")
        print("Please ensure Redis and Stockfish are running")
        sys.exit(1)
    
    # Run real cache performance tests
    print("Running real cache performance tests...")
    cache_results = run_tests("tests/test_real_performance.py", "TestRealCachePerformance")
    
    if cache_results["returncode"] != 0:
        print(f"⚠️  Cache performance tests failed or were skipped")
        print(cache_results["stderr"])
    else:
        print("✅ Cache performance tests completed")
    
    print()
    
    # Run real response time tests
    print("Running real response time tests...")
    response_results = run_tests("tests/test_real_performance.py", "TestRealResponseTimes")
    
    if response_results["returncode"] != 0:
        print(f"⚠️  Response time tests failed or were skipped")
        print(response_results["stderr"])
    else:
        print("✅ Response time tests completed")
    
    print()
    
    # Run API endpoint tests
    print("Running API endpoint performance tests...")
    api_results = run_tests("tests/test_api_endpoints_performance.py")
    
    if api_results["returncode"] != 0:
        print(f"⚠️  API endpoint tests failed or were skipped")
        print(api_results["stderr"])
    else:
        print("✅ API endpoint tests completed")
    
    print()
    
    # Extract metrics
    all_stdout = cache_results["stdout"] + "\n" + response_results["stdout"] + "\n" + api_results["stdout"]
    metrics = extract_performance_metrics(all_stdout)
    
    # Generate results summary
    print("=" * 80)
    print("Performance Test Results Summary")
    print("=" * 80)
    print()
    
    results_table = format_performance_results(metrics)
    if results_table:
        print(results_table)
    else:
        print("⚠️  Could not extract performance metrics from test output")
        print("\nFull test output:")
        print(all_stdout)
    
    print()
    print("=" * 80)
    print("Test execution complete!")
    print("=" * 80)
    print()
    print("To record these results in PERFORMANCE_BASELINE.md, run:")
    print("  python3 tests/record_performance_results.py")


if __name__ == "__main__":
    main()

