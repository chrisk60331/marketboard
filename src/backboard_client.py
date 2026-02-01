"""Backboard SDK client initialization and management."""

import asyncio
import os
from typing import Optional

from backboard import BackboardClient


_assistant_id: Optional[str] = None
_tag_thread_id: Optional[str] = None

MARKETPLACE_ASSISTANT_NAME = "Backboard Marketplace"
MARKETPLACE_DESCRIPTION = "Marketplace assistant for apps built on backboard.io. Manages app submissions, generates tags, and assists with app discovery."


def _get_api_key() -> str:
    """Get API key from environment."""
    api_key = os.environ.get("BACKBOARD_API_KEY")
    if not api_key:
        raise ValueError("BACKBOARD_API_KEY environment variable is required")
    return api_key


def get_client() -> BackboardClient:
    """Create a new BackboardClient for each request to avoid event loop binding issues."""
    return BackboardClient(api_key=_get_api_key())


async def get_or_create_assistant() -> str:
    """Get or create the marketplace assistant, returns assistant_id."""
    global _assistant_id
    
    # Check for explicit assistant ID from environment first
    explicit_id = os.environ.get("BACKBOARD_ASSISTANT_ID")
    if explicit_id:
        _assistant_id = explicit_id
        return _assistant_id
    
    if _assistant_id is not None:
        return _assistant_id

    client = get_client()
    assistants = await client.list_assistants()
    
    # Look for existing assistant by name (case-insensitive)
    for assistant in assistants:
        if assistant.name.strip().lower() == MARKETPLACE_ASSISTANT_NAME.lower():
            _assistant_id = assistant.assistant_id
            return _assistant_id

    # Create new assistant if not found
    assistant = await client.create_assistant(
        name=MARKETPLACE_ASSISTANT_NAME,
        description=MARKETPLACE_DESCRIPTION,
    )
    _assistant_id = assistant.assistant_id
    return _assistant_id


async def get_or_create_tag_thread() -> str:
    """Get or create a dedicated thread for tag generation."""
    global _tag_thread_id
    if _tag_thread_id is not None:
        return _tag_thread_id

    client = get_client()
    assistant_id = await get_or_create_assistant()
    thread = await client.create_thread(assistant_id)
    _tag_thread_id = thread.thread_id
    return _tag_thread_id


def run_async(coro):
    """Run async coroutine from sync context."""
    # Always use asyncio.run() for a clean event loop to avoid binding issues
    return asyncio.run(coro)


def init_assistant() -> str:
    """Initialize assistant synchronously, returns assistant_id."""
    return run_async(get_or_create_assistant())


def get_assistant_id() -> str:
    """Get the current assistant ID, lazy-initializing if needed."""
    global _assistant_id
    if _assistant_id is None:
        # Lazy initialization - automatically get or create assistant
        _assistant_id = init_assistant()
    return _assistant_id
