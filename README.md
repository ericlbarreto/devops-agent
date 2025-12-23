# SRE LangGraph Agent 🤖

An intelligent Site Reliability Engineering (SRE) agent that handles incident triage, investigation, and resolution using LangGraph.

## What it does

The agent receives alerts like:

```
"ALERT: p99 subiu no payments-api nos últimos 15 min"
```

And automatically:

1. **Triage** - Identifies service, time window, and severity
2. **Investigate** - Calls tools to gather metrics, logs, and deploy history
3. **Plan** - Creates an action plan based on runbooks
4. **Approve** - Requests human approval for dangerous actions (human-in-the-loop)
5. **Execute** - Runs approved actions
6. **Validate** - Checks if the issue was resolved
7. **Report** - Generates a final incident report

## Quick Start

### 1. Setup environment

```bash
# Clone and enter the project
cd sre-langgraph-agent

# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dependencies
pip install -e ".[dev]"
```

### 2. Configure environment

```bash
# Copy example env file
cp .env.example .env

# Edit .env and add your OpenAI API key
```

### 3. Run the agent

```bash
# Run with a sample scenario
python -m src.app.cli --scenario high_latency --thread incident-001

# Or with a custom alert
python -m src.app.cli --alert "ALERT: p99 spike on payments-api last 15 min" --thread incident-002
```

## Project Structure

```
sre-langgraph-agent/
├── README.md
├── pyproject.toml
├── .env.example
├── data/
│   └── checkpoints.db          # Auto-created (SQLite persistence)
├── fixtures/
│   ├── metrics_high_latency.json
│   ├── logs_high_latency.jsonl
│   └── deploys.json
├── runbooks/
│   ├── high_latency.md
│   ├── error_spike.md
│   └── queue_backlog.md
├── src/
│   ├── app/
│   │   ├── cli.py              # CLI interface (MVP)
│   │   └── api.py              # FastAPI (optional)
│   └── agent/
│       ├── state.py            # Graph state schema
│       ├── graph.py            # Graph builder
│       ├── prompts.py          # System prompts
│       ├── nodes/
│       │   ├── triage.py
│       │   ├── investigate.py
│       │   ├── plan.py
│       │   ├── approve.py
│       │   ├── execute.py
│       │   ├── validate.py
│       │   └── report.py
│       ├── tools/
│       │   ├── metrics.py
│       │   ├── logs.py
│       │   ├── deploys.py
│       │   └── actions.py
│       └── utils/
│           ├── io.py
│           └── time.py
└── tests/
    ├── test_tools.py
    └── test_graph_paths.py
```

## Key Features

- **Fixture-based testing**: Works without real infrastructure
- **Runbook-driven**: Uses markdown runbooks as "deterministic brain"
- **Human-in-the-loop**: Pauses for approval before dangerous actions
- **Persistent state**: SQLite checkpointer for pause/resume support
- **Modular tools**: Easy to swap mocks for real CloudWatch/Prometheus

## Testing

```bash
# Run all tests
pytest

# Run with verbose output
pytest -v

# Test specific module
pytest tests/test_tools.py
```

## Testing Mode (No API calls)

Set `USE_FAKE_LLM=1` in your `.env` to use deterministic responses:

```bash
USE_FAKE_LLM=1 python -m src.app.cli --scenario high_latency --thread test-001
```

## Architecture

The agent uses LangGraph's StateGraph to model the incident response workflow:

```
┌─────────┐     ┌─────────────┐     ┌──────┐     ┌─────────┐
│ Triage  │ ──▶ │ Investigate │ ──▶ │ Plan │ ──▶ │ Approve │
└─────────┘     └─────────────┘     └──────┘     └────┬────┘
                      ▲                               │
                      │ (loop)                        ▼
                      │                          ┌─────────┐
                ┌─────┴─────┐                    │ Execute │
                │ Need more │                    └────┬────┘
                │ evidence? │                         │
                └───────────┘                         ▼
                                               ┌──────────┐
                                               │ Validate │
                                               └────┬─────┘
                                                    │
                                                    ▼
                                               ┌────────┐
                                               │ Report │
                                               └────────┘
```

## License

MIT

