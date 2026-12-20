from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from learning.lora_scheduler_and_gate import ReleaseGateDecision


@dataclass
class ModelVersionRecord:
    version_id: str
    engine_id: str
    adapter_path: str
    is_active: bool = False
    passed_gate: bool = True
    notes: List[str] = field(default_factory=list)


class ModelRegistry:
    def __init__(self) -> None:
        self._versions_by_engine: Dict[str, List[ModelVersionRecord]] = {}

    def register_baseline(self, engine_id: str, version_id: str, adapter_path: str) -> ModelVersionRecord:
        rec = ModelVersionRecord(
            version_id=version_id,
            engine_id=engine_id,
            adapter_path=adapter_path,
            is_active=True,
            passed_gate=True,
            notes=["initial_stable_baseline"],
        )
        self._versions_by_engine[engine_id] = [rec]
        return rec

    def get_active(self, engine_id: str) -> Optional[ModelVersionRecord]:
        for rec in self._versions_by_engine.get(engine_id, []):
            if rec.is_active:
                return rec
        return None

    def promote_if_approved(
        self,
        *,
        engine_id: str,
        candidate_version: str,
        adapter_path: str,
        decision: ReleaseGateDecision,
    ) -> Optional[ModelVersionRecord]:
        if not decision.approved_for_production:
            return None
        existing = self._versions_by_engine.setdefault(engine_id, [])
        for rec in existing:
            rec.is_active = False
        new_rec = ModelVersionRecord(
            version_id=candidate_version,
            engine_id=engine_id,
            adapter_path=adapter_path,
            is_active=True,
            passed_gate=True,
            notes=list(decision.reasons),
        )
        existing.append(new_rec)
        return new_rec

    def rollback_to_previous(self, engine_id: str) -> Optional[ModelVersionRecord]:
        existing = self._versions_by_engine.get(engine_id, [])
        if len(existing) < 2:
            return self.get_active(engine_id)
        current = self.get_active(engine_id)
        if current:
            current.is_active = False
            current.notes.append("rolled_back_after_post_deploy_issue")
        for rec in reversed(existing):
            if rec is not current and rec.passed_gate:
                rec.is_active = True
                rec.notes.append("restored_as_active_version")
                return rec
        return None
