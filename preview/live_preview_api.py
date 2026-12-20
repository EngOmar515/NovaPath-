from __future__ import annotations

import asyncio
from typing import AsyncGenerator

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import HTMLResponse, StreamingResponse

from preview.live_preview_core import LivePreviewManager
from preview.sandbox_renderer import SandboxedPreviewRenderer

router = APIRouter(prefix="/api/preview", tags=["Live Preview"])
preview_manager = LivePreviewManager()
sandbox_renderer = SandboxedPreviewRenderer()


@router.get("/{session_id}/stream")
async def stream_preview_events(session_id: str, token: str = Query(...)):
    session = preview_manager.get_session(session_id, token)
    if not session:
        raise HTTPException(status_code=404, detail="Preview session not found or expired")

    async def event_generator() -> AsyncGenerator[str, None]:
        sent_count = 0
        while True:
            if session.is_expired():
                break
            while sent_count < len(session.events):
                yield session.events[sent_count].to_sse()
                sent_count += 1
            if session.current_stage in ("ready", "failed"):
                break
            await asyncio.sleep(0.25)

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.get("/{session_id}/frame", response_class=HTMLResponse)
async def render_preview_iframe(session_id: str, token: str = Query(...)):
    session = preview_manager.get_session(session_id, token)
    if not session or not session.events:
        raise HTTPException(status_code=404, detail="No rendered snapshot available yet")

    doc = sandbox_renderer.render(session.events[-1])
    return HTMLResponse(
        content=doc.html_document,
        headers={
            "Content-Security-Policy": doc.csp_header,
            "X-NovaPath-Sandbox": doc.iframe_sandbox_attr,
            "Cache-Control": "no-store",
        },
    )
