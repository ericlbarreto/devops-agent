"""I/O utilities for loading fixtures and runbooks."""

import json
from pathlib import Path
from typing import Any


def get_project_root() -> Path:
    """Get the project root directory."""
    # Navigate up from this file to find project root
    current = Path(__file__).resolve()
    for parent in current.parents:
        if (parent / "pyproject.toml").exists():
            return parent
    # Fallback to current working directory
    return Path.cwd()


def load_json_fixture(filename: str) -> dict[str, Any]:
    """Load a JSON fixture file.
    
    Args:
        filename: Name of the fixture file (e.g., 'metrics_high_latency.json')
        
    Returns:
        Parsed JSON data as dictionary
        
    Raises:
        FileNotFoundError: If fixture file doesn't exist
        json.JSONDecodeError: If file is not valid JSON
    """
    fixture_path = get_project_root() / "fixtures" / filename
    
    if not fixture_path.exists():
        raise FileNotFoundError(f"Fixture not found: {fixture_path}")
    
    with open(fixture_path, "r", encoding="utf-8") as f:
        return json.load(f)


def load_jsonl_fixture(filename: str) -> list[dict[str, Any]]:
    """Load a JSONL (JSON Lines) fixture file.
    
    Args:
        filename: Name of the fixture file (e.g., 'logs_high_latency.jsonl')
        
    Returns:
        List of parsed JSON objects
        
    Raises:
        FileNotFoundError: If fixture file doesn't exist
    """
    fixture_path = get_project_root() / "fixtures" / filename
    
    if not fixture_path.exists():
        raise FileNotFoundError(f"Fixture not found: {fixture_path}")
    
    results = []
    with open(fixture_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                results.append(json.loads(line))
    
    return results


def load_runbook(runbook_name: str) -> str:
    """Load a runbook markdown file.
    
    Args:
        runbook_name: Name of the runbook (e.g., 'high_latency')
        
    Returns:
        Runbook content as string
        
    Raises:
        FileNotFoundError: If runbook doesn't exist
    """
    runbook_path = get_project_root() / "runbooks" / f"{runbook_name}.md"
    
    if not runbook_path.exists():
        raise FileNotFoundError(f"Runbook not found: {runbook_path}")
    
    with open(runbook_path, "r", encoding="utf-8") as f:
        return f.read()


def list_available_runbooks() -> list[str]:
    """List all available runbook names.
    
    Returns:
        List of runbook names (without .md extension)
    """
    runbooks_dir = get_project_root() / "runbooks"
    
    if not runbooks_dir.exists():
        return []
    
    return [f.stem for f in runbooks_dir.glob("*.md")]

