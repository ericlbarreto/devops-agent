"""Tool for fetching recent deployments.

In MVP mode, reads from fixture files.
Can be extended to query deployment systems later.
"""

from datetime import datetime, timedelta
from typing import Any

from langchain_core.tools import tool

from src.agent.utils.io import load_json_fixture
from src.agent.utils.time import parse_time_window, is_valid_window


@tool
def get_recent_deploys(service: str, window: str = "24h") -> dict[str, Any]:
    """Get recent deployments for a service.
    
    Fetches deployment history including version, author, commit,
    and whether rollback is available.
    
    Args:
        service: Name of the service (e.g., 'payments-api')
        window: Time window to look back (e.g., '1h', '24h')
        
    Returns:
        Dictionary containing:
        - deploys: List of recent deployments
        - analysis: Insights about recent deployments
        - rollback_available: Whether latest deploy can be rolled back
    """
    # Validate time window
    if not is_valid_window(window):
        return {
            "error": f"Invalid time window: {window}",
            "valid_windows": ["5m", "15m", "30m", "1h", "6h", "24h"],
        }
    
    try:
        all_deploys = load_json_fixture("deploys.json")
    except FileNotFoundError:
        return {"error": "Deployment data not available"}
    
    # Check if service exists
    if service not in all_deploys:
        available_services = list(all_deploys.keys())
        return {
            "error": f"Service '{service}' not found",
            "available_services": available_services,
        }
    
    service_deploys = all_deploys[service]
    
    # Filter by time window
    # For MVP, we use simulated timestamps
    window_td = parse_time_window(window)
    cutoff = datetime.utcnow() - window_td
    
    # In MVP mode, we'll return all deploys but mark which are "recent"
    # In production, we'd filter by actual timestamp
    recent_deploys = []
    for deploy in service_deploys:
        deploy_copy = deploy.copy()
        # Mark as recent for demo purposes (within last 24h in fixture data)
        deploy_copy["within_window"] = True
        recent_deploys.append(deploy_copy)
    
    # Analyze deployments
    analysis = _analyze_deploys(recent_deploys)
    
    return {
        "service": service,
        "window": window,
        "deploy_count": len(recent_deploys),
        "deploys": recent_deploys,
        "analysis": analysis,
        "rollback_available": recent_deploys[0].get("rollback_available", False) if recent_deploys else False,
        "latest_version": recent_deploys[0].get("version") if recent_deploys else None,
    }


def _analyze_deploys(deploys: list[dict[str, Any]]) -> dict[str, Any]:
    """Analyze deployment patterns and provide insights."""
    analysis = {
        "risk_indicators": [],
        "recommendations": [],
        "suspicious_changes": [],
    }
    
    if not deploys:
        analysis["recommendations"].append("No recent deployments - issue likely not deploy-related")
        return analysis
    
    # Check latest deploy
    latest = deploys[0]
    
    # Check if deploy was very recent (within 30 min in simulation)
    # In MVP, we check the timestamp format
    deploy_time = latest.get("timestamp", "")
    if "10:15" in deploy_time or "10:" in deploy_time:  # Simulating "recent"
        analysis["risk_indicators"].append(
            f"Recent deployment detected: {latest.get('version')} at {deploy_time}"
        )
        analysis["recommendations"].append(
            "Consider rollback if issue correlates with deployment time"
        )
    
    # Check what files were changed
    changed_files = latest.get("changes", [])
    for file in changed_files:
        if "config" in file.lower():
            analysis["suspicious_changes"].append(
                f"Configuration change: {file}"
            )
            analysis["risk_indicators"].append("Configuration file was modified")
        if "database" in file.lower() or "db" in file.lower():
            analysis["suspicious_changes"].append(
                f"Database-related change: {file}"
            )
            analysis["risk_indicators"].append("Database configuration was modified")
        if "retry" in file.lower() or "timeout" in file.lower():
            analysis["suspicious_changes"].append(
                f"Retry/timeout logic change: {file}"
            )
    
    # Check deploy message for clues
    message = latest.get("message", "").lower()
    if "fix" in message:
        analysis["recommendations"].append(
            "Latest deploy was a fix - may have introduced regression"
        )
    if "retry" in message or "timeout" in message:
        analysis["risk_indicators"].append(
            "Deploy modified retry/timeout logic - could affect latency"
        )
    
    # Check if multiple deploys happened recently
    if len(deploys) > 2:
        analysis["risk_indicators"].append(
            f"Multiple deployments ({len(deploys)}) in window - increased change risk"
        )
    
    return analysis

