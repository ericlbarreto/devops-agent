"""Approve node: Requests human approval for remediation actions.

Uses LangGraph's interrupt mechanism for human-in-the-loop.
Pauses execution and waits for human decision.
"""

from typing import Any

from langchain_core.messages import HumanMessage, AIMessage
from langgraph.types import interrupt

from src.agent.state import AgentState


def approve_node(state: AgentState) -> dict[str, Any]:
    """Request human approval for the action plan.
    
    This node uses LangGraph's interrupt mechanism to pause
    execution and wait for human approval.
    
    Args:
        state: Current graph state with plan
        
    Returns:
        Updated state with approval status
    """
    plan = state.plan
    incident = state.incident
    
    # Build approval request message
    approval_request = _build_approval_request(incident, plan)
    
    # Use interrupt to pause and wait for human input
    # The graph will pause here and return control to the caller
    human_response = interrupt(approval_request)
    
    # Process human response
    approved = _parse_human_response(human_response)
    
    if approved:
        return {
            "approved": True,
            "current_node": "execute",
            "messages": [
                AIMessage(content=approval_request),
                HumanMessage(content=f"APPROVED: {human_response}"),
            ],
        }
    else:
        return {
            "approved": False,
            "current_node": "report",
            "messages": [
                AIMessage(content=approval_request),
                HumanMessage(content=f"REJECTED: {human_response}"),
            ],
        }


def _build_approval_request(incident: Any, plan: Any) -> str:
    """Build a clear approval request for the human operator."""
    lines = [
        "=" * 60,
        "🚨 APPROVAL REQUIRED FOR REMEDIATION ACTIONS",
        "=" * 60,
        "",
        "## Incident Summary",
        f"- Service: {incident.service}",
        f"- Symptom: {incident.symptom}",
        f"- Severity: {incident.severity.upper()}",
        "",
        "## Root Cause",
        f"{plan.root_cause or 'Under investigation'}",
        "",
        "## Proposed Actions",
    ]
    
    for i, action in enumerate(plan.actions, 1):
        action_name = action.get("action", "unknown")
        params = action.get("params", {})
        reason = action.get("reason", "")
        risk = action.get("risk", "")
        
        lines.append(f"\n### Action {i}: {action_name}")
        lines.append(f"- Parameters: {params}")
        lines.append(f"- Reason: {reason}")
        lines.append(f"- Risk: {risk}")
    
    if plan.risks:
        lines.append("\n## Overall Risks")
        for risk in plan.risks:
            lines.append(f"- {risk}")
    
    lines.append("\n## Validation Steps (after execution)")
    for step in plan.validation_steps:
        lines.append(f"- {step}")
    
    lines.extend([
        "",
        "=" * 60,
        "Do you approve these actions? (yes/no)",
        "=" * 60,
    ])
    
    return "\n".join(lines)


def _parse_human_response(response: Any) -> bool:
    """Parse human response to determine if approved."""
    if response is None:
        return False
    
    if isinstance(response, bool):
        return response
    
    if isinstance(response, str):
        response_lower = response.lower().strip()
        
        # Check for approval
        approval_words = ["yes", "y", "approve", "approved", "ok", "sim", "s"]
        for word in approval_words:
            if response_lower.startswith(word):
                return True
        
        # Check for rejection
        rejection_words = ["no", "n", "reject", "rejected", "deny", "denied", "não", "nao"]
        for word in rejection_words:
            if response_lower.startswith(word):
                return False
    
    # Default to not approved for safety
    return False

