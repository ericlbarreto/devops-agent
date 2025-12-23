"""Tests for agent tools.

Tests that tools:
- Return valid data
- Handle invalid inputs gracefully
- Work with fixtures correctly
"""

import pytest
from src.agent.tools.metrics import get_metrics
from src.agent.tools.logs import search_logs
from src.agent.tools.deploys import get_recent_deploys
from src.agent.tools.actions import (
    scale_service,
    restart_service,
    rollback_service,
    increase_connection_pool,
    enable_circuit_breaker,
)


class TestMetricsTool:
    """Tests for get_metrics tool."""
    
    def test_get_metrics_valid_service(self):
        """Test getting metrics for a valid service."""
        result = get_metrics.invoke({"service": "payments-api", "window": "15m"})
        
        assert "error" not in result
        assert result["service"] == "payments-api"
        assert result["window"] == "15m"
        assert "data" in result
        assert "analysis" in result
    
    def test_get_metrics_includes_latency(self):
        """Test that metrics include latency data."""
        result = get_metrics.invoke({"service": "payments-api", "window": "15m"})
        
        data = result["data"]
        assert "latency" in data
        assert "p50_ms" in data["latency"]
        assert "p95_ms" in data["latency"]
        assert "p99_ms" in data["latency"]
    
    def test_get_metrics_includes_errors(self):
        """Test that metrics include error data."""
        result = get_metrics.invoke({"service": "payments-api", "window": "15m"})
        
        data = result["data"]
        assert "errors" in data
        assert "error_rate_percent" in data["errors"]
    
    def test_get_metrics_includes_resources(self):
        """Test that metrics include resource data."""
        result = get_metrics.invoke({"service": "payments-api", "window": "15m"})
        
        data = result["data"]
        assert "resources" in data
        assert "cpu_percent" in data["resources"]
        assert "memory_percent" in data["resources"]
    
    def test_get_metrics_invalid_service(self):
        """Test error handling for invalid service."""
        result = get_metrics.invoke({"service": "nonexistent-api", "window": "15m"})
        
        assert "error" in result
        assert "available_services" in result
    
    def test_get_metrics_invalid_window(self):
        """Test error handling for invalid time window."""
        result = get_metrics.invoke({"service": "payments-api", "window": "invalid"})
        
        assert "error" in result
        assert "valid_windows" in result
    
    def test_get_metrics_analysis_detects_anomalies(self):
        """Test that analysis detects anomalies in metrics."""
        result = get_metrics.invoke({"service": "payments-api", "window": "15m"})
        
        analysis = result["analysis"]
        assert "anomalies" in analysis
        assert len(analysis["anomalies"]) > 0  # payments-api has high latency


class TestLogsTool:
    """Tests for search_logs tool."""
    
    def test_search_logs_valid_service(self):
        """Test searching logs for a valid service."""
        result = search_logs.invoke({
            "service": "payments-api",
            "query": "",
            "window": "15m",
        })
        
        assert "error" not in result or result.get("logs") is not None
        assert result["service"] == "payments-api"
    
    def test_search_logs_filter_by_level(self):
        """Test filtering logs by level."""
        result = search_logs.invoke({
            "service": "payments-api",
            "query": "",
            "window": "15m",
            "level": "ERROR",
        })
        
        # All returned logs should be ERROR level
        for log in result.get("logs", []):
            assert log.get("level") == "ERROR"
    
    def test_search_logs_filter_by_query(self):
        """Test filtering logs by query string."""
        result = search_logs.invoke({
            "service": "payments-api",
            "query": "timeout",
            "window": "15m",
        })
        
        # All returned logs should contain 'timeout'
        for log in result.get("logs", []):
            assert "timeout" in log.get("message", "").lower()
    
    def test_search_logs_includes_analysis(self):
        """Test that log search includes analysis."""
        result = search_logs.invoke({
            "service": "payments-api",
            "query": "",
            "window": "15m",
        })
        
        assert "analysis" in result
        assert "error_types" in result["analysis"]
        assert "level_counts" in result["analysis"]
    
    def test_search_logs_invalid_window(self):
        """Test error handling for invalid window."""
        result = search_logs.invoke({
            "service": "payments-api",
            "query": "",
            "window": "invalid",
        })
        
        assert "error" in result
    
    def test_search_logs_respects_limit(self):
        """Test that limit parameter is respected."""
        result = search_logs.invoke({
            "service": "payments-api",
            "query": "",
            "window": "15m",
            "limit": 5,
        })
        
        assert len(result.get("logs", [])) <= 5


