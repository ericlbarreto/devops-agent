"""Triage node: Extracts incident information from alerts.

This is the entry point of the graph.
Parses the alert and sets initial incident state.
"""

import json
import re
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

from src.agent.state import AgentState, IncidentInfo
from src.agent.prompts import get_prompt
from src.agent.utils.time import extract_window_from_text


def triage_node(state: AgentState, llm: Any) -> dict[str, Any]:
    """Triage the incoming alert and extract incident information.
    
    Args:
        state: Current graph state
        llm: Language model for understanding complex alerts
        
    Returns:
        Updated state fields
    """
    # Get the alert from messages or raw_alert field
    alert_text = _extract_alert_text(state)
    
    if not alert_text:
        return {
            "error": "No alert text found in state",
            "current_node": "end",
        }
    
    # First, try simple pattern matching
    incident = _parse_alert_simple(alert_text)
    
    # If simple parsing worked, use it
    if incident.service and incident.symptom:
        return {
            "incident": incident,
            "current_node": "investigate",
            "messages": [
                HumanMessage(content=f"ALERT: {alert_text}"),
            ],
        }
    
    # Otherwise, use LLM for complex alerts
    system_prompt = get_prompt("triage")
    
    response = llm.invoke([
        SystemMessage(content=system_prompt),
        HumanMessage(content=f"Analyze this alert:\n\n{alert_text}"),
    ])
    
    # Parse LLM response
    incident = _parse_llm_response(response.content, alert_text)
    
    return {
        "incident": incident,
        "current_node": "investigate",
        "messages": [
            HumanMessage(content=f"ALERT: {alert_text}"),
            response,
        ],
    }


def _extract_alert_text(state: AgentState) -> str:
    """Extract alert text from state."""
    # Check if incident already has raw_alert
    if state.incident.raw_alert:
        return state.incident.raw_alert
    
    # Check messages for alert
    for msg in state.messages:
        if hasattr(msg, "content"):
            content = msg.content
            if "ALERT" in content.upper() or "alert" in content.lower():
                return content
    
    return ""


def _parse_alert_simple(alert_text: str) -> IncidentInfo:
    """Try to parse alert using simple pattern matching.
    
    Handles common alert formats without needing LLM.
    """
    alert_lower = alert_text.lower()
    
    # Extract service name
    service = ""
    # Pattern: "service-name" or "on service-name" or "in service-name"
    service_patterns = [
        r"(?:on|in|for)\s+([a-zA-Z0-9\-_]+(?:-api|-service)?)",
        r"([a-zA-Z0-9\-_]+(?:-api|-service))",
    ]
    for pattern in service_patterns:
        match = re.search(pattern, alert_text)
        if match:
            service = match.group(1)
            break
    
    # Extract symptom
    symptom = "unknown"
    if any(term in alert_lower for term in ["p99", "p95", "latency", "latência", "slow"]):
        symptom = "high_latency"
    elif any(term in alert_lower for term in ["error", "erro", "5xx", "500"]):
        symptom = "error_spike"
    elif any(term in alert_lower for term in ["queue", "fila", "backlog", "lag"]):
        symptom = "queue_backlog"
    
    # Extract time window
    time_window = extract_window_from_text(alert_text) or "15m"
    
    # Determine severity based on keywords
    severity = "medium"  # default
    if any(term in alert_lower for term in ["critical", "crítico", "down", "outage"]):
        severity = "critical"
    elif any(term in alert_lower for term in ["high", "alto", "spike", "surge"]):
        severity = "high"
    elif any(term in alert_lower for term in ["warning", "warn", "elevated"]):
        severity = "medium"
    
    return IncidentInfo(
        service=service,
        symptom=symptom,
        time_window=time_window,
        severity=severity,
        raw_alert=alert_text,
    )


def _parse_llm_response(content: str, original_alert: str) -> IncidentInfo:
    """Parse LLM JSON response into IncidentInfo."""
    try:
        # Find JSON block in response
        json_match = re.search(r"\{[^}]+\}", content, re.DOTALL)
        if json_match:
            data = json.loads(json_match.group())
            return IncidentInfo(
                service=data.get("service", ""),
                symptom=data.get("symptom", "unknown"),
                time_window=data.get("time_window", "15m"),
                severity=data.get("severity", "medium"),
                raw_alert=original_alert,
            )
    except json.JSONDecodeError:
        pass
    
    # Fallback: try simple parsing again
    return _parse_alert_simple(original_alert)

