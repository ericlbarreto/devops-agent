"""Plan node: Creates remediation plan based on runbooks and evidence.

Uses runbooks as deterministic guidance for creating action plans.
All actions that could affect production require human approval.
"""

import json
import re
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

from src.agent.state import AgentState, ActionPlan
from src.agent.prompts import get_prompt
from src.agent.utils.io import load_runbook, list_available_runbooks


def plan_node(state: AgentState, llm: Any) -> dict[str, Any]:
    """Create a remediation plan based on evidence and runbooks.
    
    Args:
        state: Current graph state with incident and evidence
        llm: Language model for plan generation
        
    Returns:
        Updated state with action plan
    """
    incident = state.incident
    evidence = state.evidence
    
    # Select appropriate runbook based on symptom
    runbook_content = _get_relevant_runbook(incident.symptom)
    
    # Build context for planning
    context = _build_plan_context(incident, evidence, runbook_content)
    
    # Generate plan using LLM
    system_prompt = get_prompt("plan")
    
    response = llm.invoke([
        SystemMessage(content=system_prompt),
        HumanMessage(content=context),
    ])
    
    # Parse the plan from LLM response
    plan = _parse_plan_response(response.content, evidence.root_cause)
    
    return {
        "plan": plan,
        "current_node": "approve",
        "messages": [response],
    }


def _get_relevant_runbook(symptom: str) -> str:
    """Get the most relevant runbook for the symptom."""
    # Map symptoms to runbook names
    symptom_to_runbook = {
        "high_latency": "high_latency",
        "error_spike": "error_spike",
        "queue_backlog": "queue_backlog",
    }
    
    runbook_name = symptom_to_runbook.get(symptom, "high_latency")
    
    try:
        return load_runbook(runbook_name)
    except FileNotFoundError:
        # List available runbooks
        available = list_available_runbooks()
        if available:
            return load_runbook(available[0])
        return "No runbook available. Use best practices."


def _build_plan_context(incident: Any, evidence: Any, runbook: str) -> str:
    """Build context for plan generation."""
    context_parts = [
        "## Incident Summary",
        f"- Service: {incident.service}",
        f"- Symptom: {incident.symptom}",
        f"- Severity: {incident.severity}",
        "",
        "## Root Cause Analysis",
        f"Identified root cause: {evidence.root_cause or 'Under investigation'}",
        "",
    ]
    
    # Add key evidence
    if evidence.metrics:
        analysis = evidence.metrics.get("analysis", {})
        if analysis.get("anomalies"):
            context_parts.append("## Key Anomalies")
            for anomaly in analysis["anomalies"]:
                context_parts.append(f"- {anomaly}")
            context_parts.append("")
        
        if analysis.get("severity_indicators"):
            context_parts.append("## Severity Indicators")
            for indicator in analysis["severity_indicators"]:
                context_parts.append(f"- {indicator}")
            context_parts.append("")
    
    # Add relevant hypotheses
    if evidence.hypotheses:
        context_parts.append("## Investigation Hypotheses")
        for h in evidence.hypotheses[:5]:
            context_parts.append(f"- {h}")
        context_parts.append("")
    
    # Add runbook
    context_parts.append("## Relevant Runbook")
    context_parts.append(runbook)
    context_parts.append("")
    
    context_parts.append(
        "\nBased on this information, create a detailed action plan. "
        "Remember: all actions that modify production require human approval."
    )
    
    return "\n".join(context_parts)


def _parse_plan_response(content: str, root_cause: str) -> ActionPlan:
    """Parse LLM response into ActionPlan."""
    plan = ActionPlan(
        root_cause=root_cause,
        requires_approval=True,
    )
    
    # Try to parse JSON from response
    try:
        json_match = re.search(r"\{[\s\S]*\}", content)
        if json_match:
            data = json.loads(json_match.group())
            
            if "root_cause" in data:
                plan.root_cause = data["root_cause"]
            
            if "actions" in data:
                plan.actions = data["actions"]
            
            if "validation_steps" in data:
                plan.validation_steps = data["validation_steps"]
            
            if "risks" in data:
                plan.risks = data.get("risks", [])
            
            return plan
    except json.JSONDecodeError:
        pass
    
    # Fallback: generate default plan based on common patterns
    plan = _generate_default_plan(content, root_cause)
    
    return plan


def _generate_default_plan(content: str, root_cause: str) -> ActionPlan:
    """Generate a default plan when JSON parsing fails."""
    content_lower = content.lower()
    
    actions = []
    risks = []
    
    # Detect recommended actions from text
    if "rollback" in content_lower:
        actions.append({
            "action": "rollback_service",
            "params": {"service": "", "target_version": ""},
            "reason": "Rollback to previous stable version",
            "risk": "Features from new version will be unavailable",
        })
        risks.append("Rollback may cause temporary service disruption")
    
    if "scale" in content_lower or "replica" in content_lower:
        actions.append({
            "action": "scale_service",
            "params": {"service": "", "replicas": 5},
            "reason": "Add capacity to handle load",
            "risk": "Increased infrastructure costs",
        })
        risks.append("May not address root cause if issue is not capacity-related")
    
    if "restart" in content_lower:
        actions.append({
            "action": "restart_service",
            "params": {"service": "", "strategy": "rolling"},
            "reason": "Clear potential memory or state issues",
            "risk": "Brief latency increase during restart",
        })
        risks.append("May lose in-flight requests during restart")
    
    if "connection pool" in content_lower or "pool" in content_lower:
        actions.append({
            "action": "increase_connection_pool",
            "params": {"service": "", "new_size": 100},
            "reason": "Increase database connection capacity",
            "risk": "May increase database load",
        })
        risks.append("Could shift bottleneck to database server")
    
    # If no actions detected, add a safe default
    if not actions:
        actions.append({
            "action": "scale_service",
            "params": {"service": "", "replicas": 3},
            "reason": "Add capacity as precautionary measure",
            "risk": "Increased costs",
        })
    
    return ActionPlan(
        root_cause=root_cause or "Investigation required",
        runbook_used="auto-detected",
        actions=actions,
        risks=risks,
        validation_steps=[
            "Monitor p99 latency for improvement",
            "Check error rates return to baseline",
            "Verify no new error patterns in logs",
        ],
        requires_approval=True,
    )