class TestDeploysTool:
    """Tests for get_recent_deploys tool."""
    
    def test_get_deploys_valid_service(self):
        """Test getting deploys for a valid service."""
        result = get_recent_deploys.invoke({
            "service": "payments-api",
            "window": "24h",
        })
        
        assert "error" not in result
        assert result["service"] == "payments-api"
        assert "deploys" in result
        assert len(result["deploys"]) > 0
    
    def test_get_deploys_includes_version_info(self):
        """Test that deploys include version information."""
        result = get_recent_deploys.invoke({
            "service": "payments-api",
            "window": "24h",
        })
        
        for deploy in result["deploys"]:
            assert "version" in deploy
            assert "timestamp" in deploy
            assert "author" in deploy
    
    def test_get_deploys_includes_rollback_info(self):
        """Test that deploys include rollback availability."""
        result = get_recent_deploys.invoke({
            "service": "payments-api",
            "window": "24h",
        })
        
        assert "rollback_available" in result
        assert "latest_version" in result
    
    def test_get_deploys_includes_analysis(self):
        """Test that deploy results include analysis."""
        result = get_recent_deploys.invoke({
            "service": "payments-api",
            "window": "24h",
        })
        
        assert "analysis" in result
        # payments-api has recent deploy, so should have risk indicators
        assert "risk_indicators" in result["analysis"]
    
    def test_get_deploys_invalid_service(self):
        """Test error handling for invalid service."""
        result = get_recent_deploys.invoke({
            "service": "nonexistent-api",
            "window": "24h",
        })
        
        assert "error" in result
        assert "available_services" in result


class TestActionTools:
    """Tests for action tools (simulated)."""
    
    def test_scale_service_valid(self):
        """Test scaling a service."""
        result = scale_service.invoke({
            "service": "payments-api",
            "replicas": 5,
        })
        
        assert result["success"] is True
        assert result["action"] == "scale"
        assert result["replicas"] == 5
        assert "SIMULATED" in result["message"]
    
    def test_scale_service_invalid_replicas_low(self):
        """Test scale fails with invalid low replicas."""
        result = scale_service.invoke({
            "service": "payments-api",
            "replicas": 0,
        })
        
        assert result["success"] is False
        assert "error" in result
    
    def test_scale_service_invalid_replicas_high(self):
        """Test scale fails with too many replicas."""
        result = scale_service.invoke({
            "service": "payments-api",
            "replicas": 100,
        })
        
        assert result["success"] is False
        assert "error" in result
    
    def test_restart_service_rolling(self):
        """Test rolling restart."""
        result = restart_service.invoke({
            "service": "payments-api",
            "strategy": "rolling",
        })
        
        assert result["success"] is True
        assert result["strategy"] == "rolling"
    
    def test_restart_service_full(self):
        """Test full restart."""
        result = restart_service.invoke({
            "service": "payments-api",
            "strategy": "full",
        })
        
        assert result["success"] is True
        assert result["strategy"] == "full"
    
    def test_restart_service_invalid_strategy(self):
        """Test restart fails with invalid strategy."""
        result = restart_service.invoke({
            "service": "payments-api",
            "strategy": "invalid",
        })
        
        assert result["success"] is False
    
    def test_rollback_service(self):
        """Test service rollback."""
        result = rollback_service.invoke({
            "service": "payments-api",
            "target_version": "v2.4.0",
        })
        
        assert result["success"] is True
        assert result["action"] == "rollback"
        assert result["target_version"] == "v2.4.0"
    
    def test_rollback_service_no_version(self):
        """Test rollback to previous version."""
        result = rollback_service.invoke({
            "service": "payments-api",
        })
        
        assert result["success"] is True
        assert result["target_version"] == "previous"
    
    def test_increase_connection_pool(self):
        """Test increasing connection pool."""
        result = increase_connection_pool.invoke({
            "service": "payments-api",
            "new_size": 100,
        })
        
        assert result["success"] is True
        assert result["new_size"] == 100
    
    def test_increase_connection_pool_invalid(self):
        """Test connection pool fails with invalid size."""
        result = increase_connection_pool.invoke({
            "service": "payments-api",
            "new_size": 5,  # Too low
        })
        
        assert result["success"] is False
    
    def test_enable_circuit_breaker(self):
        """Test enabling circuit breaker."""
        result = enable_circuit_breaker.invoke({
            "service": "payments-api",
            "dependency": "postgres-primary",
        })
        
        assert result["success"] is True
        assert result["dependency"] == "postgres-primary"

