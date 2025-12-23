"""Investigate node: Collects evidence about the incident.

Uses tools to gather metrics, logs, and deployment history.
Forms hypotheses about root cause.
"""

from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage, AIMessage

from src.agent.state import AgentState, Evidence
from src.agent.prompts import get_prompt
from src.agent.tools.metrics import get_metrics
from src.agent.tools.logs import search_logs
from src.agent.tools.deploys import get_recent_deploys


# Maximum investigation iterations to prevent infinite loops
MAX_ITERATIONS = 5


def investigate_node(state: AgentState, llm: Any) -> dict[str, Any]:
    """Investigate the incident by gathering evidence.
    
    This node may be called multiple times as part of an investigation loop.
    It uses tools to collect data and builds up evidence.
    
    Args:
        state: Current graph state with incident info
        llm: Language model for analysis (with tools bound)
        
    Returns:
        Updated state with evidence
    """
    incident = state.incident
    evidence = state.evidence
    iteration = state.investigation_iterations
    
    # Check iteration limit
    if iteration >= MAX_ITERATIONS:
        evidence.investigation_complete = True
        evidence.hypotheses.append(
            "Investigation limit reached - proceeding with available evidence"
        )
        return {
            "evidence": evidence,
            "investigation_iterations": iteration,
            "current_node": "plan",
        }
    
    # First iteration: gather initial data
    if iteration == 0:
        evidence = _gather_initial_evidence(incident.service, incident.time_window)
    
    # Build context for LLM
    context = _build_investigation_context(incident, evidence, iteration)
    
    # Get LLM analysis
    system_prompt = get_prompt("investigate")
    
    # Bind tools to LLM for investigation
    tools = [get_metrics, search_logs, get_recent_deploys]
    llm_with_tools = llm.bind_tools(tools)
    
    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=context),
    ]
    
    response = llm_with_tools.invoke(messages)
    
    # Check if LLM wants to call tools
    if hasattr(response, "tool_calls") and response.tool_calls:
        # Execute tool calls and add results to evidence
        evidence, tool_messages = _execute_tool_calls(
            response.tool_calls, 
            incident.service, 
            incident.time_window,
            evidence
        )
        
        # Continue investigation
        return {
            "evidence": evidence,
            "investigation_iterations": iteration + 1,
            "current_node": "investigate",
            "messages": [response] + tool_messages,
        }
    
    # LLM finished investigation - extract conclusions
    evidence = _extract_conclusions(response.content, evidence)
    evidence.investigation_complete = True
    
    return {
        "evidence": evidence,
        "investigation_iterations": iteration + 1,
        "current_node": "plan",
        "messages": [response],
    }


def _gather_initial_evidence(service: str, window: str) -> Evidence:
    """Gather initial evidence using all available tools.
    
    Called on first investigation iteration to get baseline data.
    """
    evidence = Evidence()
    
    # Get metrics
    metrics_result = get_metrics.invoke({"service": service, "window": window})
    if "error" not in metrics_result:
        evidence.metrics = metrics_result
    
    # Get logs (errors first)
    logs_result = search_logs.invoke({
        "service": service,
        "query": "",
        "window": window,
        "level": "ERROR",
        "limit": 20,
    })
    if "error" not in logs_result:
        evidence.logs = logs_result.get("logs", [])
    
    # Get recent deploys
    deploys_result = get_recent_deploys.invoke({"service": service, "window": "24h"})
    if "error" not in deploys_result:
        evidence.deploys = deploys_result.get("deploys", [])
    
    # Add initial hypotheses based on metrics analysis
    if evidence.metrics:
        analysis = evidence.metrics.get("analysis", {})
        for anomaly in analysis.get("anomalies", []):
            evidence.hypotheses.append(f"Metric anomaly: {anomaly}")
    
    return evidence


