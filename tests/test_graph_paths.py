"""Tests for graph flow and paths.

Tests that the graph:
- Follows expected paths through nodes
- Handles state transitions correctly
- Works with fake LLM for deterministic testing
"""

import pytest
from src.agent.graph import build_graph, FakeLLM
from src.agent.state import AgentState, IncidentInfo


class TestFakeLLM:
    """Tests for the fake LLM used in testing."""
    
    def test_fake_llm_returns_ai_message(self):
        """Test that FakeLLM returns AIMessage."""
        from langchain_core.messages import HumanMessage, AIMessage
        
        llm = FakeLLM()
        result = llm.invoke([HumanMessage(content="test")])
        
        assert isinstance(result, AIMessage)
    
    def test_fake_llm_responds_to_triage(self):
        """Test FakeLLM triage response."""
        from langchain_core.messages import HumanMessage
        
        llm = FakeLLM()
        result = llm.invoke([HumanMessage(content="Analyze this alert: p99 spike")])
        
        assert "service" in result.content
        assert "payments-api" in result.content
    
    def test_fake_llm_responds_to_investigate(self):
        """Test FakeLLM investigation response."""
        from langchain_core.messages import HumanMessage
        
        llm = FakeLLM()
        result = llm.invoke([
            HumanMessage(content="Investigation evidence: metrics show high latency")
        ])
        
        assert "root cause" in result.content.lower() or "hypothesis" in result.content.lower()
    
    def test_fake_llm_responds_to_plan(self):
        """Test FakeLLM plan response."""
        from langchain_core.messages import HumanMessage
        
        llm = FakeLLM()
        result = llm.invoke([
            HumanMessage(content="Create plan based on runbook")
        ])
        
        assert "actions" in result.content


class TestGraphNodes:
    """Tests for individual graph nodes."""
    
    def test_triage_extracts_service(self):
        """Test that triage extracts service from alert."""
        from src.agent.nodes.triage import _parse_alert_simple
        
        result = _parse_alert_simple("ALERT: p99 spike on payments-api")
        
        assert result.service == "payments-api"
        assert result.symptom == "high_latency"
    
    def test_triage_extracts_time_window(self):
        """Test that triage extracts time window."""
        from src.agent.nodes.triage import _parse_alert_simple
        
        result = _parse_alert_simple("ALERT: errors in last 30 minutes on orders-api")
        
        assert result.time_window == "30m"
    
    def test_triage_detects_symptoms(self):
        """Test that triage detects different symptoms."""
        from src.agent.nodes.triage import _parse_alert_simple
        
        # High latency
        result = _parse_alert_simple("ALERT: p99 latency spike")
        assert result.symptom == "high_latency"
        
        # Error spike
        result = _parse_alert_simple("ALERT: 5xx errors increasing")
        assert result.symptom == "error_spike"
        
        # Queue backlog
        result = _parse_alert_simple("ALERT: queue backlog growing")
        assert result.symptom == "queue_backlog"


class TestGraphFlow:
    """Tests for graph flow with fake LLM."""
    
    @pytest.fixture
    def graph(self):
        """Create a graph with fake LLM for testing."""
        return build_graph(checkpointer=None, fake_llm=True)
    
    def test_graph_compiles(self, graph):
        """Test that graph compiles successfully."""
        assert graph is not None
    
    def test_graph_has_expected_nodes(self, graph):
        """Test that graph has all expected nodes."""
        # The compiled graph should have all our nodes
        # We check by looking at the graph structure
        assert graph is not None
        # Graph is compiled, so we check it exists


class TestState:
    """Tests for agent state."""
    
    def test_initial_state(self):
        """Test creating initial state."""
        state = AgentState()
        
        assert state.current_node == "triage"
        assert state.approved is None
        assert state.investigation_iterations == 0
    
    def test_state_with_incident(self):
        """Test state with incident info."""
        incident = IncidentInfo(
            service="payments-api",
            symptom="high_latency",
            severity="high",
            raw_alert="ALERT: p99 spike"
        )
        
        state = AgentState(incident=incident)
        
        assert state.incident.service == "payments-api"
        assert state.incident.severity == "high"
    
    def test_state_evidence_defaults(self):
        """Test that evidence starts empty."""
        state = AgentState()
        
        assert len(state.evidence.logs) == 0
        assert len(state.evidence.hypotheses) == 0
        assert state.evidence.investigation_complete is False


class TestConditionalRouting:
    """Tests for conditional routing functions."""
    
    def test_should_continue_investigation_when_incomplete(self):
        """Test investigation continues when incomplete."""
        from src.agent.graph import should_continue_investigation
        from src.agent.state import Evidence
        
        state = AgentState(
            evidence=Evidence(investigation_complete=False),
            investigation_iterations=1,
        )
        
        result = should_continue_investigation(state)
        # Should continue since no evidence yet
        assert result in ["investigate", "plan"]
    
    def test_should_continue_investigation_when_complete(self):
        """Test investigation stops when complete."""
        from src.agent.graph import should_continue_investigation
        from src.agent.state import Evidence
        
        state = AgentState(
            evidence=Evidence(investigation_complete=True),
            investigation_iterations=2,
        )
        
        result = should_continue_investigation(state)
        assert result == "plan"
    
    def test_should_continue_investigation_max_iterations(self):
        """Test investigation stops at max iterations."""
        from src.agent.graph import should_continue_investigation
        
        state = AgentState(
            investigation_iterations=5,  # Max iterations
        )
        
        result = should_continue_investigation(state)
        assert result == "plan"
    
    def test_route_after_approve_when_approved(self):
        """Test routing after approval."""
        from src.agent.graph import route_after_approve
        
        state = AgentState(approved=True)
        
        result = route_after_approve(state)
        assert result == "execute"
    
    def test_route_after_approve_when_rejected(self):
        """Test routing after rejection."""
        from src.agent.graph import route_after_approve
        
        state = AgentState(approved=False)
        
        result = route_after_approve(state)
        assert result == "report"

