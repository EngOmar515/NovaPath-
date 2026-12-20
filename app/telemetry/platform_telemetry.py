from __future__ import annotations

import asyncio
import json
import os
import shutil
import subprocess
import urllib.request
from typing import Any, Dict, List

from app.schemas.admin_models import (
    CyberAlertItem,
    EngineHealthItem,
    FineTuneSample,
    GpuTelemetry,
    MonthlyCostBreakdown,
    ProjectDemandItem,
)

TEN_ENGINES_META: List[Dict[str, Any]] = [
    {"engine_id": "video_120fps", "name_ar": "الفيديوهات 120 FPS", "port": 8011, "env": "VIDEO_ENGINE_URL"},
    {"engine_id": "flutter_supabase_app", "name_ar": "تطبيقات Flutter + Supabase", "port": 8012, "env": "FLUTTER_ENGINE_URL"},
    {"engine_id": "automation_bots", "name_ar": "بوتات واتساب وتيليجرام", "port": 8013, "env": "AUTOMATION_ENGINE_URL"},
    {"engine_id": "cad_3d_print", "name_ar": "التصميم الهندسي والطباعة 3D", "port": 8014, "env": "CAD_3D_ENGINE_URL"},
    {"engine_id": "chrome_extension", "name_ar": "إضافات متصفح Chrome MV3", "port": 8015, "env": "CHROME_EXT_ENGINE_URL"},
    {"engine_id": "playable_ads", "name_ar": "الألعاب الإعلانية التفاعلية", "port": 8016, "env": "PLAYABLE_ADS_ENGINE_URL"},
    {"engine_id": "product_configurator_3d", "name_ar": "مخصّصات المنتجات 3D", "port": 8017, "env": "CONFIGURATOR_3D_ENGINE_URL"},
    {"engine_id": "scorm_elearning", "name_ar": "المحتوى التعليمي SCORM", "port": 8018, "env": "SCORM_ENGINE_URL"},
    {"engine_id": "real_estate_floorplan", "name_ar": "العقارات والمخططات 2D/DXF/3D", "port": 8019, "env": "FLOORPLAN_ENGINE_URL"},
    {"engine_id": "pitchdeck_reports", "name_ar": "العروض التقديمية والتقارير", "port": 8020, "env": "PITCHDECK_ENGINE_URL"},
]


def _probe_url_sync(url: str, timeout_s: float = 0.4) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=timeout_s) as resp:
            return resp.status == 200
    except Exception:
        return False


