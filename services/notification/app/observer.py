"""Observer pattern: case-scoped SSE subscribers receive notify events."""

from __future__ import annotations

import asyncio
from collections import defaultdict
from typing import Any


class CaseEventBroadcaster:
    """Subject — registers observers (asyncio.Queue per SSE connection)."""

    def __init__(self) -> None:
        self._subscribers: dict[str, list[asyncio.Queue]] = defaultdict(list)
        self._log: list[dict[str, Any]] = []

    def subscribe(self, tenant_id: str, case_id: str) -> tuple[str, asyncio.Queue]:
        key = f"{tenant_id}:{case_id}"
        queue: asyncio.Queue = asyncio.Queue()
        self._subscribers[key].append(queue)
        return key, queue

    def unsubscribe(self, key: str, queue: asyncio.Queue) -> None:
        if queue in self._subscribers.get(key, []):
            self._subscribers[key].remove(queue)

    async def publish(self, entry: dict[str, Any]) -> None:
        self._log.append(entry)
        tenant_id = entry.get("tenant_id", "")
        case_id = entry.get("case_id", "")
        for key in (f"{tenant_id}:{case_id}", f"{tenant_id}:*"):
            for queue in self._subscribers.get(key, []):
                await queue.put(entry)

    def recent(self, tenant_id: str | None = None, limit: int = 50) -> list[dict]:
        if tenant_id:
            return [n for n in self._log if n.get("tenant_id") == tenant_id][-limit:]
        return self._log[-limit:]
