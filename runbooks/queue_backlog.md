# Runbook: Queue Backlog

## Symptoms
- Queue depth significantly above baseline
- Consumer lag increasing
- Processing rate below ingestion rate

## Severity Classification

| Condition | Severity |
|-----------|----------|
| Queue depth > 10x baseline | CRITICAL |
| Queue depth > 5x baseline | HIGH |
| Queue depth > 3x baseline | MEDIUM |
| Queue depth > 2x baseline | LOW |

## Investigation Steps

### 1. Analyze Queue Metrics
- Current queue depth vs baseline
- Message ingestion rate
- Consumer processing rate
- Consumer lag trend (increasing/stable)

### 2. Check Consumer Health
- Number of active consumers
- Consumer error rates
- Consumer resource utilization

### 3. Identify Bottleneck
- Is processing slow? (check downstream dependencies)
- Are consumers failing? (check error logs)
- Is ingestion too high? (check producer rate)

### 4. Review Message Patterns
- Any poison messages causing retries?
- Large message sizes?
- Batch processing issues?

## Recommended Actions

### If Processing Bottleneck
1. **Scale consumers horizontally** - REQUIRES APPROVAL
2. **Increase consumer batch size** (if applicable) - REQUIRES APPROVAL
3. Identify and fix slow processing logic

### If Consumer Failures
1. **Restart failed consumers** - REQUIRES APPROVAL
2. **Skip/DLQ poison messages** - REQUIRES APPROVAL
3. Fix underlying consumer bugs

### If Traffic Spike
1. **Scale consumers to match load** - REQUIRES APPROVAL
2. **Enable producer throttling** (temporary) - REQUIRES APPROVAL

### If Downstream Dependency Issue
1. **Enable circuit breaker for dependency** - REQUIRES APPROVAL
2. **Activate async retry mode** - REQUIRES APPROVAL
3. Address dependency issue first

## Validation Steps

After action execution:
1. Wait 5 minutes for queue to drain
2. Verify queue depth is decreasing
3. Check that consumer lag is reducing
4. Confirm processing rate >= ingestion rate

## Escalation

If issue persists after 20 minutes:
1. Page data platform team
2. Consider message producer throttling
3. Evaluate impact on upstream systems