def _build_investigation_context(
    incident: Any, 
    evidence: Evidence, 
    iteration: int
) -> str:
    """Build context string for LLM investigation."""
    context_parts = [
        f"## Incident Information",
        f"- Service: {incident.service}",
        f"- Symptom: {incident.symptom}",
        f"- Severity: {incident.severity}",
        f"- Time Window: {incident.time_window}",
        f"- Investigation Iteration: {iteration + 1}",
        "",
    ]
    
    # Add metrics summary
    if evidence.metrics:
        context_parts.append("## Current Metrics")
        data = evidence.metrics.get("data", {})
        
        latency = data.get("latency", {})
        if latency:
            context_parts.append(
                f"- Latency: p50={latency.get('p50_ms')}ms, "
                f"p99={latency.get('p99_ms')}ms (baseline: {latency.get('p99_baseline_ms')}ms)"
            )
        
        errors = data.get("errors", {})
        if errors:
            context_parts.append(
                f"- Error Rate: {errors.get('error_rate_percent')}% "
                f"(baseline: {errors.get('baseline_error_rate_percent')}%)"
            )
        
        resources = data.get("resources", {})
        if resources:
            context_parts.append(
                f"- Resources: CPU={resources.get('cpu_percent')}%, "
                f"Memory={resources.get('memory_percent')}%"
            )
            context_parts.append(
                f"- DB Pool: {resources.get('db_connection_pool_used')}"
                f"/{resources.get('db_connection_pool_max')}"
            )
        
        # Add analysis
        analysis = evidence.metrics.get("analysis", {})
        if analysis.get("anomalies"):
            context_parts.append("\n### Detected Anomalies")
            for anomaly in analysis["anomalies"]:
                context_parts.append(f"- {anomaly}")
        
        context_parts.append("")
    
    # Add log summary
    if evidence.logs:
        context_parts.append(f"## Recent Logs ({len(evidence.logs)} entries)")
        for log in evidence.logs[:5]:  # Show first 5
            context_parts.append(
                f"- [{log.get('level')}] {log.get('message', '')[:100]}"
            )
        context_parts.append("")
    
    # Add deploy info
    if evidence.deploys:
        context_parts.append("## Recent Deployments")
        for deploy in evidence.deploys[:3]:  # Show first 3
            context_parts.append(
                f"- {deploy.get('version')} at {deploy.get('timestamp')}: {deploy.get('message', '')[:50]}"
            )
        context_parts.append("")
    
    # Add current hypotheses
    if evidence.hypotheses:
        context_parts.append("## Working Hypotheses")
        for h in evidence.hypotheses:
            context_parts.append(f"- {h}")
        context_parts.append("")
    
    context_parts.append(
        "\nAnalyze this data. Either call tools to gather more information, "
        "or if you have enough evidence, summarize your root cause hypothesis."
    )
    
    return "\n".join(context_parts)


def _execute_tool_calls(
    tool_calls: list, 
    service: str, 
    window: str,
    evidence: Evidence
) -> tuple[Evidence, list]:
    """Execute tool calls and update evidence."""
    from langchain_core.messages import ToolMessage
    
    tool_map = {
        "get_metrics": get_metrics,
        "search_logs": search_logs,
        "get_recent_deploys": get_recent_deploys,
    }
    
    tool_messages = []
    
    for call in tool_calls:
        tool_name = call.get("name", "")
        args = call.get("args", {})
        call_id = call.get("id", "")
        
        if tool_name in tool_map:
            # Add default service/window if not provided
            if "service" not in args:
                args["service"] = service
            if "window" not in args and tool_name != "get_recent_deploys":
                args["window"] = window
            
            # Execute tool
            result = tool_map[tool_name].invoke(args)
            
            # Update evidence based on tool
            if tool_name == "get_metrics" and "error" not in result:
                evidence.metrics = result
            elif tool_name == "search_logs" and "error" not in result:
                evidence.logs.extend(result.get("logs", []))
            elif tool_name == "get_recent_deploys" and "error" not in result:
                evidence.deploys = result.get("deploys", [])
            
            # Create tool message
            tool_messages.append(ToolMessage(
                content=str(result),
                tool_call_id=call_id,
            ))
    
    return evidence, tool_messages


def _extract_conclusions(content: str, evidence: Evidence) -> Evidence:
    """Extract conclusions from LLM response."""
    import json
    import re
    
    # Look for root cause in response
    root_cause_patterns = [
        r"root cause[:\s]+([^\n]+)",
        r"cause[:\s]+([^\n]+)",
        r"hypothesis[:\s]+([^\n]+)",
    ]
    
    for pattern in root_cause_patterns:
        match = re.search(pattern, content, re.IGNORECASE)
        if match:
            evidence.root_cause = match.group(1).strip()
            break
    
    # If no explicit root cause, use the main conclusion
    if not evidence.root_cause and evidence.hypotheses:
        evidence.root_cause = evidence.hypotheses[0]
    
    return evidence

