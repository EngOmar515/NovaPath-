from __future__ import annotations

import asyncio
import tempfile

from app.agents.project_watchdog import ProjectWatchdogAgent
from app.auth.rbac_guard import (
    AccessDeniedError,
    issue_session_token,
    require_primary_super_admin,
)
from app.telemetry.platform_telemetry import PlatformTelemetryService
from billing.subscription_plans import PRICING_STRATEGIES, get_plan_spec
from learning.lora_scheduler_and_gate import CandidateEvalMetrics
from learning.router_learning_integration import RoutedGenerationRequest, RouterLearningIntegration
from learning.router_learning_integration_batch2 import AdminLearningObserver
from learning.successful_blueprint_retriever_batch2 import UnifiedLearningCoordinator
from preview.live_build_orchestrator import LiveBuildPreviewOrchestrator
from routing.model_tier_router import LightVsHeavyModelRouter
from routing.model_tier_router_batch2 import TieredExecutionRunner


async def _main() -> None:
    # 1. Primary Super Admin lock
    tok = issue_session_token("omarrabbaa515@gmail.com", "super_admin")
    admin_info = require_primary_super_admin(f"Bearer {tok}")
    assert admin_info["is_primary_admin"] is True

    other_tok = issue_session_token("user@example.com", "super_admin")
    denied = False
    try:
        require_primary_super_admin(f"Bearer {other_tok}")
    except AccessDeniedError as exc:
        denied = exc.status_code == 403
    assert denied

    # 2. Telemetry + Watchdog
    telem = PlatformTelemetryService()
    engines = await telem.get_ten_engines_status()
    gpu = telem.get_gpu_telemetry()
    alerts = telem.get_cyber_alerts()
    costs = telem.get_monthly_costs(active_build_subscribers=40, monthly_price_per_build_user_usd=29.0)
    assert len(engines) == 10
    assert costs.net_monthly_margin_usd == 560.0

    wd = ProjectWatchdogAgent().inspect_project(
        project_name="NovaPath",
        engines=engines,
        gpu=gpu,
        cyber_alerts=alerts,
        monthly_costs=costs,
    )
    assert wd.total_checks >= 4

    # 3. Subscription Plans (Base, Plus, Pro, Ultra) & Tiered Routing (Algorithm 6)
    assert len(PRICING_STRATEGIES) == 3
    ultra_spec = get_plan_spec("Ultra", strategy="balanced_growth")
    assert ultra_spec.engine_power_pct == 100 and ultra_spec.max_parallel_engines == 10

    router = LightVsHeavyModelRouter()
    pro_cfg = router.resolve_for_plan("Pro")
    assert pro_cfg.model_name == "qwen2.5-coder:32b" and pro_cfg.engine_power_pct == 80

    # 4. Learning Algorithms (1 -> 5)
    with tempfile.TemporaryDirectory() as tmpdir:
        coord = UnifiedLearningCoordinator(data_dir=tmpdir, batch_threshold=2)
        coord.registry.register_baseline("real_estate_floorplan", "v1.0.0", "/models/fp_v1")
        r_learn = RouterLearningIntegration(coord)
        observer = AdminLearningObserver(coord)

        o1 = r_learn.execute_with_learning(
            RoutedGenerationRequest(
                engine_id="real_estate_floorplan",
                user_prompt="مخطط شقة 120 متر مع 3 غرف نوم",
                mode="build",
                user_approved=True,
                downloaded_artifact=True,
            ),
            generator_fn=lambda _p: {"area_m2": 120, "rooms": 4, "valid": True},
            validator_fn=lambda bp: bool(bp.get("valid")),
        )
        assert o1.captured_for_training is True and o1.batch_samples_count == 1

        o2 = r_learn.execute_with_learning(
            RoutedGenerationRequest(
                engine_id="real_estate_floorplan",
                user_prompt="أضف غرفة رابعة وحديقة صغيرة",
                mode="build",
                previous_prompt="مخطط شقة 120 متر مع 3 غرف نوم",
                previous_blueprint={"area_m2": 120, "rooms": 4},
                user_approved=True,
                downloaded_artifact=True,
            ),
            generator_fn=lambda _p: {"area_m2": 135, "rooms": 5, "garden": True, "valid": True},
            validator_fn=lambda bp: bool(bp.get("valid")),
        )
        assert "مخطط شقة 120 متر" in o2.enriched_prompt
        assert o2.batch_ready_for_lora is True

        job = coord.schedule_lora_if_ready(
            job_id="job_fp_01",
            engine_id="real_estate_floorplan",
            base_model="qwen2.5-coder:32b",
        )
        assert job is not None

        promoted = coord.evaluate_and_promote_model(
            engine_id="real_estate_floorplan",
            candidate_version="v1.1.0",
            adapter_path="/adapters/fp_v1_1",
            metrics=CandidateEvalMetrics("v1.1.0", 0.99, 0.92, 0.88, 0.82),
        )
        assert promoted is True

        snap = observer.build_admin_learning_summary(["real_estate_floorplan"])
        assert snap.per_engine["real_estate_floorplan"].active_model_version == "v1.1.0"

        runner = TieredExecutionRunner(router)
        free_res = runner.run(
            tier="free_preview",
            prompt="معاينة شقة",
            generate_fn=lambda cfg, _p, _fb: {"model": cfg.model_name, "valid": False},
            validate_fn=lambda d: (bool(d.get("valid")), "invalid"),
        )
        assert free_res.model_used == "qwen2.5:7b" and free_res.heal_rounds_used == 0

        build_res = runner.run(
            tier="paid_build",
            prompt="بناء شقة",
            generate_fn=lambda cfg, _p, fb: {"model": cfg.model_name, "valid": bool(fb)},
            validate_fn=lambda d: (bool(d.get("valid")), "fix_layout"),
        )
        assert build_res.model_used == "qwen2.5-coder:32b" and build_res.heal_rounds_used == 1 and build_res.passed is True

    # 5. Live Project Preview Engine (Algorithm 7)
    orch = LiveBuildPreviewOrchestrator()

    base_out = orch.run_live_build(
        project_id="proj_base_01",
        engine_id="playable_ads",
        tier="Base",
        prompt="لعبة إعلانية بسيطة",
        generate_fn=lambda _c, _p, _fb: {
            "html": '<div onclick="alert(1)"><script>evil()</script><h1>إعلان</h1></div>',
            "valid": False,
        },
        validate_fn=lambda d: (bool(d.get("valid")), "missing_cta"),
    )
    assert base_out.passed is False
    assert base_out.power_pct == 25
    assert base_out.final_document is not None
    assert base_out.final_document.watermarked is True
    assert base_out.final_document.iframe_sandbox_attr == ""
    assert "<script>" not in base_out.final_document.html_document
    assert "onclick" not in base_out.final_document.html_document

    pro_out = orch.run_live_build(
        project_id="proj_pro_01",
        engine_id="real_estate_floorplan",
        tier="Pro",
        prompt="مخطط شقة 120 متر",
        generate_fn=lambda cfg, _p, fb: (
            {
                "footprint_width_m": 12.0,
                "footprint_depth_m": 10.0,
                "rooms": [{"name": "غرفة نوم", "x": 0, "y": 0, "w": 4, "h": 4}],
                "valid": True,
                "model": cfg["model"],
            }
            if fb
            else {"footprint_width_m": 12.0, "footprint_depth_m": 10.0, "rooms": [], "valid": False}
        ),
        validate_fn=lambda d: (bool(d.get("valid")), "empty_rooms_list"),
    )
    assert pro_out.passed is True
    assert pro_out.power_pct == 80
    assert pro_out.heal_rounds_used == 1
    assert pro_out.final_document is not None
    assert pro_out.final_document.watermarked is False
    assert "<svg" in pro_out.final_document.html_document
    assert any('"stage": "healing"' in chunk for chunk in pro_out.sse_stream)

    print(
        f"ALL V3 CHECKS PASSED: Admin={admin_info['email']} | Engines={len(engines)} | "
        f"Plans=4x3 | LivePreviewSSE={len(pro_out.sse_stream)} events | NetMargin=${costs.net_monthly_margin_usd:.0f}"
    )


if __name__ == "__main__":
    asyncio.run(_main())
