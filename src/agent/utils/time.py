"""Time utilities for parsing and handling time windows."""

import re
from datetime import datetime, timedelta
from typing import Literal


TimeWindow = Literal["5m", "15m", "30m", "1h", "6h", "24h"]

# Valid time windows and their timedelta equivalents
VALID_WINDOWS: dict[str, timedelta] = {
    "5m": timedelta(minutes=5),
    "15m": timedelta(minutes=15),
    "30m": timedelta(minutes=30),
    "1h": timedelta(hours=1),
    "6h": timedelta(hours=6),
    "24h": timedelta(hours=24),
}


def parse_time_window(window: str) -> timedelta:
    """Parse a time window string into a timedelta.
    
    Args:
        window: Time window string (e.g., '15m', '1h', '24h')
        
    Returns:
        Corresponding timedelta
        
    Raises:
        ValueError: If window format is invalid
    """
    window = window.lower().strip()
    
    if window in VALID_WINDOWS:
        return VALID_WINDOWS[window]
    
    # Try to parse custom format like "30m", "2h"
    match = re.match(r"^(\d+)(m|h)$", window)
    if match:
        value = int(match.group(1))
        unit = match.group(2)
        if unit == "m":
            return timedelta(minutes=value)
        elif unit == "h":
            return timedelta(hours=value)
    
    raise ValueError(
        f"Invalid time window: {window}. "
        f"Valid formats: {', '.join(VALID_WINDOWS.keys())} or custom like '30m', '2h'"
    )


def is_valid_window(window: str) -> bool:
    """Check if a time window string is valid.
    
    Args:
        window: Time window string to validate
        
    Returns:
        True if valid, False otherwise
    """
    try:
        parse_time_window(window)
        return True
    except ValueError:
        return False


def extract_window_from_text(text: str) -> str | None:
    """Extract a time window from natural language text.
    
    Args:
        text: Text that may contain a time reference
        
    Returns:
        Extracted time window or None if not found
        
    Examples:
        "last 15 minutes" -> "15m"
        "past hour" -> "1h"
        "últimos 30 min" -> "30m"
    """
    text = text.lower()
    
    # Pattern: "last/past/últimos X minutes/min/m"
    match = re.search(r"(?:last|past|últimos?)\s+(\d+)\s*(?:minutes?|mins?|m(?:in)?)", text)
    if match:
        return f"{match.group(1)}m"
    
    # Pattern: "last/past/últimos X hours/h"
    match = re.search(r"(?:last|past|últimos?)\s+(\d+)\s*(?:hours?|hrs?|h)", text)
    if match:
        return f"{match.group(1)}h"
    
    # Pattern: "past hour" / "última hora"
    if re.search(r"(?:past|última?)\s+hour|hora", text):
        return "1h"
    
    # Default: 15 minutes if "recent" or similar is mentioned
    if re.search(r"recent|recente|agora|now", text):
        return "15m"
    
    return None


def get_current_timestamp() -> str:
    """Get current UTC timestamp in ISO format."""
    return datetime.utcnow().isoformat() + "Z"


def format_duration(td: timedelta) -> str:
    """Format a timedelta as human-readable string.
    
    Args:
        td: Timedelta to format
        
    Returns:
        Human-readable duration (e.g., "15 minutes", "2 hours")
    """
    total_seconds = int(td.total_seconds())
    
    if total_seconds < 60:
        return f"{total_seconds} seconds"
    elif total_seconds < 3600:
        minutes = total_seconds // 60
        return f"{minutes} minute{'s' if minutes != 1 else ''}"
    else:
        hours = total_seconds // 3600
        return f"{hours} hour{'s' if hours != 1 else ''}"

