#!/usr/bin/env python3
"""
Script to record performance test results in PERFORMANCE_BASELINE.md.

This script reads test output and appends results to the performance baseline document.

Usage:
    python3 tests/record_performance_results.py
    # Or with custom results:
    python3 tests/record_performance_results.py --results-file /path/to/results.json
"""
import json
import sys
import argparse
from datetime import datetime
from pathlib import Path


def read_test_output() -> str:
    """Read test output from stdin or recent pytest run."""
    # Try to read from stdin if available
    import select
    if select.select([sys.stdin], [], [], 0)[0]:
        return sys.stdin.read()
    
    # Otherwise, prompt for manual input or use default
    return ""


def parse_test_results(output: str) -> dict:
    """Parse test output to extract performance metrics."""
    metrics = {
        "cache_hits": [],
        "cache_misses_shallow": [],
        "cache_misses_default": [],
        "single_requests": [],
        "concurrent_requests": [],
        "high_load_requests": [],
        "p95_times": []
    }
    
    lines = output.split("\n")
    for line in lines:
        line_lower = line.lower()
        
        # Extract cache hit times (in ms)
        if "cache hit" in line_lower and "took" in line_lower:
            try:
                parts = line.split("took")
                if len(parts) > 1:
                    time_str = parts[1].split()[0]
                    if "ms" in time_str:
                        ms = float(time_str.replace("ms", "").replace(",", ""))
                        metrics["cache_hits"].append(ms)
            except (ValueError, IndexError):
                pass
        
        # Extract cache miss times (in ms)
        if "cache miss" in line_lower and "took" in line_lower:
            try:
                parts = line.split("took")
                if len(parts) > 1:
                    time_str = parts[1].split()[0]
                    if "ms" in time_str:
                        ms = float(time_str.replace("ms", "").replace(",", ""))
                        if "shallow" in line_lower:
                            metrics["cache_misses_shallow"].append(ms)
                        elif "default" in line_lower:
                            metrics["cache_misses_default"].append(ms)
                        else:
                            metrics["cache_misses_shallow"].append(ms)
            except (ValueError, IndexError):
                pass
        
        # Extract API response times (in seconds)
        if ("request" in line_lower or "response" in line_lower) and "took" in line_lower:
            try:
                parts = line.split("took")
                if len(parts) > 1:
                    time_str = parts[1].split()[0]
                    if "s" in time_str and "ms" not in time_str:
                        seconds = float(time_str.replace("s", "").replace(",", ""))
                        if "concurrent" in line_lower:
                            metrics["concurrent_requests"].append(seconds)
                        elif "load" in line_lower or "high" in line_lower:
                            metrics["high_load_requests"].append(seconds)
                        else:
                            metrics["single_requests"].append(seconds)
            except (ValueError, IndexError):
                pass
    
    return metrics


