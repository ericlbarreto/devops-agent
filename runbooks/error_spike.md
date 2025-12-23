# Runbook: Error Rate Spike

## Symptoms
- Error rate significantly above baseline (>2x normal)
- Increase in 5xx responses
- Possible cascading failures to dependent services

## Severity Classification

| Condition | Severity |
|-----------|----------|
| Error rate > 10% | CRITICAL |
| Error rate > 5% | HIGH |
| Error rate > 2% | MEDIUM |
| Error rate > 1% | LOW |

## Investigation Steps

### 1. Identify Error Types
- Check log aggregation for error patterns
- Group errors by type (timeout, connection, validation, etc.)
- Identify most frequent error messages

### 2. Correlate with Events
- Any recent deployments?
- Any configuration changes?
- Any upstream service issues?

### 3. Check Dependencies
- Verify all dependency health checks
- Check for circuit breaker trips
- Review dependency error rates

### 4. Analyze Traffic Patterns
- Any unusual traffic spike?
- Check for potential DDoS indicators
- Review request patterns for anomalies

## Recommended Actions

### If Caused by Bad Deploy
1. **Rollback to previous version** - REQUIRES APPROVAL
2. Notify development team
3. Block the faulty commit

### If Dependency Failure
1. **Enable circuit breaker** (if not already) - REQUIRES APPROVAL
2. **Activate fallback/degraded mode** - REQUIRES APPROVAL
3. Notify dependency team

### If Resource Exhaustion
1. **Scale service horizontally** - REQUIRES APPROVAL
2. **Restart unhealthy instances** - REQUIRES APPROVAL

### If Traffic Anomaly
1. **Enable rate limiting** - REQUIRES APPROVAL
2. **Activate DDoS mitigation** - REQUIRES APPROVAL (if suspected attack)

## Validation Steps

After action execution:
1. Wait 2-5 minutes for metrics to stabilize
2. Verify error rate returned to baseline
3. Check that successful request rate is normal
4. Confirm no cascading failures

## Escalation

If issue persists after 10 minutes:
1. Page service owner
2. Notify incident commander
3. Consider declaring major incident

