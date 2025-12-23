"""Tool for fetching service metrics.

In MVP mode, reads from fixture files.
Can be extended to query Prometheus/CloudWatch later.
"""

from typing import Any

from langchain_core.tools import tool

from src.agent.utils.io import load_json_fixture
from src.agent.utils.time import is_valid_window


@tool
def get_metrics(service: str, window: str = "15m") -> dict[str, Any]:
    """Get metrics for a service within a time window.
    
    Fetches latency (p50, p95, p99), throughput, error rates, 
    resource utilization, and dependency health for the specified service.
    
    Args:
        service: Name of the service (e.g., 'payments-api')
        window: Time window for metrics (e.g., '15m', '1h', '24h')
        
    Returns:
        Dictionary containing service metrics including:
        - latency: p50, p95, p99 values in milliseconds
        - throughput: requests per second
        - errors: error rate, timeout count, 5xx count
        - resources: CPU, memory, DB connections
        - dependencies: health of upstream/downstream services
        - queue: queue depth and processing rate (if applicable)
    """
    # Validate time window
    if not is_valid_window(window):
        return {
            "error": f"Invalid time window: {window}",
            "valid_windows": ["5m", "15m", "30m", "1h", "6h", "24h"],
        }
    
    try:
        # Load metrics from fixture
        # In production, this would query Prometheus/CloudWatch
        all_metrics = load_json_fixture("metrics_high_latency.json")
    except FileNotFoundError:
        return {"error": "Metrics data not available"}
    
    # Check if service exists
    if service not in all_metrics:
        available_services = list(all_metrics.keys())
        return {
            "error": f"Service '{service}' not found",
            "available_services": available_services,
        }
    
    metrics = all_metrics[service]
    
    # Add metadata about the query
    return {
        "service": service,
        "window": window,
        "data": metrics,
        "analysis": _analyze_metrics(metrics),
    }


def _analyze_metrics(metrics: dict[str, Any]) -> dict[str, Any]:
    """Analyze metrics and provide insights.
    
    Compares current values against baselines and flags anomalies.
    """
    analysis = {
        "anomalies": [],
        "severity_indicators": [],
    }
    
    # Check latency
    latency = metrics.get("latency", {})
    p99 = latency.get("p99_ms", 0)
    p99_baseline = latency.get("p99_baseline_ms", 0)
    
    if p99_baseline > 0:
        latency_ratio = p99 / p99_baseline
        if latency_ratio > 4:
            analysis["anomalies"].append(
                f"CRITICAL: p99 latency is {latency_ratio:.1f}x above baseline ({p99}ms vs {p99_baseline}ms)"
            )
            analysis["severity_indicators"].append("critical_latency")
        elif latency_ratio > 2:
            analysis["anomalies"].append(
                f"HIGH: p99 latency is {latency_ratio:.1f}x above baseline ({p99}ms vs {p99_baseline}ms)"
            )
            analysis["severity_indicators"].append("high_latency")
    
    # Check error rate
    errors = metrics.get("errors", {})
    error_rate = errors.get("error_rate_percent", 0)
    baseline_error = errors.get("baseline_error_rate_percent", 0)
    
    if error_rate > 5:
        analysis["anomalies"].append(
            f"CRITICAL: Error rate at {error_rate}% (baseline: {baseline_error}%)"
        )
        analysis["severity_indicators"].append("critical_errors")
    elif error_rate > 2:
        analysis["anomalies"].append(
            f"HIGH: Error rate at {error_rate}% (baseline: {baseline_error}%)"
        )
        analysis["severity_indicators"].append("high_errors")
    
    # Check resources
    resources = metrics.get("resources", {})
    
    # CPU check
    cpu = resources.get("cpu_percent", 0)
    if cpu > 90:
        analysis["anomalies"].append(f"CRITICAL: CPU at {cpu}%")
        analysis["severity_indicators"].append("critical_cpu")
    elif cpu > 80:
        analysis["anomalies"].append(f"HIGH: CPU at {cpu}%")
        analysis["severity_indicators"].append("high_cpu")
    
    # DB connection pool check
    pool_used = resources.get("db_connection_pool_used", 0)
    pool_max = resources.get("db_connection_pool_max", 1)
    pool_usage = (pool_used / pool_max) * 100 if pool_max > 0 else 0
    
    if pool_usage > 95:
        analysis["anomalies"].append(
            f"CRITICAL: DB connection pool exhausted ({pool_used}/{pool_max})"
        )
        analysis["severity_indicators"].append("pool_exhausted")
    elif pool_usage > 80:
        analysis["anomalies"].append(
            f"HIGH: DB connection pool near limit ({pool_used}/{pool_max})"
        )
        analysis["severity_indicators"].append("pool_high")
    
    # Check queue
    queue = metrics.get("queue", {})
    queue_depth = queue.get("depth", 0)
    baseline_depth = queue.get("baseline_depth", 0)
    
    if baseline_depth > 0:
        queue_ratio = queue_depth / baseline_depth
        if queue_ratio > 5:
            analysis["anomalies"].append(
                f"HIGH: Queue depth {queue_ratio:.1f}x above baseline ({queue_depth} vs {baseline_depth})"
            )
            analysis["severity_indicators"].append("queue_backlog")
    
    return analysis

