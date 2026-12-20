from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, Optional

from learning.conversation_capture import InteractionRecord
from learning.correction_and_quality import RevisionEvent
from learning.successful_blueprint_retriever_batch2 import UnifiedLearningCoordinator


@dataclass
class RoutedGenerationRequest:
    engine_id: str
    user_prompt: str
    mode: str = "build"
    previous_prompt: Optional[str] = None
    previous_blueprint: Optional[Dict[str, Any]] = None
    user_approved: bool = False
    downloaded_artifact: bool = False


@dataclass
class RoutedGenerationOutcome:
    engine_id: str
    enriched_prompt: str
    blueprint: Dict[str, Any]
    validation_passed: bool
    captured_for_training: bool
    batch_ready_for_lora: bool
    batch_samples_count: int


class RouterLearningIntegration:
    def __init__(self, coordinator: UnifiedLearningCoordinator) -> None:
        self.coordinator = coordinator

    def build_enriched_prompt(self, engine_id: str, user_prompt: str) -> str:
        few_shot = self.coordinator.prepare_context_before_generation(engine_id, user_prompt)
        if not few_shot:
            return user_prompt.strip()
        return f"{few_shot}\n\nالطلب الحالي للعميل:\n{user_prompt.strip()}"

    def execute_with_learning(
        self,
        req: RoutedGenerationRequest,
        generator_fn: Callable[[str], Dict[str, Any]],
        validator_fn: Callable[[Dict[str, Any]], bool],
    ) -> RoutedGenerationOutcome:
        enriched_prompt = self.build_enriched_prompt(req.engine_id, req.user_prompt)
        blueprint = generator_fn(enriched_prompt)
        passed = bool(validator_fn(blueprint))

        captured = False
        batch_ready = False
        batch_count = 0

        if passed:
            if req.previous_prompt and req.previous_blueprint:
                rev_event = RevisionEvent(
                    engine_id=req.engine_id,
                    initial_prompt=req.previous_prompt,
                    initial_blueprint=req.previous_blueprint,
                    correction_prompt=req.user_prompt,
                    revised_blueprint=blueprint,
                    validation_passed=True,
                    user_approved=req.user_approved,
                    downloaded_artifact=req.downloaded_artifact,
                )
                captured = self.coordinator.record_approved_revision(rev_event)
                batch_count = self.coordinator.batch_manager._count_lines(
                    self.coordinator.capture.output_dir / f"{req.engine_id}_train.jsonl"
                )
                batch_ready = batch_count >= self.coordinator.batch_manager.batch_threshold
            else:
                record = InteractionRecord(
                    engine_id=req.engine_id,
                    user_prompt=req.user_prompt,
                    assistant_blueprint=blueprint,
                    validation_passed=True,
                    user_approved=req.user_approved,
                    mode=req.mode,
                )
                summary = self.coordinator.record_completed_interaction(record)
                captured = summary.captured_accepted
                batch_count = summary.batch_samples_count
                batch_ready = summary.batch_ready_for_lora

        return RoutedGenerationOutcome(
            engine_id=req.engine_id,
            enriched_prompt=enriched_prompt,
            blueprint=blueprint,
            validation_passed=passed,
            captured_for_training=captured,
            batch_ready_for_lora=batch_ready,
            batch_samples_count=batch_count,
        )
