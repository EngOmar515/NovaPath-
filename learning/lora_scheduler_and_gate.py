from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional


@dataclass
class LoraTrainingJobSpec:
    job_id: str
    engine_id: str
    base_model: str
    dataset_path: str
    sample_count: int
    method: str = "qlora"
    lora_rank: int = 16
    epochs: int = 2
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_cli_command(self, output_adapter_dir: str) -> List[str]:
        return [
            "python",
            "-m",
            "train_lora",
            "--base-model",
            self.base_model,
            "--dataset",
            self.dataset_path,
            "--output-dir",
            output_adapter_dir,
            "--method",
            self.method,
            "--rank",
            str(self.lora_rank),
            "--epochs",
            str(self.epochs),
        ]


@dataclass
class CandidateEvalMetrics:
    candidate_version: str
    json_schema_pass_rate: float
    validator_pass_rate: float
    arabic_quality_score: float
    baseline_validator_pass_rate: float = 0.80


@dataclass
class ReleaseGateDecision:
    approved_for_production: bool
    decision_code: str
    reasons: List[str]


class LoraTrainingSchedulerAndGate:
    def __init__(
        self,
        min_samples: int = 25,
        min_json_pass_rate: float = 0.98,
        min_validator_pass_rate: float = 0.85,
    ) -> None:
        self.min_samples = max(1, min_samples)
        self.min_json_pass_rate = min_json_pass_rate
        self.min_validator_pass_rate = min_validator_pass_rate

    def count_valid_jsonl_rows(self, dataset_file: Path | str) -> int:
        p = Path(dataset_file)
        if not p.exists():
            return 0
        with p.open("r", encoding="utf-8") as fh:
            return sum(1 for line in fh if line.strip())

    def schedule_job(
        self,
        *,
        job_id: str,
        engine_id: str,
        base_model: str,
        dataset_file: Path | str,
        method: str = "qlora",
        lora_rank: int = 16,
        epochs: int = 2,
    ) -> Optional[LoraTrainingJobSpec]:
        rows = self.count_valid_jsonl_rows(dataset_file)
        if rows < self.min_samples:
            return None
        return LoraTrainingJobSpec(
            job_id=job_id,
            engine_id=engine_id,
            base_model=base_model,
            dataset_path=str(dataset_file),
            sample_count=rows,
            method=method,
            lora_rank=lora_rank,
            epochs=epochs,
        )

    def evaluate_release_gate(self, metrics: CandidateEvalMetrics) -> ReleaseGateDecision:
        reasons: List[str] = []
        if metrics.json_schema_pass_rate < self.min_json_pass_rate:
            reasons.append(f"json_schema_pass_rate ({metrics.json_schema_pass_rate:.2f}) < {self.min_json_pass_rate:.2f}")
        if metrics.validator_pass_rate < self.min_validator_pass_rate:
            reasons.append(f"validator_pass_rate ({metrics.validator_pass_rate:.2f}) < {self.min_validator_pass_rate:.2f}")
        if metrics.validator_pass_rate < metrics.baseline_validator_pass_rate:
            reasons.append(f"regression_vs_baseline ({metrics.validator_pass_rate:.2f} < {metrics.baseline_validator_pass_rate:.2f})")
        if metrics.arabic_quality_score < 0.75:
            reasons.append(f"arabic_quality_score ({metrics.arabic_quality_score:.2f}) < 0.75")

        if reasons:
            return ReleaseGateDecision(False, "rejected_by_quality_gate", reasons)
        return ReleaseGateDecision(True, "approved_for_staging_then_prod", ["all_quality_and_schema_gates_passed"])
