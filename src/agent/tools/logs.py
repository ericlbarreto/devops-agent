"""Tool for searching service logs.

In MVP mode, reads from fixture files.
Can be extended to query Elasticsearch/CloudWatch Logs later.
"""

from typing import Any

from langchain_core.tools import tool

from src.agent.utils.io import load_jsonl_fixture
from src.agent.utils.time import is_valid_window


@tool
def search_logs(
    service: str,
    query: str = "",
    window: str = "15m",
    level: str = "",
    limit: int = 20,
) -> dict[str, Any]:
    """Search logs for a service within a time window.
    
    Searches log entries matching the query, optionally filtered by level.
    Returns matching log entries with analysis of error patterns.
    
    Args:
        service: Name of the service (e.g., 'payments-api')
        query: Search query (matches against message field)
        window: Time window for logs (e.g., '15m', '1h')
        level: Optional log level filter ('ERROR', 'WARN', 'INFO')
        limit: Maximum number of logs to return (default 20)
        
    Returns:
        Dictionary containing:
        - logs: List of matching log entries
        - summary: Analysis of log patterns
        - error_types: Grouped error types with counts
    """
    # Validate time window
    if not is_valid_window(window):
        return {
            "error": f"Invalid time window: {window}",
            "valid_windows": ["5m", "15m", "30m", "1h", "6h", "24h"],
        }
    
    try:
        # Load logs from fixture
        # In production, this would query Elasticsearch/CloudWatch
        all_logs = load_jsonl_fixture("logs_high_latency.jsonl")
    except FileNotFoundError:
        return {"error": "Log data not available"}
    
    # Filter by service
    service_logs = [log for log in all_logs if log.get("service") == service]
    
    if not service_logs:
        return {
            "service": service,
            "window": window,
            "logs": [],
            "message": f"No logs found for service '{service}'",
        }
    
    # Filter by level if specified
    if level:
        level_upper = level.upper()
        service_logs = [log for log in service_logs if log.get("level") == level_upper]
    
    # Filter by query if specified
    if query:
        query_lower = query.lower()
        service_logs = [
            log for log in service_logs 
            if query_lower in log.get("message", "").lower()
        ]
    
    # Limit results
    limited_logs = service_logs[:limit]
    
    # Analyze patterns
    analysis = _analyze_logs(service_logs)
    
    return {
        "service": service,
        "window": window,
        "query": query,
        "level_filter": level,
        "total_matches": len(service_logs),
        "returned": len(limited_logs),
        "logs": limited_logs,
        "analysis": analysis,
    }


def _analyze_logs(logs: list[dict[str, Any]]) -> dict[str, Any]:
    """Analyze log patterns and extract insights."""
    analysis = {
        "error_types": {},
        "level_counts": {},
        "patterns": [],
        "trace_ids": [],
    }
    
    # Count log levels
    for log in logs:
        level = log.get("level", "UNKNOWN")
        analysis["level_counts"][level] = analysis["level_counts"].get(level, 0) + 1
    
    # Extract error patterns
    error_patterns = {
        "TimeoutError": 0,
        "DBConnectionError": 0,
        "ConnectionPool": 0,
        "CircuitBreaker": 0,
        "MemoryPressure": 0,
        "QueueBacklog": 0,
        "RetryExhausted": 0,
    }
    
    for log in logs:
        message = log.get("message", "")
        
        if "TimeoutError" in message:
            error_patterns["TimeoutError"] += 1
        if "DBConnectionError" in message or "Connection" in message:
            error_patterns["DBConnectionError"] += 1
        if "pool" in message.lower():
            error_patterns["ConnectionPool"] += 1
        if "circuit" in message.lower():
            error_patterns["CircuitBreaker"] += 1
        if "memory" in message.lower():
            error_patterns["MemoryPressure"] += 1
        if "queue" in message.lower():
            error_patterns["QueueBacklog"] += 1
        if "retry" in message.lower() and "exceeded" in message.lower():
            error_patterns["RetryExhausted"] += 1
        
        # Collect trace IDs
        trace_id = log.get("trace_id")
        if trace_id and trace_id not in analysis["trace_ids"]:
            analysis["trace_ids"].append(trace_id)
    
    # Filter to only patterns that occurred
    analysis["error_types"] = {k: v for k, v in error_patterns.items() if v > 0}
    
    # Generate pattern insights
    if error_patterns["TimeoutError"] > 3:
        analysis["patterns"].append(
            "Multiple timeout errors detected - likely database or upstream latency issue"
        )
    if error_patterns["ConnectionPool"] > 2:
        analysis["patterns"].append(
            "Connection pool issues detected - database connection exhaustion likely"
        )
    if error_patterns["CircuitBreaker"] > 0:
        analysis["patterns"].append(
            "Circuit breaker activated - dependency failure protection triggered"
        )
    if error_patterns["QueueBacklog"] > 0:
        analysis["patterns"].append(
            "Queue backlog detected - processing rate below ingestion rate"
        )
    
    return analysis

