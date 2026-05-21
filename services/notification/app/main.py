import asyncio
import json
from collections.abc import AsyncIterator, Awaitable, Callable

from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.observer import CaseEventBroadcaster
from portal_shared.config import get_settings
from portal_shared.observability import instrument_fastapi, setup_observability

settings = get_settings()
setup_observability(settings)
app = FastAPI(title="Notification Service", version="0.1.0")
instrument_fastapi(app, settings)

_broadcaster = CaseEventBroadcaster()

IsDisconnected = Callable[[], Awaitable[bool]]


async def iter_case_sse_events(
    case_id: str,
    key: str,
    queue: asyncio.Queue,
    broadcaster: CaseEventBroadcaster,
    is_disconnected: IsDisconnected,
) -> AsyncIterator[str]:
    try:
        yield f"data: {{\"type\": \"connected\", \"case_id\": \"{case_id}\"}}\n\n"
        while not await is_disconnected():
            if await is_disconnected():
                break
            try:
                event = await asyncio.wait_for(queue.get(), timeout=30.0)
                yield f"data: {json.dumps(event)}\n\n"
            except asyncio.TimeoutError:
                if await is_disconnected():
                    break
                yield ": keepalive\n\n"
    finally:
        broadcaster.unsubscribe(key, queue)


class NotifyRequest(BaseModel):
    tenant_id: str
    case_id: str
    type: str
    title: str
    message: str | None = None


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "notification"}


@app.post("/api/v1/notify")
async def notify(body: NotifyRequest) -> dict[str, str]:
    await _broadcaster.publish(body.model_dump())
    return {"status": "sent"}


@app.get("/api/v1/cases/{case_id}/events")
async def sse_case_events(
    case_id: str,
    tenant_id: str,
    request: Request,
) -> StreamingResponse:
    key, queue = _broadcaster.subscribe(tenant_id, case_id)

    async def event_stream():
        async for chunk in iter_case_sse_events(
            case_id,
            key,
            queue,
            _broadcaster,
            request.is_disconnected,
        ):
            yield chunk

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@app.get("/api/v1/notifications")
async def list_notifications(tenant_id: str | None = None) -> list[dict]:
    return _broadcaster.recent(tenant_id)
