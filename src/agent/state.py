"""State schema for the SRE incident response graph.

Defines the shared state that flows through all graph nodes.
Uses Pydantic for validation and TypedDict for LangGraph compatibility.
"""

from typing import Annotated, Any, Literal
from operator import add

from pydantic import BaseModel, Field
from langgraph.graph.message import add_messages


# Severity levels for incidents
Severity = Literal["critical", "high", "medium", "low", "unknown"]

# Node names for tracking current position
NodeName = Literal[
    "triage", "investigate", "plan", "approve", "execute", "validate", "report", "end"
]


class IncidentInfo(BaseModel):
    """Information extracted from the initial alert."""
    
    service: str = Field(default="", description="Affected service name")
    symptom: str = Field(default="", description="Primary symptom (e.g., 'high_latency')")
    time_window: str = Field(default="15m", description="Time window for investigation")
    severity: Severity = Field(default="unknown", description="Incident severity level")
    raw_alert: str = Field(default="", description="Original alert message")


class Evidence(BaseModel):
    """Evidence collected during investigation."""
    
    metrics: dict[str, Any] = Field(default_factory=dict, description="Collected metrics data")
    logs: list[dict[str, Any]] = Field(default_factory=list, description="Relevant log entries")
    deploys: list[dict[str, Any]] = Field(default_factory=list, description="Recent deployments")
    hypotheses: list[str] = Field(default_factory=list, description="Working hypotheses")
    root_cause: str = Field(default="", description="Identified root cause")
    investigation_complete: bool = Field(default=False, description="Whether investigation is done")


class ActionPlan(BaseModel):
    """Remediation plan generated from runbooks."""
    
    runbook_used: str = Field(default="", description="Which runbook was referenced")
    actions: list[dict[str, Any]] = Field(default_factory=list, description="Planned actions")
    risks: list[str] = Field(default_factory=list, description="Identified risks")
    validation_steps: list[str] = Field(default_factory=list, description="How to validate fix")
    requires_approval: bool = Field(default=True, description="Whether human approval needed")


class ExecutionResult(BaseModel):
    """Results from action execution."""
    
    actions_executed: list[dict[str, Any]] = Field(
        default_factory=list, description="Actions that were executed"
    )
    results: list[dict[str, Any]] = Field(
        default_factory=list, description="Results of each action"
    )
    all_successful: bool = Field(default=False, description="Whether all actions succeeded")


class ValidationResult(BaseModel):
    """Results from post-action validation."""
    
    metrics_improved: bool = Field(default=False, description="Whether metrics show improvement")
    issue_resolved: bool = Field(default=False, description="Whether issue is resolved")
    validation_details: dict[str, Any] = Field(
        default_factory=dict, description="Detailed validation data"
    )


class AgentState(BaseModel):
    """Complete state for the SRE incident response agent.
    
    This state flows through all nodes of the graph.
    Each node reads what it needs and writes its outputs.
    
    The `messages` field uses a special reducer to append messages.
    """
    
    # Conversation history (uses LangGraph's message reducer)
    messages: Annotated[list[Any], add_messages] = Field(
        default_factory=list,
        description="Conversation history including LLM and tool messages"
    )
    
    # Incident information (set by triage)
    incident: IncidentInfo = Field(
        default_factory=IncidentInfo,
        description="Extracted incident information"
    )
    
    # Evidence (built during investigation)
    evidence: Evidence = Field(
        default_factory=Evidence,
        description="Collected evidence from investigation"
    )
    
    # Action plan (set by plan node)
    plan: ActionPlan = Field(
        default_factory=ActionPlan,
        description="Remediation plan"
    )
    
    # Approval status (set by approve node)
    approved: bool | None = Field(
        default=None,
        description="Human approval status (None = not yet asked)"
    )
    
    # Execution results (set by execute node)
    execution: ExecutionResult = Field(
        default_factory=ExecutionResult,
        description="Results from action execution"
    )
    
    # Validation results (set by validate node)
    validation: ValidationResult = Field(
        default_factory=ValidationResult,
        description="Post-action validation results"
    )
    
    # Final report (set by report node)
    report: str = Field(
        default="",
        description="Final incident report in markdown"
    )
    
    # Current node (for tracking progress)
    current_node: NodeName = Field(
        default="triage",
        description="Current position in the workflow"
    )
    
    # Error tracking
    error: str | None = Field(
        default=None,
        description="Error message if something went wrong"
    )
    
    # Loop counter to prevent infinite loops
    investigation_iterations: int = Field(
        default=0,
        description="Number of investigation iterations"
    )
    
    class Config:
        """Pydantic configuration."""
        arbitrary_types_allowed = True

