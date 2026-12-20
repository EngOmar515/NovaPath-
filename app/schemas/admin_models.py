from __future__ import annotations

from typing import Any, Dict, List, Literal
from pydantic import BaseModel, Field

UserRole = Literal["super_admin", "build_user", "free_user"]
FindingLevel = Literal["عادي", "انتبه", "خطير"]


class AdminLoginRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=120)
    password: str = Field(..., min_length=4, max_length=128)


class GpuTelemetry(BaseModel):
    source: Literal["nvidia_smi", "remote_endpoint", "simulated_fallback"]
    gpu_name: str
    utilization_pct: float = Field(..., ge=0.0, le=100.0)
    vram_used_gb: float = Field(..., ge=0.0)
    vram_total_gb: float = Field(..., gt=0.0)
    temperature_c: float = Field(..., ge=0.0, le=125.0)
    active_model_tier: Literal["light_7b_free", "heavy_32b_build"]


class EngineHealthItem(BaseModel):
    engine_id: str
    name_ar: str
    port: int
    online: bool
    active_jobs: int = 0
    avg_latency_ms: int = 120


class CyberAlertItem(BaseModel):
    alert_id: str
    engine_id: str
    severity: Literal["critical", "high", "medium", "low"]
    title: str
    detail: str
    timestamp: str


class WatchdogFinding(BaseModel):
    finding_id: str
    level: FindingLevel
    component: str
    title: str
    problem_details: str
    recommended_action: str


class WatchdogAuditReport(BaseModel):
    project_name: str
    total_checks: int
    normal_count: int
    warning_count: int
    critical_count: int
    findings: List[WatchdogFinding] = Field(default_factory=list)


class MonthlyCostBreakdown(BaseModel):
    month_label: str
    gpu_cloud_hosting_usd: float
    storage_bandwidth_usd: float
    llm_inference_compute_usd: float
    total_monthly_project_cost_usd: float
    active_build_subscribers: int
    monthly_price_per_build_user_usd: float
    estimated_monthly_revenue_usd: float
    net_monthly_margin_usd: float


class ProjectDemandItem(BaseModel):
    engine_id: str
    engine_name_ar: str
    request_count: int
    demand_share_pct: float
    build_conversion_rate_pct: float


class FineTuneSample(BaseModel):
    sample_id: str
    engine_id: str
    prompt: str
    blueprint_json: Dict[str, Any]
    verified_clean: bool = True
