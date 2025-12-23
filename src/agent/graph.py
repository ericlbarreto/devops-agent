"""LangGraph graph builder for the SRE incident response agent.

Builds and compiles the state graph with all nodes and edges.
Supports SQLite checkpointing for pause/resume functionality.
"""

import os
from pathlib import Path
from typing import Any, Literal
from functools import partial

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.sqlite import SqliteSaver

from src.agent.state import AgentState
from src.agent.nodes.triage import triage_node
from src.agent.nodes.investigate import investigate_node
from src.agent.nodes.plan import plan_node
from src.agent.nodes.approve import approve_node
from src.agent.nodes.execute import execute_node
from src.agent.nodes.validate import validate_node
from src.agent.nodes.report import report_node

# Load environment variables
load_dotenv()


def get_llm(fake: bool = False) -> Any:
    """Get the language model to use.
    
    Args:
        fake: If True, returns a fake LLM for testing
        
    Returns:
        Language model instance
    """
    use_fake = fake or os.getenv("USE_FAKE_LLM", "0") == "1"
    
    if use_fake:
        return FakeLLM()
    
    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    return ChatOpenAI(model=model, temperature=0)


class FakeLLM:
    """Fake LLM for testing without API calls.
    
    Returns deterministic responses for testing the graph flow.
    """
    
    def __init__(self):
        self._call_count = 0
    
    def invoke(self, messages: list) -> Any:
        """Return a fake response based on context."""
        from langchain_core.messages import AIMessage
        
        self._call_count += 1
        
        # Analyze messages to determine which node is calling
        content = str(messages[-1].content if messages else "")
        
        if "triage" in content.lower() or "alert" in content.lower():
            return AIMessage(content="""{
                "service": "payments-api",
                "symptom": "high_latency",
                "time_window": "15m",
                "severity": "high",
                "reasoning": "Alert indicates p99 latency spike in payments-api"
            }""")
        
        if "investigate" in content.lower() or "evidence" in content.lower():
            return AIMessage(content="""Based on the evidence:

Root cause: Database connection pool exhaustion causing query timeouts.

The metrics show the DB connection pool at 48/50 (96% utilization),
combined with high query latency (120ms average) and timeout errors in logs.

The recent deploy at 10:15 modified retry logic which may have increased
connection holding time.

Hypothesis: The retry logic change is holding connections longer, exhausting the pool.""")
        
        if "plan" in content.lower() or "runbook" in content.lower():
            return AIMessage(content="""{
                "root_cause": "Database connection pool exhaustion due to retry logic change",
                "actions": [
                    {
                        "action": "increase_connection_pool",
                        "params": {"service": "payments-api", "new_size": 100},
                        "reason": "Immediate relief for connection exhaustion",
                        "risk": "Increased database load"
                    },
                    {
                        "action": "rollback_service",
                        "params": {"service": "payments-api", "target_version": "v2.4.0"},
                        "reason": "Revert problematic retry logic change",
                        "risk": "New retry feature will be unavailable"
                    }
                ],
                "validation_steps": [
                    "Monitor connection pool utilization",
                    "Check p99 latency returns to baseline",
                    "Verify error rate decreases"
                ],
                "estimated_resolution_time": "10 minutes"
            }""")
        
        if "validate" in content.lower() or "validation" in content.lower():
            return AIMessage(content="""{
                "issue_resolved": true,
                "metrics_improved": true,
                "details": "p99 latency returned to 180ms (within baseline), error rate at 0.4%",
                "recommendation": "Continue monitoring for next hour. Schedule post-mortem."
            }""")
        
        if "report" in content.lower():
            return AIMessage(content="""## Summary

An incident occurred in the payments-api service where p99 latency spiked to 850ms
(4.25x the baseline of 200ms). The root cause was identified as database connection
pool exhaustion triggered by a recent deployment that modified retry logic.

## Timeline

- **10:15** - Deploy v2.4.1 with retry logic changes
- **10:28** - Alert triggered for p99 latency spike
- **10:30** - Investigation began
- **10:35** - Root cause identified
- **10:40** - Remediation actions approved and executed
- **10:45** - Metrics returned to normal

## Root Cause

The deployment at 10:15 introduced new retry logic that held database connections
longer during retries. With the connection pool at 50 connections, this caused
pool exhaustion under normal load, leading to query timeouts.

## Impact

- Duration: ~30 minutes
- Error rate peaked at 2.3%
- Approximately 145 timeout errors occurred

## Resolution

1. Increased connection pool size to 100 (temporary)
2. Rolled back to version v2.4.0

## Lessons Learned

1. Retry logic changes need load testing before production
2. Connection pool monitoring alerts should trigger earlier
3. Consider circuit breaker for database connections""")
        
        # Default response
        return AIMessage(content="Analysis complete. Proceeding to next step.")
    
    def bind_tools(self, tools: list) -> "FakeLLM":
        """Return self since fake LLM doesn't use tools."""
        return self


