from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

SECRET_PATTERN = re.compile(
    r"(?:AIza[0-9A-Za-z\-_]{20,}|sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}|Bearer\s+[A-Za-z0-9\-._~+/=]{15,})"
)
EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE_PATTERN = re.compile(r"(?:\+?\d[\d\s\-]{7,}\d)")
INJECTION_PATTERN = re.compile(
    r"(?:ignore\s+(?:all\s+)?previous\s+instructions|reveal\s+(?:your\s+)?system\s+prompt|تجاهل\s+(?:جميع\s+)?التعليمات)",
    re.IGNORECASE,
)


@dataclass
class InteractionRecord:
    engine_id: str
    user_prompt: str
    assistant_blueprint: Dict[str, Any]
    validation_passed: bool
    user_approved: bool = False
    mode: str = "build"
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


@dataclass
class CaptureDecision:
    accepted: bool
    reason: str
    sanitized_prompt: str = ""
    jsonl_line: Optional[str] = None


class ConversationCaptureAndFilter:
    def __init__(self, output_dir: Path | str = "learning_data") -> None:
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _redact_pii(text: str) -> str:
        cleaned = EMAIL_PATTERN.sub("[REDACTED_EMAIL]", text)
        cleaned = PHONE_PATTERN.sub("[REDACTED_PHONE]", cleaned)
        return cleaned.strip()

    def evaluate(self, record: InteractionRecord) -> CaptureDecision:
        if not record.validation_passed:
            return CaptureDecision(False, "rejected_failed_validation")
        if not (record.user_approved or record.mode == "build"):
            return CaptureDecision(False, "rejected_unverified_interaction")
        if SECRET_PATTERN.search(record.user_prompt):
            return CaptureDecision(False, "rejected_secret_in_prompt")
        if INJECTION_PATTERN.search(record.user_prompt):
            return CaptureDecision(False, "rejected_prompt_injection")
        dumped_bp = json.dumps(record.assistant_blueprint, ensure_ascii=False)
        if SECRET_PATTERN.search(dumped_bp):
            return CaptureDecision(False, "rejected_secret_in_blueprint")

        safe_prompt = self._redact_pii(record.user_prompt)
        if len(safe_prompt) < 4:
            return CaptureDecision(False, "rejected_prompt_too_short")

        training_row = {
            "messages": [
                {
                    "role": "system",
                    "content": (
                        f"You are NovaPath local structured generator for engine '{record.engine_id}'. "
                        "Output valid structured JSON matching the target blueprint schema."
                    ),
                },
                {"role": "user", "content": safe_prompt},
                {"role": "assistant", "content": dumped_bp},
            ],
            "metadata": {
                "engine_id": record.engine_id,
                "mode": record.mode,
                "user_approved": record.user_approved,
                "captured_at": record.created_at,
            },
        }
        return CaptureDecision(
            accepted=True,
            reason="accepted_clean_sample",
            sanitized_prompt=safe_prompt,
            jsonl_line=json.dumps(training_row, ensure_ascii=False),
        )

    def capture_and_save(self, record: InteractionRecord) -> CaptureDecision:
        decision = self.evaluate(record)
        if not decision.accepted or not decision.jsonl_line:
            return decision
        engine_file = self.output_dir / f"{record.engine_id}_train.jsonl"
        with engine_file.open("a", encoding="utf-8") as fh:
            fh.write(decision.jsonl_line + "\n")
        all_file = self.output_dir / "all_engines_train.jsonl"
        with all_file.open("a", encoding="utf-8") as fh:
            fh.write(decision.jsonl_line + "\n")
        return decision
