"""Memory service for app CRUD operations using Backboard memory API."""

import json
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel

from src.backboard_client import get_client, get_assistant_id, run_async


class AppData(BaseModel):
    """App data stored in Backboard memory."""
    id: str
    title: str
    description: str
    source_type: str
    source_url: str
    source_metadata: dict
    media_type: str
    media_filename: Optional[str] = None  # Local storage key (for file uploads)
    media_url_external: Optional[str] = None  # External URL (YouTube, Google Drive, etc.)
    media_provider: Optional[str] = None  # Provider: "youtube", "google_drive", "direct", or None for uploads
    author_name: Optional[str] = None
    author_email: Optional[str] = None
    tags: List[str] = []
    created_at: str
    updated_at: str


class MemoryService:
    """Service for app CRUD operations using Backboard memory."""

    MEMORY_TYPE = "marketplace_app"

    def _build_content(self, data: dict) -> str:
        """Build memory content string from app data."""
        content = {
            "type": self.MEMORY_TYPE,
            **data,
        }
        return json.dumps(content)

    def _parse_content(self, memory) -> Optional[AppData]:
        """Parse memory content to AppData."""
        try:
            content = json.loads(memory.content)
            if content.get("type") != self.MEMORY_TYPE:
                return None
            content["id"] = memory.id
            return AppData(**content)
        except (json.JSONDecodeError, ValueError):
            return None

    async def _create_app_async(
        self,
        title: str,
        description: str,
        source_type: str,
        source_url: str,
        source_metadata: dict,
        media_type: str,
        tags: List[str],
        media_filename: Optional[str] = None,
        media_url_external: Optional[str] = None,
        media_provider: Optional[str] = None,
        author_name: Optional[str] = None,
        author_email: Optional[str] = None,
    ) -> AppData:
        """Create a new app in Backboard memory."""
        client = get_client()
        assistant_id = get_assistant_id()
        now = datetime.utcnow().isoformat()

        data = {
            "title": title,
            "description": description,
            "source_type": source_type,
            "source_url": source_url,
            "source_metadata": source_metadata,
            "media_type": media_type,
            "media_filename": media_filename,
            "media_url_external": media_url_external,
            "media_provider": media_provider,
            "tags": tags,
            "author_name": author_name,
            "author_email": author_email,
            "created_at": now,
            "updated_at": now,
        }

        content = self._build_content(data)
        metadata = {"source_type": source_type, "tags": ",".join(tags)}

        memory = await client.add_memory(
            assistant_id=assistant_id,
            content=content,
            metadata=metadata,
        )

        # add_memory returns a dict with 'memory_id' key
        data["id"] = memory["memory_id"] if isinstance(memory, dict) else memory.id
        return AppData(**data)

    async def _get_app_async(self, app_id: str) -> Optional[AppData]:
        """Get app by ID."""
        client = get_client()
        assistant_id = get_assistant_id()

        try:
            memory = await client.get_memory(assistant_id, app_id)
            return self._parse_content(memory)
        except Exception:
            return None

    async def _list_apps_async(
        self,
        search: Optional[str] = None,
        source_type: Optional[str] = None,
        tags: Optional[List[str]] = None,
        skip: int = 0,
        limit: int = 20,
    ) -> List[AppData]:
        """List apps with optional filtering."""
        client = get_client()
        assistant_id = get_assistant_id()

        memories = await client.get_memories(assistant_id)
        apps = []

        for memory in memories.memories:
            app = self._parse_content(memory)
            if app is None:
                continue

            if source_type and app.source_type != source_type:
                continue

            if tags:
                if not any(tag in app.tags for tag in tags):
                    continue

            if search:
                search_lower = search.lower()
                searchable = f"{app.title} {app.description} {' '.join(app.tags)}".lower()
                if search_lower not in searchable:
                    continue

            apps.append(app)

        apps.sort(key=lambda x: x.created_at, reverse=True)
        return apps[skip : skip + limit]

    async def _update_app_async(self, app_id: str, **updates) -> Optional[AppData]:
        """Update app by ID."""
        client = get_client()
        assistant_id = get_assistant_id()

        app = await self._get_app_async(app_id)
        if app is None:
            return None

        data = app.model_dump()
        data.update(updates)
        data["updated_at"] = datetime.utcnow().isoformat()
        del data["id"]

        content = self._build_content(data)

        await client.update_memory(
            assistant_id=assistant_id,
            memory_id=app_id,
            content=content,
        )

        data["id"] = app_id
        return AppData(**data)

    async def _delete_app_async(self, app_id: str) -> bool:
        """Delete app by ID."""
        client = get_client()
        assistant_id = get_assistant_id()

        try:
            await client.delete_memory(assistant_id, app_id)
            return True
        except Exception:
            return False

    async def _get_all_tags_async(self) -> dict:
        """Get all unique tags with counts."""
        apps = await self._list_apps_async(limit=1000)
        tag_counts = {}
        for app in apps:
            for tag in app.tags:
                tag_counts[tag] = tag_counts.get(tag, 0) + 1
        return tag_counts

    def create_app(self, **kwargs) -> AppData:
        """Create a new app (sync wrapper)."""
        return run_async(self._create_app_async(**kwargs))

    def get_app(self, app_id: str) -> Optional[AppData]:
        """Get app by ID (sync wrapper)."""
        return run_async(self._get_app_async(app_id))

    def list_apps(self, **kwargs) -> List[AppData]:
        """List apps (sync wrapper)."""
        return run_async(self._list_apps_async(**kwargs))

    def update_app(self, app_id: str, **updates) -> Optional[AppData]:
        """Update app by ID (sync wrapper)."""
        return run_async(self._update_app_async(app_id, **updates))

    def delete_app(self, app_id: str) -> bool:
        """Delete app by ID (sync wrapper)."""
        return run_async(self._delete_app_async(app_id))

    def get_all_tags(self) -> dict:
        """Get all unique tags with counts (sync wrapper)."""
        return run_async(self._get_all_tags_async())


_memory_service: Optional[MemoryService] = None


def get_memory_service() -> MemoryService:
    """Get or create MemoryService singleton."""
    global _memory_service
    if _memory_service is None:
        _memory_service = MemoryService()
    return _memory_service
