"""Report node: Generates final incident report.

Creates a comprehensive markdown report summarizing the incident.
This is the final node in the workflow.
"""

from datetime import datetime
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage, AIMessage

from src.agent.state import AgentState
from src.agent.prompts import get_prompt


def report_node(state: AgentState, llm: Any) -> dict[str, Any]:
    """Generate final incident report.
    
    Args:
        state: Current graph state with all incident data
        llm: Language model for report generation
        
    Returns:
        Updated state with final report
    """
    # Build report context
    context = _build_report_context(state)
    
    # Generate report with LLM
    system_prompt = get_prompt("report")
    
    response = llm.invoke([
        SystemMessage(content=system_prompt),
        HumanMessage(content=context),
    ])
    
    # Extract and format report
    report = _format_report(response.content, state)
    
    return {
        "report": report,
        "current_node": "end",
        "messages": [response],
    }


def _build_report_context(state: AgentState) -> str:
    """Build context for report generation."""
    incident = state.incident
    evidence = state.evidence
    plan = state.plan
    execution = state.execution
    validation = state.validation
    
    lines = [
        "Generate an incident report based on the following information:",
        "",
        "## Incident Details",
        f"- Service: {incident.service}",
        f"- Symptom: {incident.symptom}",
        f"- Severity: {incident.severity}",
        f"- Time Window: {incident.time_window}",
        f"- Original Alert: {incident.raw_alert}",
        "",
        "## Investigation Findings",
        f"- Root Cause: {evidence.root_cause or plan.root_cause}",
        "",
    ]
    
    # Add hypotheses
    if evidence.hypotheses:
        lines.append("### Hypotheses Explored")
        for h in evidence.hypotheses[:5]:
            lines.append(f"- {h}")
        lines.append("")
    
    # Add metrics anomalies
    if evidence.metrics:
        analysis = evidence.metrics.get("analysis", {})
        if analysis.get("anomalies"):
            lines.append("### Detected Anomalies")
            for a in analysis["anomalies"]:
                lines.append(f"- {a}")
            lines.append("")
    
    # Add plan info
    lines.append("## Remediation Plan")
    lines.append(f"- Runbook Used: {plan.runbook_used or 'auto-selected'}")
    lines.append(f"- Approved: {'Yes' if state.approved else 'No'}")
    lines.append("")
    
    if plan.actions:
        lines.append("### Planned Actions")
        for action in plan.actions:
            lines.append(f"- {action.get('action')}: {action.get('reason', '')}")
        lines.append("")
    
    # Add execution results
    if state.approved and execution.actions_executed:
        lines.append("## Execution Results")
        lines.append(f"- All Successful: {'Yes' if execution.all_successful else 'No'}")
        lines.append("")
        
        for i, (action, result) in enumerate(
            zip(execution.actions_executed, execution.results), 1
        ):
            status = "✅" if result.get("success") else "❌"
            lines.append(f"{i}. {status} {action.get('action')}")
            if result.get("message"):
                lines.append(f"   - {result['message']}")
        lines.append("")
    
    # Add validation results
    if validation.validation_details:
        lines.append("## Validation")
        lines.append(f"- Issue Resolved: {'Yes' if validation.issue_resolved else 'No'}")
        lines.append(f"- Metrics Improved: {'Yes' if validation.metrics_improved else 'No'}")
        
        details = validation.validation_details
        if "latency" in details:
            lat = details["latency"]
            lines.append(
                f"- Latency: {lat.get('before_p99_ms')}ms → "
                f"{lat.get('after_p99_ms')}ms (baseline: {lat.get('baseline_ms')}ms)"
            )
        lines.append("")
    
    return "\n".join(lines)


def _format_report(llm_report: str, state: AgentState) -> str:
    """Format and enhance the LLM-generated report."""
    incident = state.incident
    timestamp = datetime.utcnow().isoformat() + "Z"
    
    # Add header
    header = [
        "# Incident Report",
        "",
        f"**Generated:** {timestamp}",
        f"**Service:** {incident.service}",
        f"**Severity:** {incident.severity.upper()}",
        f"**Status:** {'RESOLVED' if state.validation.issue_resolved else 'ONGOING'}",
        "",
        "---",
        "",
    ]
    
    # Add footer
    footer = [
        "",
        "---",
        "",
        "## Metadata",
        f"- Investigation Iterations: {state.investigation_iterations}",
        f"- Actions Executed: {len(state.execution.actions_executed)}",
        f"- Runbook Used: {state.plan.runbook_used or 'auto-selected'}",
        "",
        "*Report generated by SRE LangGraph Agent*",
    ]
    
    return "\n".join(header) + llm_report + "\n".join(footer)

