#!/usr/bin/env python3
"""
Script to verify that performance targets are met from PERFORMANCE_BASELINE.md.

This script reads the performance baseline and checks if all targets are met.

Usage:
    python3 tests/verify_performance_targets.py
    python3 tests/verify_performance_targets.py --baseline-file tests/PERFORMANCE_BASELINE.md
"""
import re
import sys
import argparse
from pathlib import Path
from typing import Dict, List, Tuple


# Performance targets
TARGETS = {
    "cache_hit_single": {"max": 100, "unit": "ms"},
    "cache_hit_multiple": {"max": 100, "unit": "ms"},
    "cache_miss_shallow": {"max": 2000, "unit": "ms"},
    "cache_miss_default": {"max": 5000, "unit": "ms"},
    "single_request": {"max": 5.0, "unit": "s"},
    "concurrent_requests": {"max": 5.0, "unit": "s"},
    "high_load_max": {"max": 5.0, "unit": "s"},
    "high_load_avg": {"max": 3.0, "unit": "s"},
    "p95_response_time": {"max": 4.0, "unit": "s"},
}


def parse_time_value(value_str: str, unit: str) -> float:
    """Parse time value from string (e.g., '50.2ms' -> 50.2)."""
    # Remove unit and extract number
    value_str = value_str.lower().replace(unit.lower(), "").strip()
    # Remove parentheses and other characters
    value_str = re.sub(r'[()]', '', value_str)
    # Extract first number (could be max or avg)
    match = re.search(r'(\d+\.?\d*)', value_str)
    if match:
        return float(match.group(1))
    return 0.0


def extract_metrics_from_baseline(baseline_content: str) -> Dict[str, List[float]]:
    """Extract performance metrics from baseline markdown."""
    metrics = {
        "cache_hit_single": [],
        "cache_hit_multiple": [],
        "cache_miss_shallow": [],
        "cache_miss_default": [],
        "single_request": [],
        "concurrent_requests": [],
        "high_load_max": [],
        "high_load_avg": [],
        "p95_response_time": [],
    }
    
    lines = baseline_content.split("\n")
    in_results_section = False
    
    for i, line in enumerate(lines):
        # Check if we're in a results section
        if line.startswith("### Date:"):
            in_results_section = True
            continue
        
        if in_results_section and line.startswith("###"):
            # New section, but continue parsing
            continue
        
        if in_results_section and line.startswith("---"):
            # End of results section
            break
        
        # Parse table rows
        if "|" in line and not line.startswith("|------"):
            parts = [p.strip() for p in line.split("|") if p.strip()]
            if len(parts) >= 4:
                test_name = parts[0].lower()
                target_str = parts[1]
                actual_str = parts[2]
                status = parts[3] if len(parts) > 3 else ""
                
                # Extract actual value
                if "cache hit" in test_name and "single" in test_name:
                    value = parse_time_value(actual_str, "ms")
                    if value > 0:
                        metrics["cache_hit_single"].append(value)
                
                elif "cache hit" in test_name and "multiple" in test_name:
                    value = parse_time_value(actual_str, "ms")
                    if value > 0:
                        metrics["cache_hit_multiple"].append(value)
                
                elif "cache miss" in test_name and "shallow" in test_name:
                    value = parse_time_value(actual_str, "ms")
                    if value > 0:
                        metrics["cache_miss_shallow"].append(value)
                
                elif "cache miss" in test_name and "default" in test_name:
                    value = parse_time_value(actual_str, "ms")
                    if value > 0:
                        metrics["cache_miss_default"].append(value)
                
                elif "single request" in test_name:
                    value = parse_time_value(actual_str, "s")
                    if value > 0:
                        metrics["single_request"].append(value)
                
                elif "concurrent" in test_name:
                    value = parse_time_value(actual_str, "s")
                    if value > 0:
                        metrics["concurrent_requests"].append(value)
                
                elif "high load" in test_name:
                    # Extract max and avg from "Max: Xs, Avg: Ys"
                    max_match = re.search(r'max[:\s]+(\d+\.?\d*)', actual_str.lower())
                    avg_match = re.search(r'avg[:\s]+(\d+\.?\d*)', actual_str.lower())
                    if max_match:
                        metrics["high_load_max"].append(float(max_match.group(1)))
                    if avg_match:
                        metrics["high_load_avg"].append(float(avg_match.group(1)))
                
                elif "p95" in test_name or "95th percentile" in test_name:
                    value = parse_time_value(actual_str, "s")
                    if value > 0:
                        metrics["p95_response_time"].append(value)
    
    return metrics


def verify_targets(metrics: Dict[str, List[float]]) -> Tuple[bool, List[str]]:
    """Verify that all performance targets are met."""
    all_passed = True
    issues = []
    
    for metric_name, values in metrics.items():
        if not values:
            continue  # No data for this metric
        
        target = TARGETS.get(metric_name)
        if not target:
            continue
        
        max_value = max(values)
        target_max = target["max"]
        unit = target["unit"]
        
        if max_value > target_max:
            all_passed = False
            issues.append(
                f"❌ {metric_name}: {max_value:.2f}{unit} exceeds target of {target_max}{unit}"
            )
        else:
            issues.append(
                f"✅ {metric_name}: {max_value:.2f}{unit} meets target of {target_max}{unit}"
            )
    
    return all_passed, issues


def main():
    """Main function."""
    parser = argparse.ArgumentParser(description="Verify performance targets")
    parser.add_argument(
        "--baseline-file",
        default="tests/PERFORMANCE_BASELINE.md",
        help="Path to performance baseline file"
    )
    args = parser.parse_args()
    
    baseline_file = Path(args.baseline_file)
    
    if not baseline_file.exists():
        print(f"❌ Baseline file not found: {baseline_file}")
        print("Run performance tests first and record results.")
        sys.exit(1)
    
    # Read baseline
    baseline_content = baseline_file.read_text()
    
    # Extract metrics
    metrics = extract_metrics_from_baseline(baseline_content)
    
    # Check if we have any metrics
    has_metrics = any(values for values in metrics.values())
    if not has_metrics:
        print("⚠️  No performance metrics found in baseline file.")
        print("Run performance tests and record results first:")
        print("  python3 tests/run_performance_tests.py")
        print("  python3 tests/record_performance_results.py")
        sys.exit(1)
    
    # Verify targets
    print("=" * 80)
    print("Performance Target Verification")
    print("=" * 80)
    print()
    
    all_passed, issues = verify_targets(metrics)
    
    for issue in issues:
        print(issue)
    
    print()
    print("=" * 80)
    
    if all_passed:
        print("✅ All performance targets are met!")
        sys.exit(0)
    else:
        print("❌ Some performance targets are not met.")
        print()
        print("Next steps:")
        print("1. Review the failing metrics above")
        print("2. Check PERFORMANCE_BASELINE.md for detailed results")
        print("3. Optimize code if needed (see PERFORMANCE_TESTING_IMPLEMENTATION.md)")
        sys.exit(1)


if __name__ == "__main__":
    main()

