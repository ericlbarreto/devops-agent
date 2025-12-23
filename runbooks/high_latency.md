# Runbook: High Latency Incident

## Symptoms
- p99 latency significantly above baseline (>2x normal)
- Increased timeout errors in logs
- Possible queue buildup

## Severity Classification

| Condition | Severity |
|-----------|----------|
| p99 > 5x baseline | CRITICAL |
| p99 > 3x baseline | HIGH |
| p99 > 2x baseline | MEDIUM |
| p99 > 1.5x baseline | LOW |

## Investigation Steps

### 1. Check Resource Utilization
- CPU usage above 80%? → Possible compute bottleneck
- Memory usage above 85%? → Possible memory pressure
- DB connection pool exhausted? → Database bottleneck

### 2. Analyze Database Performance
- Check slow query logs
- Look for connection pool exhaustion
- Verify database replica lag

### 3. Review Recent Deployments
- Any deploy in the last 30 minutes?
- Check if rollback is available
- Review changed files for suspicious modifications

### 4. Check Dependencies
- Verify upstream service health
- Check for circuit breaker activations
- Review dependency latencies

## Recommended Actions

### If Database Connection Pool Exhausted
1. **Scale horizontally** (add more instances) - REQUIRES APPROVAL
2. **Increase connection pool size** (temporary) - REQUIRES APPROVAL
3. **Identify and kill long-running queries** - REQUIRES APPROVAL

### If Recent Deploy Caused Issue
1. **Rollback to previous version** - REQUIRES APPROVAL
2. Notify development team
3. Document the issue

### If High CPU/Memory
1. **Scale horizontally** (add instances) - REQUIRES APPROVAL
2. **Restart degraded instances** - REQUIRES APPROVAL

### If Queue Backlog
1. **Scale consumers** - REQUIRES APPROVAL
2. Monitor queue drain rate

## Validation Steps

After action execution:
1. Wait 2-5 minutes for metrics to stabilize
2. Check if p99 latency returned to baseline
3. Verify error rate decreased
4. Confirm queue depth is reducing

## Escalation

If issue persists after 15 minutes:
1. Page on-call database DBA
2. Notify service owner
3. Consider partial traffic shedding

