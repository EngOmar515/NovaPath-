from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from billing.subscription_plans import PlanName, PricingStrategy, get_plan_spec

TierMode = Literal["free_chat", "free_preview", "paid_build"]


@dataclass
class ModelRoutingPolicy:
    light_model_name: str = "qwen2.5:7b"
    heavy_model_name: str = "qwen2.5-coder:32b"
    light_max_tokens: int = 512
    heavy_max_tokens: int = 2048
    heavy_max_heal_rounds: int = 2


@dataclass
class ResolvedModelConfig:
    tier: str
    model_name: str
    max_tokens: int
    max_heal_rounds: int
    temperature: float
    engine_power_pct: int = 100
    max_parallel_engines: int = 1


class LightVsHeavyModelRouter:
    def __init__(self, policy: ModelRoutingPolicy | None = None) -> None:
        self.policy = policy or ModelRoutingPolicy()

    def resolve(self, tier: TierMode) -> ResolvedModelConfig:
        if tier == "paid_build":
            return ResolvedModelConfig(
                tier="paid_build",
                model_name=self.policy.heavy_model_name,
                max_tokens=self.policy.heavy_max_tokens,
                max_heal_rounds=self.policy.heavy_max_heal_rounds,
                temperature=0.2,
                engine_power_pct=85,
                max_parallel_engines=3,
            )
        if tier == "free_preview":
            return ResolvedModelConfig(
                tier="free_preview",
                model_name=self.policy.light_model_name,
                max_tokens=min(self.policy.light_max_tokens, 640),
                max_heal_rounds=0,
                temperature=0.3,
                engine_power_pct=25,
                max_parallel_engines=1,
            )
        return ResolvedModelConfig(
            tier="free_chat",
            model_name=self.policy.light_model_name,
            max_tokens=self.policy.light_max_tokens,
            max_heal_rounds=0,
            temperature=0.5,
            engine_power_pct=25,
            max_parallel_engines=1,
        )

    def resolve_for_plan(
        self,
        plan: PlanName,
        strategy: PricingStrategy = "balanced_growth",
    ) -> ResolvedModelConfig:
        spec = get_plan_spec(plan, strategy=strategy)
        temp = 0.2 if plan in ("Pro", "Ultra") else (0.3 if plan == "Plus" else 0.45)
        return ResolvedModelConfig(
            tier=plan,
            model_name=spec.model_name,
            max_tokens=spec.max_tokens,
            max_heal_rounds=spec.max_heal_rounds,
            temperature=temp,
            engine_power_pct=spec.engine_power_pct,
            max_parallel_engines=spec.max_parallel_engines,
        )
