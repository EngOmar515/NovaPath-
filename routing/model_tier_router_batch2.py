from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, Tuple

from routing.model_tier_router import (
    LightVsHeavyModelRouter,
    ResolvedModelConfig,
    TierMode,
)


@dataclass
class TieredExecutionResult:
    tier: TierMode
    model_used: str
    passed: bool
    attempts_used: int
    heal_rounds_used: int
    payload: Dict[str, Any]


class TieredExecutionRunner:
    def __init__(self, router: LightVsHeavyModelRouter | None = None) -> None:
        self.router = router or LightVsHeavyModelRouter()

    def run(
        self,
        *,
        tier: TierMode,
        prompt: str,
        generate_fn: Callable[[ResolvedModelConfig, str, str | None], Dict[str, Any]],
        validate_fn: Callable[[Dict[str, Any]], Tuple[bool, str]],
    ) -> TieredExecutionResult:
        cfg = self.router.resolve(tier)
        feedback: str | None = None
        attempts = 0
        heals = 0
        payload: Dict[str, Any] = {}
        passed = False
        max_attempts = 1 + cfg.max_heal_rounds

        while attempts < max_attempts:
            attempts += 1
            if attempts > 1:
                heals += 1
            payload = generate_fn(cfg, prompt, feedback)
            passed, issue = validate_fn(payload)
            if passed:
                break
            if cfg.max_heal_rounds == 0 or heals >= cfg.max_heal_rounds:
                break
            feedback = issue

        return TieredExecutionResult(
            tier=tier,
            model_used=cfg.model_name,
            passed=passed,
            attempts_used=attempts,
            heal_rounds_used=heals,
            payload=payload,
        )
