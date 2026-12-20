from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict

from learning.conversation_capture import ConversationCaptureAndFilter, InteractionRecord


@dataclass
class BatchReadiness:
    engine_id: str
    accepted_samples: int
    threshold: int
    ready_for_training: bool
    remaining_samples: int


class BatchAwareCaptureManager:
    def __init__(self, capture_service: ConversationCaptureAndFilter, batch_threshold: int = 50) -> None:
        self.capture = capture_service
        self.batch_threshold = max(1, batch_threshold)
        self._counts: Dict[str, int] = {}

    def _count_lines(self, file_path: Path) -> int:
        if not file_path.exists():
            return 0
        with file_path.open("r", encoding="utf-8") as fh:
            return sum(1 for line in fh if line.strip())

    def record_interaction(self, record: InteractionRecord) -> BatchReadiness:
        self.capture.capture_and_save(record)
        engine_file = self.capture.output_dir / f"{record.engine_id}_train.jsonl"
        current_total = self._count_lines(engine_file)
        self._counts[record.engine_id] = current_total
        return BatchReadiness(
            engine_id=record.engine_id,
            accepted_samples=current_total,
            threshold=self.batch_threshold,
            ready_for_training=current_total >= self.batch_threshold,
            remaining_samples=max(0, self.batch_threshold - current_total),
        )
