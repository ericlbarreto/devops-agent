"""Pytest configuration and fixtures."""

import os
import sys
from pathlib import Path

import pytest

# Add project root to path for imports
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# Set environment for testing
os.environ["USE_FAKE_LLM"] = "1"


@pytest.fixture
def sample_alert():
    """Sample alert for testing."""
    return "ALERT: p99 latency spike detected on payments-api. Current p99 is 850ms (baseline: 200ms). Timeouts increasing in the last 15 minutes."


@pytest.fixture
def sample_incident():
    """Sample incident info for testing."""
    from src.agent.state import IncidentInfo
    
    return IncidentInfo(
        service="payments-api",
        symptom="high_latency",
        time_window="15m",
        severity="high",
        raw_alert="ALERT: p99 spike on payments-api",
    )


@pytest.fixture
def sample_state(sample_incident):
    """Sample agent state for testing."""
    from src.agent.state import AgentState
    
    return AgentState(incident=sample_incident)

