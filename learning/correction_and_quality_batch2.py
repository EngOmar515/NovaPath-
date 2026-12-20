from __future__ import annotations

from typing import Optional

from learning.conversation_capture import ConversationCaptureAndFilter, InteractionRecord
from learning.correction_and_quality import CorrectionAndQualityScorer, RevisionEvent


class RevisionTrainingBridge:
    def __init__(self, scorer: CorrectionAndQualityScorer, capture: ConversationCaptureAndFilter) -> None:
        self.scorer = scorer
        self.capture = capture

    def ingest_revision(self, event: RevisionEvent) -> Optional[str]:
        assessment = self.scorer.score_revision(event)
        if not assessment.training_ready:
            return None
        record = InteractionRecord(
            engine_id=event.engine_id,
            user_prompt=assessment.merged_prompt,
            assistant_blueprint=assessment.target_blueprint,
            validation_passed=event.validation_passed,
            user_approved=event.user_approved,
            mode="build",
        )
        decision = self.capture.capture_and_save(record)
        return decision.reason if decision.accepted else None