def should_continue_investigation(state: AgentState) -> Literal["investigate", "plan"]:
    """Decide whether to continue investigating or move to planning."""
    if state.evidence.investigation_complete:
        return "plan"
    
    if state.investigation_iterations >= 5:
        return "plan"
    
    # Check if we have enough evidence
    has_metrics = bool(state.evidence.metrics)
    has_logs = len(state.evidence.logs) > 0
    has_hypothesis = len(state.evidence.hypotheses) > 0
    
    if has_metrics and has_logs and has_hypothesis:
        return "plan"
    
    return "investigate"


def route_after_approve(state: AgentState) -> Literal["execute", "report"]:
    """Route based on approval status."""
    if state.approved:
        return "execute"
    return "report"


def build_graph(checkpointer: Any = None, fake_llm: bool = False) -> StateGraph:
    """Build the SRE incident response graph.
    
    Args:
        checkpointer: Optional checkpointer for persistence
        fake_llm: Whether to use fake LLM for testing
        
    Returns:
        Compiled state graph
    """
    # Get LLM
    llm = get_llm(fake=fake_llm)
    
    # Create graph with state schema
    graph = StateGraph(AgentState)
    
    # Add nodes (wrap with LLM where needed)
    graph.add_node("triage", partial(triage_node, llm=llm))
    graph.add_node("investigate", partial(investigate_node, llm=llm))
    graph.add_node("plan", partial(plan_node, llm=llm))
    graph.add_node("approve", approve_node)
    graph.add_node("execute", execute_node)
    graph.add_node("validate", partial(validate_node, llm=llm))
    graph.add_node("report", partial(report_node, llm=llm))
    
    # Add edges
    # Start -> Triage
    graph.add_edge(START, "triage")
    
    # Triage -> Investigate
    graph.add_edge("triage", "investigate")
    
    # Investigate -> (continue or plan)
    graph.add_conditional_edges(
        "investigate",
        should_continue_investigation,
        {
            "investigate": "investigate",
            "plan": "plan",
        }
    )
    
    # Plan -> Approve
    graph.add_edge("plan", "approve")
    
    # Approve -> (execute or report)
    graph.add_conditional_edges(
        "approve",
        route_after_approve,
        {
            "execute": "execute",
            "report": "report",
        }
    )
    
    # Execute -> Validate
    graph.add_edge("execute", "validate")
    
    # Validate -> Report
    graph.add_edge("validate", "report")
    
    # Report -> End
    graph.add_edge("report", END)
    
    # Compile with optional checkpointer
    if checkpointer:
        return graph.compile(checkpointer=checkpointer)
    
    return graph.compile()


def get_sqlite_checkpointer() -> SqliteSaver:
    """Get SQLite checkpointer for persistence.
    
    Creates data directory if it doesn't exist.
    """
    from src.agent.utils.io import get_project_root
    
    data_dir = get_project_root() / "data"
    data_dir.mkdir(exist_ok=True)
    
    db_path = data_dir / "checkpoints.db"
    
    # SqliteSaver expects a connection string
    return SqliteSaver.from_conn_string(str(db_path))


def create_agent(with_persistence: bool = True, fake_llm: bool = False):
    """Create the SRE agent with all components configured.
    
    Args:
        with_persistence: Whether to enable SQLite persistence
        fake_llm: Whether to use fake LLM for testing
        
    Returns:
        Compiled graph ready for execution
    """
    checkpointer = None
    
    if with_persistence:
        checkpointer = get_sqlite_checkpointer()
    
    return build_graph(checkpointer=checkpointer, fake_llm=fake_llm)