class PlatformTelemetryService:
    def __init__(self) -> None:
        self._finetune_samples: List[FineTuneSample] = [
            FineTuneSample(
                sample_id="ft_001",
                engine_id="real_estate_floorplan",
                prompt="مخطط شقة 120 متر مع 3 غرف نوم ومطبخ مفتوح",
                blueprint_json={"footprint_width_m": 12.0, "footprint_depth_m": 10.0, "rooms_count": 8},
                verified_clean=True,
            ),
            FineTuneSample(
                sample_id="ft_002",
                engine_id="pitchdeck_reports",
                prompt="عرض استثماري لمنصة دفع إلكتروني مع توقعات الإيرادات",
                blueprint_json={"slides_count": 6, "has_revenue_chart": True, "has_comparison_table": True},
                verified_clean=True,
            ),
            FineTuneSample(
                sample_id="ft_003",
                engine_id="flutter_supabase_app",
                prompt="تطبيق متجر قهوة مختصة مع قاعدة بيانات وسلة طلبات",
                blueprint_json={"tables": ["orders", "products"], "rls_enabled": True},
                verified_clean=True,
            ),
        ]
        self._cyber_alerts: List[CyberAlertItem] = [
            CyberAlertItem(
                alert_id="sec_901",
                engine_id="flutter_supabase_app",
                severity="high",
                title="تنبيه سياسات RLS في جدول مسودة",
                detail="تم رصد جدول تجريبي في مسودة مستخدم قبل ربط سياسة القراءة المقيّدة؛ تم حظر النشر تلقائياً.",
                timestamp="2026-12-20 14:10 UTC",
            ),
            CyberAlertItem(
                alert_id="sec_902",
                engine_id="playable_ads",
                severity="medium",
                title="محاولة حقن نص غير معقّم في عنوان لعبة إعلانية",
                detail="قام درع البرومبت بتعقيم النص وإزالة أي وسوم أو أوامر غير مسموحة قبل التمرير للمحرك.",
                timestamp="2026-12-20 14:55 UTC",
            ),
        ]
        self._demand_stats: List[ProjectDemandItem] = [
            ProjectDemandItem(engine_id="pitchdeck_reports", engine_name_ar="العروض التقديمية والتقارير", request_count=412, demand_share_pct=24.8, build_conversion_rate_pct=19.4),
            ProjectDemandItem(engine_id="real_estate_floorplan", engine_name_ar="العقارات والمخططات 2D/DXF/3D", request_count=328, demand_share_pct=19.7, build_conversion_rate_pct=22.1),
            ProjectDemandItem(engine_id="flutter_supabase_app", engine_name_ar="تطبيقات Flutter + Supabase", request_count=275, demand_share_pct=16.5, build_conversion_rate_pct=17.8),
            ProjectDemandItem(engine_id="playable_ads", engine_name_ar="الألعاب الإعلانية التفاعلية", request_count=219, demand_share_pct=13.2, build_conversion_rate_pct=15.6),
            ProjectDemandItem(engine_id="automation_bots", engine_name_ar="بوتات واتساب وتيليجرام", request_count=164, demand_share_pct=9.9, build_conversion_rate_pct=18.2),
            ProjectDemandItem(engine_id="product_configurator_3d", engine_name_ar="مخصّصات المنتجات 3D", request_count=108, demand_share_pct=6.5, build_conversion_rate_pct=14.0),
            ProjectDemandItem(engine_id="scorm_elearning", engine_name_ar="المحتوى التعليمي SCORM", request_count=67, demand_share_pct=4.0, build_conversion_rate_pct=25.0),
            ProjectDemandItem(engine_id="video_120fps", engine_name_ar="الفيديوهات 120 FPS", request_count=44, demand_share_pct=2.6, build_conversion_rate_pct=13.6),
            ProjectDemandItem(engine_id="cad_3d_print", engine_name_ar="التصميم الهندسي والطباعة 3D", request_count=24, demand_share_pct=1.4, build_conversion_rate_pct=16.7),
            ProjectDemandItem(engine_id="chrome_extension", engine_name_ar="إضافات متصفح Chrome MV3", request_count=14, demand_share_pct=0.8, build_conversion_rate_pct=14.3),
        ]

    async def _probe_engine(self, meta: Dict[str, Any]) -> EngineHealthItem:
        base_url = os.getenv(meta["env"], f"http://localhost:{meta['port']}").rstrip("/")
        online = await asyncio.to_thread(_probe_url_sync, f"{base_url}/openapi.json", 0.35)
        return EngineHealthItem(
            engine_id=meta["engine_id"],
            name_ar=meta["name_ar"],
            port=meta["port"],
            online=online,
            active_jobs=1 if online else 0,
            avg_latency_ms=115 if online else 0,
        )

    async def get_ten_engines_status(self) -> List[EngineHealthItem]:
        return list(await asyncio.gather(*(self._probe_engine(m) for m in TEN_ENGINES_META)))

    def get_gpu_telemetry(self) -> GpuTelemetry:
        if shutil.which("nvidia-smi"):
            try:
                out = subprocess.check_output(
                    [
                        "nvidia-smi",
                        "--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu",
                        "--format=csv,noheader,nounits",
                    ],
                    text=True,
                    timeout=2.0,
                ).strip()
                parts = [p.strip() for p in out.splitlines()[0].split(",")]
                if len(parts) >= 5:
                    return GpuTelemetry(
                        source="nvidia_smi",
                        gpu_name=parts[0],
                        utilization_pct=float(parts[1]),
                        vram_used_gb=round(float(parts[2]) / 1024.0, 2),
                        vram_total_gb=max(1.0, round(float(parts[3]) / 1024.0, 2)),
                        temperature_c=float(parts[4]),
                        active_model_tier="heavy_32b_build" if float(parts[1]) >= 45.0 else "light_7b_free",
                    )
            except Exception:
                pass
        return GpuTelemetry(
            source="simulated_fallback",
            gpu_name="Cloud GPU Node (L40S / 48GB VRAM)",
            utilization_pct=34.5,
            vram_used_gb=16.4,
            vram_total_gb=48.0,
            temperature_c=58.0,
            active_model_tier="light_7b_free",
        )

    def get_cyber_alerts(self) -> List[CyberAlertItem]:
        return list(self._cyber_alerts)

    def get_project_demand(self) -> List[ProjectDemandItem]:
        return list(self._demand_stats)

    def get_monthly_costs(
        self,
        *,
        active_build_subscribers: int = 35,
        monthly_price_per_build_user_usd: float = 29.0,
    ) -> MonthlyCostBreakdown:
        gpu_cost = 420.0
        storage_cost = 65.0
        inference_cost = 115.0
        total_cost = round(gpu_cost + storage_cost + inference_cost, 2)
        revenue = round(active_build_subscribers * monthly_price_per_build_user_usd, 2)
        return MonthlyCostBreakdown(
            month_label="2026-12",
            gpu_cloud_hosting_usd=gpu_cost,
            storage_bandwidth_usd=storage_cost,
            llm_inference_compute_usd=inference_cost,
            total_monthly_project_cost_usd=total_cost,
            active_build_subscribers=active_build_subscribers,
            monthly_price_per_build_user_usd=monthly_price_per_build_user_usd,
            estimated_monthly_revenue_usd=revenue,
            net_monthly_margin_usd=round(revenue - total_cost, 2),
        )

    def export_finetune_jsonl(self) -> str:
        lines = []
        for s in self._finetune_samples:
            record = {
                "messages": [
                    {"role": "system", "content": f"You are NovaPath structured blueprint generator for {s.engine_id}."},
                    {"role": "user", "content": s.prompt},
                    {"role": "assistant", "content": json.dumps(s.blueprint_json, ensure_ascii=False)},
                ]
            }
            lines.append(json.dumps(record, ensure_ascii=False))
        return "\n".join(lines) + ("\n" if lines else "")
