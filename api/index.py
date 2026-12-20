from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict, Optional

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel

from app.agents.project_watchdog import ProjectWatchdogAgent
from app.auth.rbac_guard import (
    AccessDeniedError,
    issue_session_token,
    require_primary_super_admin,
    verify_credentials,
)
from app.db.supabase_client import SupabaseRestClient
from app.telemetry.platform_telemetry import PlatformTelemetryService
from billing.subscription_plans import PRICING_STRATEGIES, get_plan_spec
from preview.live_build_orchestrator import LiveBuildPreviewOrchestrator
from preview.live_preview_api import router as preview_router
from routing.model_tier_router import LightVsHeavyModelRouter

app = FastAPI(
    title="NovaPath Platform API",
    version="3.0.0",
    description="NovaPath Complete Platform Bundle (Vercel + Supabase ready)",
)
app.include_router(preview_router)

db_client = SupabaseRestClient()
telemetry_service = PlatformTelemetryService()
watchdog_agent = ProjectWatchdogAgent()
model_router = LightVsHeavyModelRouter()
preview_orchestrator = LiveBuildPreviewOrchestrator()


class LoginRequest(BaseModel):
    email: str
    password: str


class PreviewDemoRequest(BaseModel):
    project_id: str = "proj_demo_01"
    engine_id: str = "real_estate_floorplan"
    tier: str = "Pro"
    prompt: str = "مخطط شقة 120 متر مع 3 غرف نوم"


@app.get("/")
def root() -> Dict[str, Any]:
    return {
        "platform": "NovaPath",
        "version": "3.0.0",
        "status": "online",
        "docs": "/docs",
        "health": "/health",
        "supabase_configured": db_client.is_configured,
    }


@app.get("/health")
def health() -> Dict[str, Any]:
    return {
        "status": "ok",
        "supabase": db_client.health_check(),
    }


@app.post("/api/auth/login")
def login(body: LoginRequest) -> Dict[str, Any]:
    user = verify_credentials(body.email, body.password)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    token = issue_session_token(str(user["email"]), str(user["role"]))
    return {"access_token": token, "token_type": "bearer", "user": user}


@app.get("/api/admin/me")
def admin_me(authorization: Optional[str] = Header(default=None)) -> Dict[str, Any]:
    try:
        return require_primary_super_admin(authorization or "")
    except AccessDeniedError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@app.get("/api/telemetry/overview")
async def telemetry_overview() -> Dict[str, Any]:
    engines = await telemetry_service.get_ten_engines_status()
    gpu = telemetry_service.get_gpu_telemetry()
    alerts = telemetry_service.get_cyber_alerts()
    costs = telemetry_service.get_monthly_costs(
        active_build_subscribers=40,
        monthly_price_per_build_user_usd=29.0,
    )
    watchdog = watchdog_agent.inspect_project(
        project_name="NovaPath",
        engines=engines,
        gpu=gpu,
        cyber_alerts=alerts,
        monthly_costs=costs,
    )
    return {
        "engines_count": len(engines),
        "engines": [e.model_dump() for e in engines],
        "gpu": gpu.model_dump(),
        "cyber_alerts": [a.model_dump() for a in alerts],
        "monthly_costs": costs.model_dump(),
        "watchdog": watchdog.model_dump(),
    }


def _to_dict(obj: Any) -> Any:
    if hasattr(obj, "model_dump"):
        return obj.model_dump()
    if hasattr(obj, "__dataclass_fields__"):
        from dataclasses import asdict
        return asdict(obj)
    return dict(obj.__dict__)


@app.get("/api/billing/plans")
def billing_plans(strategy: str = "balanced_growth") -> Dict[str, Any]:
    if strategy not in PRICING_STRATEGIES:
        raise HTTPException(status_code=400, detail=f"Unknown strategy: {strategy}")
    tiers = ["Base", "Plus", "Pro", "Ultra"]
    return {
        "strategy": strategy,
        "plans": [_to_dict(get_plan_spec(t, strategy=strategy)) for t in tiers],
    }


@app.get("/api/routing/resolve")
def resolve_routing(plan: str = "Pro") -> Dict[str, Any]:
    return _to_dict(model_router.resolve_for_plan(plan))


@app.post("/api/preview/demo")
def run_preview_demo(body: PreviewDemoRequest) -> Dict[str, Any]:
    out = preview_orchestrator.run_live_build(
        project_id=body.project_id,
        engine_id=body.engine_id,
        tier=body.tier,
        prompt=body.prompt,
        generate_fn=lambda cfg, _p, _fb: {
            "footprint_width_m": 12.0,
            "footprint_depth_m": 10.0,
            "rooms": [{"name": "غرفة معيشة", "x": 0, "y": 0, "w": 6, "h": 5}],
            "valid": True,
            "model": cfg.get("model", "local"),
        },
        validate_fn=lambda d: (bool(d.get("valid")), "validation_failed"),
    )
    if db_client.is_configured:
        try:
            db_client.insert_row(
                "novapath_interactions",
                {
                    "engine_id": body.engine_id,
                    "mode": "preview",
                    "sanitized_prompt": body.prompt,
                    "blueprint_json": {"passed": out.passed, "power_pct": out.power_pct},
                    "quality_score": 1.0 if out.passed else 0.0,
                    "user_approved": out.passed,
                },
            )
        except Exception:
            pass
    return {
        "passed": out.passed,
        "power_pct": out.power_pct,
        "heal_rounds_used": out.heal_rounds_used,
        "sse_events_count": len(out.sse_stream),
        "watermarked": out.final_document.watermarked if out.final_document else False,
        "html_document": out.final_document.html_document if out.final_document else None,
    }
