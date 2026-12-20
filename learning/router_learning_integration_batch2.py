from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List

from learning.successful_blueprint_retriever_batch2 import UnifiedLearningCoordinator


@dataclass
class EngineLearningSnapshot:
    engine_id: str
    accepted_samples: int
    threshold: int
    ready_for_lora: bool
    active_model_version: str


@dataclass
class AdminLearningStatus:
    total_accepted_samples: int
    engines_ready_for_lora: List[str] = field(default_factory=list)
    per_engine: Dict[str, EngineLearningSnapshot] = field(default_factory=dict)


class AdminLearningObserver:
    def __init__(self, coordinator: UnifiedLearningCoordinator) -> None:
        self.coordinator = coordinator

    def build_admin_learning_summary(self, engine_ids: List[str]) -> AdminLearningStatus:
        threshold = self.coordinator.batch_manager.batch_threshold
        per_engine: Dict[str, EngineLearningSnapshot] = {}
        ready_list: List[str] = []
        total_samples = 0

        for eng_id in engine_ids:
            train_file = self.coordinator.capture.output_dir / f"{eng_id}_train.jsonl"
            count = self.coordinator.batch_manager._count_lines(train_file)
            total_samples += count
            is_ready = count >= threshold
            if is_ready:
                ready_list.append(eng_id)
            active_rec = self.coordinator.registry.get_active(eng_id)
            active_ver = active_rec.version_id if active_rec else "unregistered"
            per_engine[eng_id] = EngineLearningSnapshot(
                engine_id=eng_id,
                accepted_samples=count,
                threshold=threshold,
                ready_for_lora=is_ready,
                active_model_version=active_ver,
            )

        return AdminLearningStatus(
            total_accepted_samples=total_samples,
            engines_ready_for_lora=ready_list,
            per_engine=per_engine,
        )
