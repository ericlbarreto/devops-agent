"""Execute node: Runs approved remediation actions.

Only executes after human approval.
In MVP mode, actions are simulated.
"""

from typing import Any

from langchain_core.messages import AIMessage

from src.agent.state import AgentState, ExecutionResult
from src.agent.tools.actions import (
    scale_service,
    restart_service,
    rollback_service,
    increase_connection_pool,
    enable_circuit_breaker,
)


# Map action names to tool functions
ACTION_TOOLS = {
    "scale_service": scale_service,
    "restart_service": restart_service,
    "rollback_service": rollback_service,
    "increase_connection_pool": increase_connection_pool,
    "enable_circuit_breaker": enable_circuit_breaker,
}


def execute_node(state: AgentState) -> dict[str, Any]:
    """Execute approved remediation actions.
    
    Args:
        state: Current graph state with approved plan
        
    Returns:
        Updated state with execution results
    """
    plan = state.plan
    incident = state.incident
    
    # Verify approval
    if not state.approved:
        return {
            "execution": ExecutionResult(
                actions_executed=[],
                results=[{"error": "Execution skipped - not approved"}],
                all_successful=False,
            ),
            "current_node": "report",
            "messages": [
                AIMessage(content="Execution skipped: Actions were not approved."),
            ],
        }
    
    # Execute each action in sequence
    actions_executed = []
    results = []
    all_successful = True
    
    for action in plan.actions:
        action_name = action.get("action", "")
        params = action.get("params", {})
        
        # Fill in service if not specified
        if "service" in params and not params["service"]:
            params["service"] = incident.service
        
        result = _execute_action(action_name, params)
        
        actions_executed.append({
            "action": action_name,
            "params": params,
        })
        results.append(result)
        
        # Check if action failed
        if not result.get("success", False):
            all_successful = False
            # Continue with other actions unless critical failure
            if result.get("critical_failure", False):
                break
    
    # Build execution summary
    execution_summary = _build_execution_summary(actions_executed, results)
    
    return {
        "execution": ExecutionResult(
            actions_executed=actions_executed,
            results=results,
            all_successful=all_successful,
        ),
        "current_node": "validate",
        "messages": [
            AIMessage(content=execution_summary),
        ],
    }


def _execute_action(action_name: str, params: dict) -> dict[str, Any]:
    """Execute a single action using the appropriate tool.
    
    Args:
        action_name: Name of the action to execute
        params: Parameters for the action
        
    Returns:
        Result dictionary from the action tool
    """
    if action_name not in ACTION_TOOLS:
        return {
            "success": False,
            "error": f"Unknown action: {action_name}",
            "available_actions": list(ACTION_TOOLS.keys()),
        }
    
    tool = ACTION_TOOLS[action_name]
    
    try:
        result = tool.invoke(params)
        return result
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "action": action_name,
        }


def _build_execution_summary(
    actions_executed: list[dict], 
    results: list[dict]
) -> str:
    """Build a summary of execution results."""
    lines = [
        "## Execution Summary",
        "",
    ]
    
    for i, (action, result) in enumerate(zip(actions_executed, results), 1):
        action_name = action.get("action", "unknown")
        success = result.get("success", False)
        status = "✅ SUCCESS" if success else "❌ FAILED"
        
        lines.append(f"### Action {i}: {action_name}")
        lines.append(f"- Status: {status}")
        
        if success:
            lines.append(f"- Message: {result.get('message', 'Completed')}")
            if result.get("estimated_time"):
                lines.append(f"- Estimated time: {result['estimated_time']}")
        else:
            lines.append(f"- Error: {result.get('error', 'Unknown error')}")
        
        lines.append("")
    
    # Overall summary
    success_count = sum(1 for r in results if r.get("success", False))
    lines.append(f"**Overall: {success_count}/{len(results)} actions succeeded**")
    
    if success_count == len(results):
        lines.append("\nAll actions completed successfully. Proceeding to validation...")
    else:
        lines.append("\nSome actions failed. Review errors above.")
    
    return "\n".join(lines)

