from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Tuple

from billing.subscription_plans import PlanName, PricingStrategy, get_plan_spec
from preview.live_preview_core import LivePreviewManager, PreviewSession
from preview.sandbox_renderer import RenderedPreviewDocument, SandboxedPreviewRenderer


@dataclass
class LiveBuildOutcome:
    session: PreviewSession
    passed: bool
    model_used: str
    power_pct: int
    attempts_used: int
    heal_rounds_used: int
    final_document: Optional[RenderedPreviewDocument]
    sse_stream: List[str]


class LiveBuildPreviewOrchestrator:
    """يربط بناء المشروع المتدرج والإصلاح الذاتي ببث العرض الحي وعزل الـ iframe حسب الباقة."""

    def __init__(
        self,
        preview_manager: LivePreviewManager | None = None,
        renderer: SandboxedPreviewRenderer | None = None,
        pricing_strategy: PricingStrategy = "balanced_growth",
    ) -> None:
        self.preview_manager = preview_manager or LivePreviewManager()
        self.renderer = renderer or SandboxedPreviewRenderer()
        self.pricing_strategy = pricing_strategy

    def run_live_build(
        self,
        *,
        project_id: str,
        engine_id: str,
        tier: PlanName,
        prompt: str,
        generate_fn: Callable[[Dict[str, Any], str, Optional[str]], Dict[str, Any]],
        validate_fn: Callable[[Dict[str, Any]], Tuple[bool, str]],
    ) -> LiveBuildOutcome:
        plan_spec = get_plan_spec(tier, strategy=self.pricing_strategy)
        cfg = {
            "model": plan_spec.model_name,
            "max_tokens": plan_spec.max_tokens,
            "max_heal_rounds": plan_spec.max_heal_rounds,
            "power_pct": plan_spec.engine_power_pct,
            "max_parallel_engines": plan_spec.max_parallel_engines,
        }
        session = self.preview_manager.create_session(
            project_id=project_id,
            engine_id=engine_id,
            tier=tier,
        )

        self.preview_manager.push_update(
            session_id=session.session_id,
            stage="planning",
            progress_pct=15,
            message_ar=f"جاري تحليل الطلب وتجهيز بنية المحرك ({cfg['model']} — قوة {cfg['power_pct']}%)",
            partial_artifact={"summary": prompt, "model": cfg["model"]},
        )

        feedback: Optional[str] = None
        attempts = 0
        heals = 0
        max_attempts = 1 + int(cfg["max_heal_rounds"])
        artifact: Dict[str, Any] = {}
        passed = False
        last_issue = ""

        while attempts < max_attempts:
            attempts += 1
            if attempts == 1:
                self.preview_manager.push_update(
                    session_id=session.session_id,
                    stage="generating",
                    progress_pct=45,
                    message_ar="جاري توليد المسودة الأولية للمشروع وبث المعاينة الحية...",
                    partial_artifact={"summary": "توليد المسودة الأولى...", "attempt": attempts},
                )
            else:
                heals += 1
                self.preview_manager.push_update(
                    session_id=session.session_id,
                    stage="healing",
                    progress_pct=min(85, 55 + heals * 12),
                    message_ar=f"جولة إصلاح ذاتي ({heals}/{cfg['max_heal_rounds']}) لمعالجة: {last_issue}",
                    partial_artifact=artifact,
                )

            artifact = generate_fn(cfg, prompt, feedback)

            self.preview_manager.push_update(
                session_id=session.session_id,
                stage="validating",
                progress_pct=min(90, 60 + heals * 10),
                message_ar="جاري فحص المخرجات والتحقق من الجودة والأمان...",
                partial_artifact=artifact,
            )

            passed, last_issue = validate_fn(artifact)
            if passed:
                break
            if int(cfg["max_heal_rounds"]) == 0 or heals >= int(cfg["max_heal_rounds"]):
                break
            feedback = last_issue

        final_stage = "ready" if passed else "failed"
        final_msg = (
            "اكتمل بناء المشروع بنجاح وأصبحت المعاينة الحية جاهزة."
            if passed
            else f"توقف البناء عند ملاحظة: {last_issue}"
        )
        final_event = self.preview_manager.push_update(
            session_id=session.session_id,
            stage=final_stage,
            progress_pct=100 if passed else session.progress_pct,
            message_ar=final_msg,
            partial_artifact=artifact,
        )

        final_doc = self.renderer.render(final_event) if final_event else None
        sse_stream = [ev.to_sse() for ev in session.events]

        return LiveBuildOutcome(
            session=session,
            passed=passed,
            model_used=str(cfg["model"]),
            power_pct=int(cfg["power_pct"]),
            attempts_used=attempts,
            heal_rounds_used=heals,
            final_document=final_doc,
            sse_stream=sse_stream,
        )
