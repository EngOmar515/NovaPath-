from __future__ import annotations

import json
import secrets
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional

from billing.subscription_plans import PlanName

TierName = PlanName
PreviewStage = Literal["queued", "planning", "generating", "validating", "healing", "ready", "failed"]
PreviewKind = Literal[
    "sandbox_html",
    "svg_vector",
    "webgl_scene",
    "slide_deck",
    "ui_tree",
    "storyboard",
    "bot_simulator",
]

ENGINE_PREVIEW_MAP: Dict[str, PreviewKind] = {
    "video_120fps": "storyboard",
    "flutter_supabase_app": "ui_tree",
    "automation_bots": "bot_simulator",
    "cad_3d_print": "webgl_scene",
    "chrome_extension": "sandbox_html",
    "playable_ads": "sandbox_html",
    "product_configurator_3d": "webgl_scene",
    "scorm_elearning": "sandbox_html",
    "real_estate_floorplan": "svg_vector",
    "pitchdeck_reports": "slide_deck",
}


@dataclass(frozen=True)
class TierPreviewPolicy:
    tier: TierName
    watermarked: bool
    interactive_enabled: bool
    hot_reload_enabled: bool
    max_stream_updates: int
    session_ttl_seconds: int


TIER_PREVIEW_POLICIES: Dict[TierName, TierPreviewPolicy] = {
    "Base": TierPreviewPolicy("Base", watermarked=True, interactive_enabled=False, hot_reload_enabled=False, max_stream_updates=6, session_ttl_seconds=600),
    "Plus": TierPreviewPolicy("Plus", watermarked=False, interactive_enabled=True, hot_reload_enabled=False, max_stream_updates=20, session_ttl_seconds=1800),
    "Pro": TierPreviewPolicy("Pro", watermarked=False, interactive_enabled=True, hot_reload_enabled=True, max_stream_updates=60, session_ttl_seconds=3600),
    "Ultra": TierPreviewPolicy("Ultra", watermarked=False, interactive_enabled=True, hot_reload_enabled=True, max_stream_updates=200, session_ttl_seconds=7200),
}


@dataclass
class LivePreviewEvent:
    event_id: int
    session_id: str
    engine_id: str
    preview_kind: PreviewKind
    stage: PreviewStage
    progress_pct: int
    message_ar: str
    partial_artifact: Dict[str, Any]
    watermarked: bool
    interactive: bool
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_sse(self) -> str:
        payload = {
            "event_id": self.event_id,
            "session_id": self.session_id,
            "engine_id": self.engine_id,
            "preview_kind": self.preview_kind,
            "stage": self.stage,
            "progress_pct": self.progress_pct,
            "message_ar": self.message_ar,
            "partial_artifact": self.partial_artifact,
            "watermarked": self.watermarked,
            "interactive": self.interactive,
            "timestamp": self.timestamp,
        }
        return f"id: {self.event_id}\nevent: preview_update\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"


@dataclass
class PreviewSession:
    session_id: str
    preview_token: str
    project_id: str
    engine_id: str
    preview_kind: PreviewKind
    policy: TierPreviewPolicy
    expires_at_epoch: float
    current_stage: PreviewStage = "queued"
    progress_pct: int = 0
    latest_artifact: Dict[str, Any] = field(default_factory=dict)
    events: List[LivePreviewEvent] = field(default_factory=list)

    def is_expired(self, now_epoch: Optional[float] = None) -> bool:
        now = time.time() if now_epoch is None else now_epoch
        return now >= self.expires_at_epoch


class LivePreviewManager:
    """يدير جلسات العرض الحي وبث اللقطات التدريجية لكل مشروع حسب الباقة والمحرك."""

    def __init__(self) -> None:
        self._sessions: Dict[str, PreviewSession] = {}

    def create_session(
        self,
        *,
        project_id: str,
        engine_id: str,
        tier: TierName = "Base",
    ) -> PreviewSession:
        preview_kind = ENGINE_PREVIEW_MAP.get(engine_id, "sandbox_html")
        policy = TIER_PREVIEW_POLICIES[tier]
        session_id = f"prv_{secrets.token_hex(6)}"
        preview_token = secrets.token_urlsafe(24)
        session = PreviewSession(
            session_id=session_id,
            preview_token=preview_token,
            project_id=project_id,
            engine_id=engine_id,
            preview_kind=preview_kind,
            policy=policy,
            expires_at_epoch=time.time() + policy.session_ttl_seconds,
        )
        self._sessions[session_id] = session
        return session

    def get_session(self, session_id: str, preview_token: str) -> Optional[PreviewSession]:
        session = self._sessions.get(session_id)
        if not session or session.is_expired():
            return None
        if not secrets.compare_digest(session.preview_token, preview_token):
            return None
        return session

    def push_update(
        self,
        *,
        session_id: str,
        stage: PreviewStage,
        progress_pct: int,
        message_ar: str,
        partial_artifact: Dict[str, Any],
    ) -> Optional[LivePreviewEvent]:
        session = self._sessions.get(session_id)
        if not session or session.is_expired():
            return None

        if len(session.events) >= session.policy.max_stream_updates and stage not in ("ready", "failed"):
            return None

        bounded_progress = max(0, min(100, progress_pct))
        session.current_stage = stage
        session.progress_pct = bounded_progress
        session.latest_artifact = partial_artifact

        event = LivePreviewEvent(
            event_id=len(session.events) + 1,
            session_id=session.session_id,
            engine_id=session.engine_id,
            preview_kind=session.preview_kind,
            stage=stage,
            progress_pct=bounded_progress,
            message_ar=message_ar,
            partial_artifact=partial_artifact,
            watermarked=session.policy.watermarked,
            interactive=session.policy.interactive_enabled,
        )
        session.events.append(event)
        return event
