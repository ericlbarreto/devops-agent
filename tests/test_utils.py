"""Tests for utility functions."""

import pytest
from datetime import timedelta

from src.agent.utils.time import (
    parse_time_window,
    is_valid_window,
    extract_window_from_text,
    format_duration,
)
from src.agent.utils.io import (
    load_json_fixture,
    load_jsonl_fixture,
    load_runbook,
    list_available_runbooks,
)


class TestTimeUtils:
    """Tests for time utilities."""
    
    def test_parse_time_window_minutes(self):
        """Test parsing minute windows."""
        assert parse_time_window("5m") == timedelta(minutes=5)
        assert parse_time_window("15m") == timedelta(minutes=15)
        assert parse_time_window("30m") == timedelta(minutes=30)
    
    def test_parse_time_window_hours(self):
        """Test parsing hour windows."""
        assert parse_time_window("1h") == timedelta(hours=1)
        assert parse_time_window("6h") == timedelta(hours=6)
        assert parse_time_window("24h") == timedelta(hours=24)
    
    def test_parse_time_window_custom(self):
        """Test parsing custom windows."""
        assert parse_time_window("45m") == timedelta(minutes=45)
        assert parse_time_window("2h") == timedelta(hours=2)
    
    def test_parse_time_window_invalid(self):
        """Test invalid window raises error."""
        with pytest.raises(ValueError):
            parse_time_window("invalid")
        
        with pytest.raises(ValueError):
            parse_time_window("5d")  # Days not supported
    
    def test_is_valid_window(self):
        """Test window validation."""
        assert is_valid_window("15m") is True
        assert is_valid_window("1h") is True
        assert is_valid_window("invalid") is False
    
    def test_extract_window_from_text_english(self):
        """Test extracting window from English text."""
        assert extract_window_from_text("last 15 minutes") == "15m"
        assert extract_window_from_text("past 30 min") == "30m"
        assert extract_window_from_text("last 2 hours") == "2h"
        assert extract_window_from_text("past hour") == "1h"
    
    def test_extract_window_from_text_portuguese(self):
        """Test extracting window from Portuguese text."""
        assert extract_window_from_text("últimos 15 minutos") == "15m"
        assert extract_window_from_text("últimos 30 min") == "30m"
        assert extract_window_from_text("última hora") == "1h"
    
    def test_extract_window_from_text_not_found(self):
        """Test when no window found."""
        # Should return None for text without time window
        result = extract_window_from_text("some random text")
        assert result is None
    
    def test_format_duration(self):
        """Test duration formatting."""
        assert format_duration(timedelta(seconds=30)) == "30 seconds"
        assert format_duration(timedelta(minutes=1)) == "1 minute"
        assert format_duration(timedelta(minutes=15)) == "15 minutes"
        assert format_duration(timedelta(hours=1)) == "1 hour"
        assert format_duration(timedelta(hours=3)) == "3 hours"


class TestIOUtils:
    """Tests for I/O utilities."""
    
    def test_load_json_fixture(self):
        """Test loading JSON fixture."""
        data = load_json_fixture("metrics_high_latency.json")
        
        assert "payments-api" in data
        assert "orders-api" in data
    
    def test_load_json_fixture_not_found(self):
        """Test loading nonexistent fixture."""
        with pytest.raises(FileNotFoundError):
            load_json_fixture("nonexistent.json")
    
    def test_load_jsonl_fixture(self):
        """Test loading JSONL fixture."""
        data = load_jsonl_fixture("logs_high_latency.jsonl")
        
        assert isinstance(data, list)
        assert len(data) > 0
        assert "message" in data[0]
    
    def test_load_jsonl_fixture_not_found(self):
        """Test loading nonexistent JSONL fixture."""
        with pytest.raises(FileNotFoundError):
            load_jsonl_fixture("nonexistent.jsonl")
    
    def test_load_runbook(self):
        """Test loading runbook."""
        content = load_runbook("high_latency")
        
        assert "High Latency" in content
        assert "Symptoms" in content
        assert "Actions" in content
    
    def test_load_runbook_not_found(self):
        """Test loading nonexistent runbook."""
        with pytest.raises(FileNotFoundError):
            load_runbook("nonexistent")
    
    def test_list_available_runbooks(self):
        """Test listing available runbooks."""
        runbooks = list_available_runbooks()
        
        assert "high_latency" in runbooks
        assert "error_spike" in runbooks
        assert "queue_backlog" in runbooks

