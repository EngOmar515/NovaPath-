from __future__ import annotations

from typing import List

from app.schemas.admin_models import (
    CyberAlertItem,
    EngineHealthItem,
    GpuTelemetry,
    MonthlyCostBreakdown,
    WatchdogAuditReport,
    WatchdogFinding,
)


class ProjectWatchdogAgent:
    def inspect_project(
        self,
        *,
        project_name: str,
        engines: List[EngineHealthItem],
        gpu: GpuTelemetry,
        cyber_alerts: List[CyberAlertItem],
        monthly_costs: MonthlyCostBreakdown,
    ) -> WatchdogAuditReport:
        findings: List[WatchdogFinding] = []
        idx = 1

        def add_finding(level: str, component: str, title: str, problem_details: str, recommended_action: str) -> None:
            nonlocal idx
            findings.append(
                WatchdogFinding(
                    finding_id=f"wd_{idx:03d}",
                    level=level,  # type: ignore[arg-type]
                    component=component,
                    title=title,
                    problem_details=problem_details,
                    recommended_action=recommended_action,
                )
            )
            idx += 1

        offline = [e for e in engines if not e.online]
        if len(offline) >= 5:
            add_finding(
                "خطير",
                "المحركات العشرة (8011–8020)",
                f"توقف {len(offline)} محركات عن الاستجابة",
                f"المحركات المتوقفة حالياً: {', '.join(e.engine_id for e in offline)}.",
                "تحقق من حالة الخدمات والمنافذ وأعد تشغيل المحركات المتوقفة.",
            )
        elif offline:
            add_finding(
                "انتبه",
                "المحركات العشرة (8011–8020)",
                f"بعض المحركات غير نشطة حالياً ({len(offline)} من 10)",
                f"المحركات غير المتصلة حالياً: {', '.join(e.engine_id for e in offline)}.",
                "شغّل المحركات المطلوبة قبل استقبال طلبات الإنتاج.",
            )
        else:
            add_finding(
                "عادي",
                "المحركات العشرة (8011–8020)",
                "جميع المحركات العشرة تعمل بنجاح",
                "كل المحركات من 8011 حتى 8020 تستجيب ضمن النطاق الطبيعي.",
                "استمر في المراقبة الدورية.",
            )

        if gpu.temperature_c >= 88.0 or gpu.utilization_pct >= 92.0:
            add_finding(
                "خطير",
                f"كرت الشاشة ({gpu.gpu_name})",
                "ضغط مرتفع جداً أو حرارة حرجة على كرت الشاشة",
                f"الاستخدام {gpu.utilization_pct:.1f}% والحرارة {gpu.temperature_c:.1f}°C.",
                "خفّف الطلبات المتزامنة وتأكد من كفاءة التبريد.",
            )
        elif gpu.utilization_pct >= 75.0 or gpu.temperature_c >= 78.0:
            add_finding(
                "انتبه",
                f"كرت الشاشة ({gpu.gpu_name})",
                "اقتراب موارد كرت الشاشة من الحد الأعلى",
                f"الاستخدام {gpu.utilization_pct:.1f}% والحرارة {gpu.temperature_c:.1f}°C.",
                "أبقِ الوضع العادي على الموديل الخفيف وحصر الموديل الكبير بوضع Build.",
            )
        else:
            add_finding(
                "عادي",
                f"كرت الشاشة ({gpu.gpu_name})",
                "أداء كرت الشاشة وحرارته مستقرة",
                f"الاستخدام {gpu.utilization_pct:.1f}% والحرارة {gpu.temperature_c:.1f}°C.",
                "لا يلزم إجراء حالياً.",
            )

        high_alerts = [a for a in cyber_alerts if a.severity in ("critical", "high")]
        if high_alerts:
            add_finding(
                "خطير",
                "الأمن السيبراني (CyberGuard)",
                f"رصد {len(high_alerts)} تنبيه أمني عالي/حرج",
                " | ".join(f"{a.title} ({a.engine_id})" for a in high_alerts),
                "راجع تفاصيل التنبيهات وأغلق الملاحظات الأمنية قبل الإطلاق العام.",
            )
        elif cyber_alerts:
            add_finding(
                "انتبه",
                "الأمن السيبراني (CyberGuard)",
                f"يوجد {len(cyber_alerts)} تنبيه أمني متوسط/منخفض",
                "تم التصدي للملاحظات الأولية عبر طبقات الحماية.",
                "تابع سجل التنبيهات بشكل دوري.",
            )
        else:
            add_finding(
                "عادي",
                "الأمن السيبراني (CyberGuard)",
                "لا توجد تنبيهات أمنية نشطة",
                "جميع طبقات الفحص تعمل دون مخالفات مسجلة.",
                "استمر في المراقبة.",
            )

        if monthly_costs.net_monthly_margin_usd < 0:
            add_finding(
                "انتبه",
                "الاشتراكات والتكلفة الشهرية",
                "التكلفة الشهرية أعلى من إيرادات الاشتراكات الحالية",
                f"التكلفة الشهرية ${monthly_costs.total_monthly_project_cost_usd:.2f} مقابل إيرادات ${monthly_costs.estimated_monthly_revenue_usd:.2f}.",
                "زد عدد مشتركي خطة Build أو راجع تسعير الباقات.",
            )
        else:
            add_finding(
                "عادي",
                "الاشتراكات والتكلفة الشهرية",
                "الاشتراكات تغطي التكلفة الشهرية وتحقق فائضاً",
                f"الإيرادات الشهرية ${monthly_costs.estimated_monthly_revenue_usd:.2f} مقابل تكلفة ${monthly_costs.total_monthly_project_cost_usd:.2f} (صافي الربح: ${monthly_costs.net_monthly_margin_usd:.2f}).",
                "حافظ على كفاءة التشغيل ووجّه فائضاً للتطوير والتدريب اللاحق.",
            )

        return WatchdogAuditReport(
            project_name=project_name,
            total_checks=len(findings),
            normal_count=sum(1 for f in findings if f.level == "عادي"),
            warning_count=sum(1 for f in findings if f.level == "انتبه"),
            critical_count=sum(1 for f in findings if f.level == "خطير"),
            findings=findings,
        )
