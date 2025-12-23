"""CLI interface for the SRE LangGraph Agent.

Provides a command-line interface to run the agent with alerts.
Supports human-in-the-loop approval and persistent state.
"""

import argparse
import sys
import uuid
from typing import Any

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.prompt import Prompt, Confirm
from langgraph.types import Command

from src.agent.graph import create_agent
from src.agent.state import AgentState, IncidentInfo

# Rich console for pretty output
console = Console()


# Sample scenarios for testing
SCENARIOS = {
    "high_latency": "ALERT: p99 latency spike detected on payments-api. Current p99 is 850ms (baseline: 200ms). Timeouts increasing in the last 15 minutes.",
    "error_spike": "ALERT: Error rate spike on orders-api. Error rate at 5.2% (baseline: 0.3%). Multiple 500 errors reported in the last 10 minutes.",
    "queue_backlog": "ALERT: Queue backlog detected on notifications-service. Queue depth at 15000 (baseline: 500). Consumer lag increasing.",
}


def main():
    """Main entry point for the CLI."""
    parser = argparse.ArgumentParser(
        description="SRE LangGraph Agent - Intelligent incident response",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Run with a predefined scenario
  python -m src.app.cli --scenario high_latency --thread incident-001
  
  # Run with a custom alert
  python -m src.app.cli --alert "ALERT: Memory spike on auth-api" --thread incident-002
  
  # Resume a paused incident
  python -m src.app.cli --resume --thread incident-001
  
  # Use fake LLM for testing (no API calls)
  python -m src.app.cli --scenario high_latency --fake-llm
        """
    )
    
    parser.add_argument(
        "--scenario",
        choices=list(SCENARIOS.keys()),
        help="Use a predefined scenario"
    )
    parser.add_argument(
        "--alert",
        type=str,
        help="Custom alert message"
    )
    parser.add_argument(
        "--thread",
        type=str,
        default=None,
        help="Thread ID for persistence (default: auto-generated)"
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Resume a paused incident"
    )
    parser.add_argument(
        "--fake-llm",
        action="store_true",
        help="Use fake LLM for testing (no API calls)"
    )
    parser.add_argument(
        "--no-persist",
        action="store_true",
        help="Disable SQLite persistence"
    )
    
    args = parser.parse_args()
    
    # Validate arguments
    if not args.resume and not args.scenario and not args.alert:
        parser.error("Either --scenario, --alert, or --resume is required")
    
    if args.resume and not args.thread:
        parser.error("--thread is required when using --resume")
    
    # Get alert text
    alert = args.alert or SCENARIOS.get(args.scenario, "")
    
    # Get or generate thread ID
    thread_id = args.thread or f"incident-{uuid.uuid4().hex[:8]}"
    
    # Run the agent
    run_agent(
        alert=alert,
        thread_id=thread_id,
        resume=args.resume,
        fake_llm=args.fake_llm,
        persist=not args.no_persist,
    )


def run_agent(
    alert: str,
    thread_id: str,
    resume: bool = False,
    fake_llm: bool = False,
    persist: bool = True,
):
    """Run the SRE agent with the given alert.
    
    Args:
        alert: Alert message to process
        thread_id: Thread ID for state persistence
        resume: Whether to resume a paused incident
        fake_llm: Whether to use fake LLM
        persist: Whether to enable persistence
    """
    console.print()
    console.print(Panel(
        "[bold blue]SRE LangGraph Agent[/bold blue]\n"
        "Intelligent Incident Response",
        expand=False
    ))
    
    # Show configuration
    console.print(f"\n[dim]Thread ID:[/dim] {thread_id}")
    console.print(f"[dim]Persistence:[/dim] {'enabled' if persist else 'disabled'}")
    console.print(f"[dim]LLM Mode:[/dim] {'fake (testing)' if fake_llm else 'real'}")
    
    if resume:
        console.print("\n[yellow]Resuming paused incident...[/yellow]")
    else:
        console.print(f"\n[bold]Alert:[/bold]\n{alert}\n")
    
    # Create agent
    try:
        agent = create_agent(with_persistence=persist, fake_llm=fake_llm)
    except Exception as e:
        console.print(f"[red]Error creating agent:[/red] {e}")
        sys.exit(1)
    
    # Config for this thread
    config = {"configurable": {"thread_id": thread_id}}
    
    # Prepare initial state or resume
    if resume:
        # Resume from checkpoint
        state = None
        command = Command(resume=True)
    else:
        # New incident
        state = AgentState(
            incident=IncidentInfo(raw_alert=alert)
        )
        command = None
    
    # Run the graph
    console.print("\n[bold green]Starting incident response...[/bold green]\n")
    console.print("-" * 60)
    
    try:
        if command:
            # Resuming
            result = agent.invoke(command, config=config)
        else:
            # New run
            result = agent.invoke(state, config=config)
        
        # Check for interrupt (human approval needed)
        if "__interrupt__" in str(result):
            handle_interrupt(agent, config, result)
            return
        
        # Show final result
        show_result(result)
        
    except KeyboardInterrupt:
        console.print("\n\n[yellow]Interrupted by user[/yellow]")
        sys.exit(0)
    except Exception as e:
        console.print(f"\n[red]Error during execution:[/red] {e}")
        if fake_llm:
            console.print("[dim]Hint: This might be expected in testing mode[/dim]")
        raise


def handle_interrupt(agent: Any, config: dict, result: Any):
    """Handle human-in-the-loop interrupt for approval.
    
    Args:
        agent: The agent graph
        config: Thread configuration
        result: Current result with interrupt
    """
    console.print("\n" + "=" * 60)
    console.print("[bold yellow]🚨 APPROVAL REQUIRED[/bold yellow]")
    console.print("=" * 60 + "\n")
    
    # Extract approval request from interrupt
    # The interrupt contains the approval request message
    interrupt_value = None
    if hasattr(result, "values"):
        for val in result.values():
            if isinstance(val, dict) and "__interrupt__" in str(val):
                interrupt_value = val
                break
    
    # Show the approval request
    if interrupt_value:
        console.print(Markdown(str(interrupt_value)))
    
    # Get human input
    console.print()
    approved = Confirm.ask(
        "[bold]Do you approve these actions?[/bold]",
        default=False
    )
    
    if approved:
        reason = Prompt.ask(
            "[dim]Add a comment (optional)[/dim]",
            default=""
        )
        response = f"yes - {reason}" if reason else "yes"
    else:
        reason = Prompt.ask(
            "[dim]Reason for rejection[/dim]",
            default="Not approved"
        )
        response = f"no - {reason}"
    
    console.print(f"\n[bold]Response:[/bold] {response}")
    console.print("\n[green]Resuming agent...[/green]\n")
    console.print("-" * 60)
    
    # Resume with human response
    try:
        result = agent.invoke(
            Command(resume=response),
            config=config
        )
        show_result(result)
    except Exception as e:
        console.print(f"\n[red]Error resuming:[/red] {e}")


def show_result(result: Any):
    """Display the final result of the agent run.
    
    Args:
        result: The final state from the agent
    """
    console.print("\n" + "=" * 60)
    console.print("[bold green]✅ INCIDENT RESPONSE COMPLETE[/bold green]")
    console.print("=" * 60 + "\n")
    
    # Try to extract key information
    if isinstance(result, dict):
        # Show incident info
        incident = result.get("incident", {})
        if incident:
            console.print("[bold]Incident:[/bold]")
            console.print(f"  Service: {incident.get('service', 'N/A')}")
            console.print(f"  Symptom: {incident.get('symptom', 'N/A')}")
            console.print(f"  Severity: {incident.get('severity', 'N/A')}")
            console.print()
        
        # Show validation results
        validation = result.get("validation", {})
        if validation:
            resolved = validation.get("issue_resolved", False)
            status = "[green]RESOLVED[/green]" if resolved else "[yellow]ONGOING[/yellow]"
            console.print(f"[bold]Status:[/bold] {status}")
            console.print()
        
        # Show report
        report = result.get("report", "")
        if report:
            console.print("[bold]Incident Report:[/bold]\n")
            console.print(Markdown(report))
    else:
        # Show raw result
        console.print(str(result))


if __name__ == "__main__":
    main()

