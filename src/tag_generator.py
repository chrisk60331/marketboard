"""LLM-powered tag generation using Backboard."""

import json
import re
from typing import List

from src.backboard_client import get_client, get_or_create_tag_thread, run_async


TAG_GENERATION_PROMPT = """Generate 5-10 concise, searchable tags for this marketplace app.
Tags should be lowercase, hyphenated for multi-word (e.g., "machine-learning", "api-integration").
Return ONLY a JSON array of tag strings, nothing else.

App Title: {title}
Description: {description}
Source Type: {source_type}
Source Metadata: {metadata}

Return format: ["tag1", "tag2", "tag3", ...]"""


async def _generate_tags_async(
    title: str,
    description: str,
    source_type: str,
    source_metadata: dict,
) -> List[str]:
    """Generate tags using Backboard LLM."""
    client = get_client()
    thread_id = await get_or_create_tag_thread()
    
    prompt = TAG_GENERATION_PROMPT.format(
        title=title,
        description=description,
        source_type=source_type,
        metadata=json.dumps(source_metadata, indent=2),
    )
    
    response = await client.add_message(
        thread_id=thread_id,
        content=prompt,
        stream=False,
    )
    
    return _parse_tags_response(response.content)


def _parse_tags_response(content: str) -> List[str]:
    """Parse LLM response to extract tags array."""
    content = content.strip()
    
    json_match = re.search(r'\[.*?\]', content, re.DOTALL)
    if json_match:
        try:
            tags = json.loads(json_match.group())
            if isinstance(tags, list):
                return [_normalize_tag(t) for t in tags if isinstance(t, str)]
        except json.JSONDecodeError:
            pass
    
    return []


def _normalize_tag(tag: str) -> str:
    """Normalize tag to lowercase, hyphenated format."""
    tag = tag.lower().strip()
    tag = re.sub(r'[^a-z0-9\s-]', '', tag)
    tag = re.sub(r'\s+', '-', tag)
    tag = re.sub(r'-+', '-', tag)
    return tag.strip('-')


def generate_tags(
    title: str,
    description: str,
    source_type: str,
    source_metadata: dict,
) -> List[str]:
    """Generate tags for an app submission. Returns empty list on failure."""
    try:
        return run_async(_generate_tags_async(title, description, source_type, source_metadata))
    except Exception:
        return []
