from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List


@dataclass
class RevisionEvent:
    engine_id: str
    initial_prompt: str
    initial_blueprint: Dict[str, Any]
    correction_prompt: str
    revised_blueprint: Dict[str, Any]
    validation_passed: bool
    user_approved: bool = False
    downloaded_artifact: bool = False
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


@dataclass
class QualityAssessment:
    score: float
    tier: str
    reasons: List[str]
    training_ready: bool
    merged_prompt: str
    target_blueprint: Dict[str, Any]


class CorrectionAndQualityScorer:
    def __init__(self, min_training_score: float = 0.65) -> None:
        self.min_training_score = max(0.0, min(1.0, min_training_score))

    def score_revision(self, event: RevisionEvent) -> QualityAssessment:
        reasons: List[str] = []
        score = 0.0
        if not event.validation_passed:
            return QualityAssessment(0.0, "rejected", ["validation_failed"], False, "", {})

        score += 0.45
        reasons.append("passed_validator(+0.45)")
        if isinstance(event.revised_blueprint, dict) and len(event.revised_blueprint) > 0:
            score += 0.15
            reasons.append("non_empty_blueprint(+0.15)")
        if event.user_approved:
            score += 0.25
            reasons.append("user_approved(+0.25)")
        if event.downloaded_artifact:
            score += 0.15
            reasons.append("artifact_downloaded(+0.15)")

        score = round(min(1.0, score), 3)
        tier = "high_value_training" if score >= 0.85 else ("standard_training" if score >= self.min_training_score else "low_quality")
        merged_prompt = (
            f"الطلب الأساسي: {event.initial_prompt.strip()}\n"
            f"التعديل المطلوب: {event.correction_prompt.strip()}"
        )
        return QualityAssessment(
            score=score,
            tier=tier,
            reasons=reasons,
            training_ready=score >= self.min_training_score,
            merged_prompt=merged_prompt,
            target_blueprint=event.revised_blueprint,
        )
