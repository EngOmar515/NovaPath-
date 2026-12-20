# NovaPath Complete Platform Bundle (`novapath-platform-bundle-v3`)

حزمة متكاملة ومحدّثة لمنصة **NovaPath** تعمل بالاعتماد الكلي على نماذج محلية مفتوحة المصدر (`Open-Weights`) دون أي اعتماد على خدمات خارجية مغلقة، وتضم:

1. **نظام الصلاحيات والحوكمة (`app/auth/rbac_guard.py`):** قصر صلاحيات الأدمن الأعلى (`super_admin`) على البريد المعتمد `omarrabbaa515@gmail.com` مع التحقق من الرموز ورفض غير المصرح لهم برمز `403`.
2. **المراقبة والبيانات التشغيلية (`app/telemetry/platform_telemetry.py`):** متابعة حالة المحركات العشرة (`8011–8020`)، وضغط كرت الشاشة (`GPU`)، وتنبيهات الأمن السيبراني (`CyberGuard`)، وحجم الطلب على المشاريع، وحساب التكاليف الشهرية والهوامش، وتصدير بيانات `JSONL`.
3. **وكيل مراقبة المشروع (`app/agents/project_watchdog.py`):** فحص شامل يصنّف الملاحظات إلى (`عادي` / `انتبه` / `خطير`) مع تفاصيل كل مشكلة والإجراء المناسب.
4. **نظام الباقات الأربع واستراتيجيات التسعير (`billing/subscription_plans.py`):** باقات `Base`، `Plus`، `Pro`، `Ultra` مع نسبة قوة المحركات الفعلية (`25%` / `50%` / `80%` / `100%`) و3 نماذج تسعير جاهزة (`balanced_growth`، `enterprise_teams`، `economic_scale`).
5. **خوارزميات التعلّم المستمر والتدريب المنضبط (`learning/`):**
   - الخوارزمية 1 (`conversation_capture.py` + `conversation_capture_batch2.py`): تسجيل وتصفية التفاعلات، إخفاء البيانات الحساسة (`PII` والأسرار)، وحساب جاهزية دفعات التدريب.
   - الخوارزمية 2 (`correction_and_quality.py` + `correction_and_quality_batch2.py`): الاستفادة من تعديلات العملاء المعتمدة، تقييم جودة التفاعل، وربطها بخط التسجيل.
   - الخوارزمية 3 (`lora_scheduler_and_gate.py` + `lora_scheduler_and_gate_batch2.py`): جدولة جلسات `LoRA / QLoRA`، بوابة الاعتماد قبل النشر، سجل الإصدارات، والتراجع الفوري (`Rollback`).
   - الخوارزمية 4 (`successful_blueprint_retriever.py` + `successful_blueprint_retriever_batch2.py`): استرجاع المخططات الناجحة المشابهة (`Few-Shot`) قبل التوليد وتنسيق الدورة الكاملة عبر `UnifiedLearningCoordinator`.
   - الخوارزمية 5 (`router_learning_integration.py` + `router_learning_integration_batch2.py`): ربط حلقة التعلّم بمسار التوليد في `Master Router` وتوليد ملخّص الحالة للأدمن الرئيسي.
6. **توجيه النماذج المحلية حسب الوضع والباقة (`routing/`):**
   - الخوارزمية 6 (`model_tier_router.py` + `model_tier_router_batch2.py`): توجيه الوضع العادي والباقات الأربع إلى النموذج الخفيف أو الثقيل مع حلقة إصلاح ذاتي منضبطة.
7. **خوارزمية العرض الحي للمشاريع أثناء البناء (`preview/`):**
   - الخوارزمية 7 (`live_preview_core.py` + `sandbox_renderer.py` + `live_build_orchestrator.py` + `live_preview_api.py`): جلسات معاينة معزولة برمز مؤقت، بث `SSE` تدريجي لمراحل البناء والإصلاح الذاتي، تعقيم أمني فوري ضد `XSS` مع `iframe sandbox` و`CSP`، علامة مائية تلقائية لباقة `Base`، ومُصرّفات سريعة (`SVG`، شرائح، واجهات `Flutter`).

## تشغيل الاختبارات الذاتية الشاملة
```bash
python run_all_checks.py
```
