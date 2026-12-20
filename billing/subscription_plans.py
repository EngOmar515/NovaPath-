from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Literal

PlanName = Literal["Base", "Plus", "Pro", "Ultra"]
PricingStrategy = Literal["balanced_growth", "enterprise_teams", "economic_scale"]


@dataclass(frozen=True)
class SubscriptionPlanSpec:
    name: PlanName
    monthly_price_usd: float
    engine_power_pct: int
    model_name: str
    max_tokens: int
    max_heal_rounds: int
    max_parallel_engines: int
    watermarked_preview: bool
    interactive_preview: bool
    hot_reload_preview: bool
    few_shot_enabled: bool
    export_enabled: bool
    features_ar: List[str]


PRICING_STRATEGIES: Dict[PricingStrategy, Dict[PlanName, SubscriptionPlanSpec]] = {
    "balanced_growth": {
        "Base": SubscriptionPlanSpec(
            name="Base",
            monthly_price_usd=0.0,
            engine_power_pct=25,
            model_name="qwen2.5:7b",
            max_tokens=512,
            max_heal_rounds=0,
            max_parallel_engines=1,
            watermarked_preview=True,
            interactive_preview=False,
            hot_reload_preview=False,
            few_shot_enabled=False,
            export_enabled=False,
            features_ar=[
                "دردشة عادية ومعاينة حية بعلامة مائية فقط",
                "محرك واحد بالطلب دون إصلاح ذاتي",
                "سقف منخفض للتوكنز ومحاولات يومية محدودة",
            ],
        ),
        "Plus": SubscriptionPlanSpec(
            name="Plus",
            monthly_price_usd=15.0,
            engine_power_pct=50,
            model_name="qwen2.5:7b",
            max_tokens=1024,
            max_heal_rounds=1,
            max_parallel_engines=2,
            watermarked_preview=False,
            interactive_preview=True,
            hot_reload_preview=False,
            few_shot_enabled=False,
            export_enabled=True,
            features_ar=[
                "فتح تحميل الملفات الأساسية لمعظم المحركات",
                "معاينة حية تفاعلية بدون علامة مائية",
                "جولة إصلاح ذاتي واحدة وسجل مشاريع محفوظ",
            ],
        ),
        "Pro": SubscriptionPlanSpec(
            name="Pro",
            monthly_price_usd=39.0,
            engine_power_pct=80,
            model_name="qwen2.5-coder:32b",
            max_tokens=2048,
            max_heal_rounds=2,
            max_parallel_engines=3,
            watermarked_preview=False,
            interactive_preview=True,
            hot_reload_preview=True,
            few_shot_enabled=True,
            export_enabled=True,
            features_ar=[
                "تفعيل وضع Build الكامل على الموديل الثقيل 32B",
                "جولتا إصلاح ذاتي وتشغيل 3 محركات بالتوازي",
                "استرجاع الأمثلة الناجحة Few-Shot وتحديث حي Hot Reload",
                "فحص أمني كامل عبر CyberGuard قبل التسليم",
            ],
        ),
        "Ultra": SubscriptionPlanSpec(
            name="Ultra",
            monthly_price_usd=89.0,
            engine_power_pct=100,
            model_name="qwen2.5-coder:32b",
            max_tokens=4096,
            max_heal_rounds=3,
            max_parallel_engines=10,
            watermarked_preview=False,
            interactive_preview=True,
            hot_reload_preview=True,
            few_shot_enabled=True,
            export_enabled=True,
            features_ar=[
                "تشغيل حتى 10 محركات بالتوازي بأولوية قصوى على الـ GPU",
                "3 جولات إصلاح ذاتي وأعلى سقف توكنز (4096)",
                "معاينة حية تفاعلية فورية وتصدير مخصّص للمشاريع التجارية",
            ],
        ),
    },
    "enterprise_teams": {
        "Base": SubscriptionPlanSpec(
            name="Base", monthly_price_usd=0.0, engine_power_pct=20, model_name="qwen2.5:7b",
            max_tokens=512, max_heal_rounds=0, max_parallel_engines=1,
            watermarked_preview=True, interactive_preview=False, hot_reload_preview=False,
            few_shot_enabled=False, export_enabled=False,
            features_ar=["معاينة سريعة لتجربة المنصة قبل الاشتراك"],
        ),
        "Plus": SubscriptionPlanSpec(
            name="Plus", monthly_price_usd=29.0, engine_power_pct=55, model_name="qwen2.5:7b",
            max_tokens=1280, max_heal_rounds=1, max_parallel_engines=2,
            watermarked_preview=False, interactive_preview=True, hot_reload_preview=False,
            few_shot_enabled=True, export_enabled=True,
            features_ar=["للمستقلين: فتح جميع المحركات الـ 10 لطلبات فردية مع جولة إصلاح ذاتي"],
        ),
        "Pro": SubscriptionPlanSpec(
            name="Pro", monthly_price_usd=79.0, engine_power_pct=85, model_name="qwen2.5-coder:32b",
            max_tokens=2560, max_heal_rounds=2, max_parallel_engines=5,
            watermarked_preview=False, interactive_preview=True, hot_reload_preview=True,
            few_shot_enabled=True, export_enabled=True,
            features_ar=["للفرق الصغيرة (حتى 3 مقاعد) مع وضع Build الكامل وتقارير CyberGuard"],
        ),
        "Ultra": SubscriptionPlanSpec(
            name="Ultra", monthly_price_usd=179.0, engine_power_pct=100, model_name="qwen2.5-coder:32b",
            max_tokens=4096, max_heal_rounds=3, max_parallel_engines=10,
            watermarked_preview=False, interactive_preview=True, hot_reload_preview=True,
            few_shot_enabled=True, export_enabled=True,
            features_ar=["للشركات والوكالات (حتى 10 مقاعد) وأولوية GPU فورية ودفعات LoRA خاصة"],
        ),
    },
    "economic_scale": {
        "Base": SubscriptionPlanSpec(
            name="Base", monthly_price_usd=0.0, engine_power_pct=30, model_name="qwen2.5:7b",
            max_tokens=640, max_heal_rounds=0, max_parallel_engines=1,
            watermarked_preview=True, interactive_preview=False, hot_reload_preview=False,
            few_shot_enabled=False, export_enabled=False,
            features_ar=["معاينة سخية بعلامة مائية لتجربة قدرات المحركات بسرعة"],
        ),
        "Plus": SubscriptionPlanSpec(
            name="Plus", monthly_price_usd=9.0, engine_power_pct=50, model_name="qwen2.5:7b",
            max_tokens=1024, max_heal_rounds=1, max_parallel_engines=2,
            watermarked_preview=False, interactive_preview=True, hot_reload_preview=False,
            few_shot_enabled=False, export_enabled=True,
            features_ar=["تصدير الملفات الخفيفة وحصة شهرية محدودة من وضع Build"],
        ),
        "Pro": SubscriptionPlanSpec(
            name="Pro", monthly_price_usd=24.0, engine_power_pct=75, model_name="qwen2.5-coder:32b",
            max_tokens=2048, max_heal_rounds=2, max_parallel_engines=3,
            watermarked_preview=False, interactive_preview=True, hot_reload_preview=True,
            few_shot_enabled=True, export_enabled=True,
            features_ar=["حصة شهرية جيدة من وضع Build مع جولتي إصلاح ذاتي"],
        ),
        "Ultra": SubscriptionPlanSpec(
            name="Ultra", monthly_price_usd=59.0, engine_power_pct=100, model_name="qwen2.5-coder:32b",
            max_tokens=4096, max_heal_rounds=3, max_parallel_engines=10,
            watermarked_preview=False, interactive_preview=True, hot_reload_preview=True,
            few_shot_enabled=True, export_enabled=True,
            features_ar=["استخدام واسع لوضع Build وتشغيل متوازٍ للمحركات العشرة"],
        ),
    },
}


def get_plan_spec(
    plan: PlanName,
    strategy: PricingStrategy = "balanced_growth",
) -> SubscriptionPlanSpec:
    return PRICING_STRATEGIES[strategy][plan]