def calculate_statistics(times: list) -> dict:
    """Calculate statistics for a list of times."""
    if not times:
        return {}
    
    sorted_times = sorted(times)
    n = len(times)
    
    return {
        "min": min(times),
        "max": max(times),
        "avg": sum(times) / n,
        "p50": sorted_times[n // 2] if n > 0 else 0,
        "p95": sorted_times[int(n * 0.95)] if n > 0 else 0,
        "p99": sorted_times[int(n * 0.99)] if n > 0 else 0,
        "count": n
    }


def format_results_section(metrics: dict) -> str:
    """Format performance metrics as markdown section."""
    lines = []
    lines.append(f"### Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append("")
    
    # Cache Performance
    lines.append("#### Cache Performance")
    lines.append("")
    lines.append("| Test | Target | Actual | Status |")
    lines.append("|------|--------|--------|--------|")
    
    if metrics["cache_hits"]:
        stats = calculate_statistics(metrics["cache_hits"])
        status = "✅" if stats["max"] < 100 else "❌"
        lines.append(f"| Cache Hit (single) | <100ms | {stats['max']:.2f}ms (max), {stats['avg']:.2f}ms (avg) | {status} |")
    
    if metrics["cache_misses_shallow"]:
        stats = calculate_statistics(metrics["cache_misses_shallow"])
        status = "✅" if stats["max"] < 2000 else "❌"
        lines.append(f"| Cache Miss (shallow) | <2000ms | {stats['max']:.2f}ms (max), {stats['avg']:.2f}ms (avg) | {status} |")
    
    if metrics["cache_misses_default"]:
        stats = calculate_statistics(metrics["cache_misses_default"])
        status = "✅" if stats["max"] < 5000 else "❌"
        lines.append(f"| Cache Miss (default) | <5000ms | {stats['max']:.2f}ms (max), {stats['avg']:.2f}ms (avg) | {status} |")
    
    lines.append("")
    
    # API Response Times
    lines.append("#### API Response Times")
    lines.append("")
    lines.append("| Test | Target | Actual | Status |")
    lines.append("|------|--------|--------|--------|")
    
    if metrics["single_requests"]:
        stats = calculate_statistics(metrics["single_requests"])
        status = "✅" if stats["max"] < 5.0 else "❌"
        lines.append(f"| Single Request | <5s | {stats['max']:.2f}s (max), {stats['avg']:.2f}s (avg) | {status} |")
    
    if metrics["concurrent_requests"]:
        stats = calculate_statistics(metrics["concurrent_requests"])
        status = "✅" if stats["max"] < 5.0 else "❌"
        lines.append(f"| Concurrent (3 requests) | <5s max | {stats['max']:.2f}s (max), {stats['avg']:.2f}s (avg) | {status} |")
    
    if metrics["high_load_requests"]:
        stats = calculate_statistics(metrics["high_load_requests"])
        p95 = stats.get("p95", 0)
        status = "✅" if stats["max"] < 5.0 and stats["avg"] < 3.0 else "❌"
        lines.append(f"| High Load (10 requests) | <5s max, <3s avg | Max: {stats['max']:.2f}s, Avg: {stats['avg']:.2f}s | {status} |")
        lines.append(f"| P95 Response Time | <4s | {p95:.2f}s | {'✅' if p95 < 4.0 else '❌'} |")
    
    lines.append("")
    
    return "\n".join(lines)


def append_to_baseline(baseline_file: Path, results_section: str):
    """Append results section to baseline file."""
    content = baseline_file.read_text() if baseline_file.exists() else ""
    
    # Find insertion point (after "## Test Results Template" section)
    if "## Test Results Template" in content:
        # Insert before the template section
        parts = content.split("## Test Results Template")
        new_content = parts[0] + results_section + "\n\n## Test Results Template" + parts[1] if len(parts) > 1 else parts[0] + results_section
    else:
        # Append to end
        new_content = content + "\n\n" + results_section
    
    baseline_file.write_text(new_content)
    print(f"✅ Results recorded in {baseline_file}")


def main():
    """Main function."""
    parser = argparse.ArgumentParser(description="Record performance test results")
    parser.add_argument("--results-file", help="Path to JSON results file")
    parser.add_argument("--baseline-file", default="tests/PERFORMANCE_BASELINE.md", help="Path to baseline file")
    args = parser.parse_args()
    
    baseline_file = Path(args.baseline_file)
    
    # Read test results
    if args.results_file:
        with open(args.results_file, "r") as f:
            metrics = json.load(f)
    else:
        # Parse from stdin or prompt
        print("Paste test output (or press Enter to use interactive mode):")
        output = read_test_output()
        if not output:
            print("Enter test output (end with Ctrl+D or empty line):")
            output = sys.stdin.read()
        
        metrics = parse_test_results(output)
    
    # Format results
    results_section = format_results_section(metrics)
    
    print("\n" + "=" * 80)
    print("Performance Results Summary")
    print("=" * 80)
    print()
    print(results_section)
    print()
    
    # Ask for confirmation
    response = input("Append these results to PERFORMANCE_BASELINE.md? (y/n): ")
    if response.lower() == "y":
        append_to_baseline(baseline_file, results_section)
    else:
        print("Results not saved. Copy the section above to PERFORMANCE_BASELINE.md manually.")


if __name__ == "__main__":
    main()

