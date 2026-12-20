from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from learning.conversation_capture import ConversationCaptureAndFilter, InteractionRecord
from learning.conversation_capture_batch2 import BatchAwareCaptureManager
from learning.correction_and_quality import CorrectionAndQualityScorer, RevisionEvent
from learning.correction_and_quality_batch2 import RevisionTrainingBridge
from learning.lora_scheduler_and_gate import (
    CandidateEvalMetrics,
    LoraTrainingJobSpec,
    LoraTrainingSchedulerAndGate,
)
from learning.lora_scheduler_and_gate_batch2 import ModelRegistry
from learning.successful_blueprint_retriever import SuccessfulBlueprintRetriever


@dataclass
class LearningCycleSummary:
    few_shot_context: str
    captured_accepted: bool
    capture_reason: str
    batch_samples_count: int
    batch_ready_for_lora: bool


class UnifiedLearningCoordinator:
    def __init__(
        self,
        data_dir: Path | str = "learning_data",
        batch_threshold: int = 50,
        min_training_score: float = 0.65,
    ) -> None:
        self.capture = ConversationCaptureAndFilter(output_dir=data_dir)
        self.batch_manager = BatchAwareCaptureManager(self.capture, batch_threshold=batch_threshold)
        self.scorer = CorrectionAndQualityScorer(min_training_score=min_training_score)
        self.revision_bridge = RevisionTrainingBridge(self.scorer, self.capture)
        self.scheduler = LoraTrainingSchedulerAndGate(min_samples=batch_threshold)
        self.registry = ModelRegistry()
        self.retriever = SuccessfulBlueprintRetriever(max_examples=3, max_prompt_chars=2400)

    def prepare_context_before_generation(self, engine_id: str, user_prompt: str) -> str:
        return self.retriever.build_few_shot_context(engine_id, user_prompt)

    def record_completed_interaction(self, record: InteractionRecord) -> LearningCycleSummary:
        decision = self.capture.evaluate(record)
        batch_status = self.batch_manager.record_interaction(record)
        if decision.accepted:
            self.retriever.add_example(
                engine_id=record.engine_id,
                prompt=decision.sanitized_prompt or record.user_prompt,
                blueprint_json=record.assistant_blueprint,
            )
        return LearningCycleSummary(
            few_shot_context="",
            captured_accepted=decision.accepted,
            capture_reason=decision.reason,
            batch_samples_count=batch_status.accepted_samples,
            batch_ready_for_lora=batch_status.ready_for_training,
        )

    def record_approved_revision(self, event: RevisionEvent) -> bool:
        reason = self.revision_bridge.ingest_revision(event)
        if reason:
            self.retriever.add_example(
                engine_id=event.engine_id,
                prompt=f"{event.initial_prompt} | {event.correction_prompt}",
                blueprint_json=event.revised_blueprint,
            )
            return True
        return False

    def schedule_lora_if_ready(
        self,
        *,
        job_id: str,
        engine_id: str,
        base_model: str,
    ) -> Optional[LoraTrainingJobSpec]:
        dataset_file = self.capture.output_dir / f"{engine_id}_train.jsonl"
        return self.scheduler.schedule_job(
            job_id=job_id,
            engine_id=engine_id,
            base_model=base_model,
            dataset_file=dataset_file,
        )

    def evaluate_and_promote_model(
        self,
        *,
        engine_id: str,
        candidate_version: str,
        adapter_path: str,
        metrics: CandidateEvalMetrics,
    ) -> bool:
        decision = self.scheduler.evaluate_release_gate(metrics)
        promoted = self.registry.promote_if_approved(
            engine_id=engine_id,
            candidate_version=candidate_version,
            adapter_path=adapter_path,
            decision=decision,
        )
        return promoted is not None
