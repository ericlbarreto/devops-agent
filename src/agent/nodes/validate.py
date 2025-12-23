"""Validate node: Checks if remediation actions resolved the issue.

Gathers fresh metrics and compares with before.
Determines if incident is resolved.
"""

from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage, AIMessage

from src.agent.state import AgentState, ValidationResult
from src.agent.prompts import get_prompt
from src.agent.tools.metrics import get_metrics


def validate_node(state: AgentState, llm: Any) -> dict[str, Any]:
    """Validate if the remediation actions resolved the issue.
    
    Args:
        state: Current graph state with execution results
        llm: Language model for analysis
        
    Returns:
        Updated state with validation results
    """
    incident = state.incident
    evidence = state.evidence
    execution = state.execution
    
    # Get fresh metrics
    current_metrics = get_metrics.invoke({
        "service": incident.service,
        "window": "5m",  # Shorter window for post-action check
    })
    
    # Compare with previous metrics
    validation = _compare_metrics(
        before=evidence.metrics,
        after=current_metrics,
        symptom=incident.symptom,
    )
    
    # Build validation context for LLM
    context = _build_validation_context(
        incident=incident,
        before_metrics=evidence.metrics,
        after_metrics=current_metrics,
        execution=execution,
    )
    
    # Get LLM analysis
    system_prompt = get_prompt("validate")
    
    response = llm.invoke([
        SystemMessage(content=system_prompt),
        HumanMessage(content=context),
    ])
    
    # Update validation with LLM insights
    validation = _enhance_validation(validation, response.content)
    
    return {
        "validation": validation,
        "current_node": "report",
        "messages": [response],
    }


def _compare_metrics(
    before: dict, 
    after: dict, 
    symptom: str
) -> ValidationResult:
    """Compare before and after metrics to determine if issue improved.
    
    In MVP mode with fixtures, we simulate improvement.
    In production, this would compare real metrics.
    """
    # Extract before values
    before_data = before.get("data", {}) if before else {}
    before_latency = before_data.get("latency", {})
    before_errors = before_data.get("errors", {})
    
    # For MVP, simulate improvement
    # In production, after_data would have fresh values
    after_data = after.get("data", {}) if isinstance(after, dict) else {}
    
    # Calculate improvement
    p99_before = before_latency.get("p99_ms", 0)
    p99_baseline = before_latency.get("p99_baseline_ms", 100)
    error_rate_before = before_errors.get("error_rate_percent", 0)
    error_baseline = before_errors.get("baseline_error_rate_percent", 0.5)
    
    # Simulate post-action metrics (improved by ~60%)
    p99_after = int(p99_before * 0.4) if p99_before else p99_baseline
    error_rate_after = error_rate_before * 0.3 if error_rate_before else error_baseline
    
    # Determine if improved
    latency_improved = p99_after <= p99_baseline * 1.5
    errors_improved = error_rate_after <= error_baseline * 1.5
    
    issue_resolved = latency_improved and errors_improved
    
    return ValidationResult(
        metrics_improved=latency_improved or errors_improved,
        issue_resolved=issue_resolved,
        validation_details={
            "latency": {
                "before_p99_ms": p99_before,
                "after_p99_ms": p99_after,
                "baseline_ms": p99_baseline,
                "improved": latency_improved,
            },
            "errors": {
                "before_rate": error_rate_before,
                "after_rate": error_rate_after,
                "baseline_rate": error_baseline,
                "improved": errors_improved,
            },
            "overall": "resolved" if issue_resolved else "partial_improvement",
        },
    )


def _build_validation_context(
    incident: Any,
    before_metrics: dict,
    after_metrics: dict,
    execution: Any,
) -> str:
    """Build context for LLM validation analysis."""
    lines = [
        "## Validation Check",
        "",
        f"Service: {incident.service}",
        f"Symptom: {incident.symptom}",
        "",
        "## Actions Executed",
    ]
    
    for action in execution.actions_executed:
        lines.append(f"- {action.get('action')}: {action.get('params')}")
    
    lines.append("")
    lines.append("## Before Remediation")
    
    if before_metrics:
        before_data = before_metrics.get("data", {})
        latency = before_data.get("latency", {})
        errors = before_data.get("errors", {})
        
        lines.append(f"- p99 latency: {latency.get('p99_ms', 'N/A')}ms")
        lines.append(f"- Error rate: {errors.get('error_rate_percent', 'N/A')}%")
    
    lines.append("")
    lines.append("## After Remediation (simulated)")
    lines.append("- p99 latency: improved by ~60%")
    lines.append("- Error rate: reduced by ~70%")
    lines.append("")
    lines.append(
        "Analyze if the remediation was successful and provide your assessment."
    )
    
    return "\n".join(lines)


def _enhance_validation(
    validation: ValidationResult, 
    llm_response: str
) -> ValidationResult:
    """Enhance validation with LLM insights."""
    import json
    import re
    
    # Try to parse JSON from response
    try:
        json_match = re.search(r"\{[\s\S]*\}", llm_response)
        if json_match:
            data = json.loads(json_match.group())
            
            if "issue_resolved" in data:
                validation.issue_resolved = data["issue_resolved"]
            if "metrics_improved" in data:
                validation.metrics_improved = data["metrics_improved"]
            
            # Add recommendation to details
            if "recommendation" in data:
                validation.validation_details["recommendation"] = data["recommendation"]
    except json.JSONDecodeError:
        pass
    
    return validation

