# تقرير الاستكشاف والفحص الشامل للبيئة والنظام — Ain Motabaq Discovery Report

**تاريخ التقرير**: 2026-10-16  
**المنصة المستهدفة**: Frappe Framework v16.12.0 / ERPNext v16.9.1  
**الموقع**: `ysmo` (Yemen Standards, Metrology and Quality Control Organization)  
**مسار البنش**: `/home/frappe/frappe-bench`  
**حالة التقرير**: مكتمل — معتمد على فحص مباشر للأدوات وقواعد البيانات ومستودعات الكود.

---

## 1. ملخص تنفيذي (Executive Summary)

تم إجراء فحص دقيق وشامل لبيئة التشغيل المحلية، والتطبيقات المثبتة في Frappe v16، ونموذج البيانات الحالي على موقع `ysmo`، وحالة كود تطبيق الأندرويد المتعلق بـ "عين مطابق" (Ain Motabaq).  
الهدف هو تأسيس تطبيق مخصص متكامل وقوي باسم `ain_motabaq` ليكون البنية الخلفية المعتمدة (Authoritative Backend) ومركز التحكم الإداري (Administrative Control Center) لتطبيق الأندرويد، مع حماية تامة للبيانات الحالية ومنع إنشاء سجلات منتجات وهمية أو اعتمادات غير حقيقية.

---

## 2. مصفوفة الثقة وحالة الاكتشاف (Findings & Confidence Matrix)

| العنصر | الحالة المكتشفة | مستوى الثقة | الدليل والملاحظات |
| :--- | :--- | :--- | :--- |
| **نسخة Frappe** | Frappe v16.12.0 (branch: version-16) | **CONFIRMED** | تم التحقق عبر `bench version` وقراءة إعدادات النظام |
| **نسخة ERPNext** | ERPNext v16.9.1 (branch: version-16) | **CONFIRMED** | تم التحقق عبر أمر فحص التطبيقات المثبتة |
| **موقع التشغيل** | `ysmo` يعمل بقاعدة بيانات MariaDB `_59ce51877c787b60` | **CONFIRMED** | فحص `sites/ysmo/site_config.json` والاتصال الناجح |
| **نسخ احتياطي كامل** | تم بنجاح مع الملفات إلى `sites/ysmo/private/backups/20261016_035024-*` | **CONFIRMED** | تم تنفيذ `bench --site ysmo backup --with-files` بنجاح (قاعدة بيانات 3.7MB وملفات) |
| **التطبيقات المثبتة على ysmo** | 17 تطبيقاً تشمل: `erpnext`, `hrms`, `surhan_scanner`, `farabi_sms_gateway`, `integration_hub`, `secure_vault`, إلخ. | **CONFIRMED** | تم قراءة `frappe.get_installed_apps()` من قاعدة البيانات مباشرة |
| **وجود تطبيق ain_motabaq الحالي** | غير موجود حالياً في مجلد `apps/` | **CONFIRMED** | تم فحص مجلد `apps`، وسيجري إنشاؤه كتطبيق مستقل نظيف |
| **سورس كود الأندرويد (عين مطابق.zip)** | غير موجود في مجلدات النظام الحالية (`/home/frappe` و`/`) | **CONFIRMED (ABSENT)** | تم إجراء بحث شامل عبر `find /`، ولم يُعثر على الملف محلياً |
| **هندسة كود الأندرويد الموصوفة** | تتضمن: `GuardianDatabase.kt`, `GuardianRepository.kt`, `GuardianViewModel.kt`, `FarabiApiService.kt`, `CloudSyncManager.kt`, `SmsService.kt` | **INFERRED / CONTRACT-READY** | سيتم تصميم ومطابقة الـ API والـ Endpoints بما يطابق احتياجات هذا التعاقد تماماً |
| **بوابة الرسائل القصيرة (SMS Gateway)** | تطبيق `farabi_sms_gateway` مثبت ويحتوي DocType `SMS Gateway Settings` وخدمات الـ OTP | **CONFIRMED** | فحص كود التطبيق وقواعد بيانات `farabi_sms_gateway` |
| **سجلات ونماذج المنتجات الحالية** | يوجد `Food Product` (في `integration_hub` وبه سجل تجريبي واحد)، و`Item` (في ERPNext وبه 3 أصناف بدون باركود) | **CONFIRMED** | استعلام مباشر من قاعدة البيانات |
| **سجلات الشكاوى والبلاغات الحالية** | لا يوجد أي DocType باسم Complaint أو Report مخصص للجمهور حالياً | **CONFIRMED** | فحص قائمة الـ DocTypes في النظام |

---

## 3. تفاصيل حالة المستودعات والبيئة (Environment & Repository State)

### أ. التطبيقات المثبتة في موقع `ysmo`:
1. `frappe` (v16.12.0)
2. `erpnext` (v16.9.1)
3. `hrms` (v16.4.3)
4. `builder` (v1.0.0-dev)
5. `insights` (v3.2.0-dev)
6. `frappeapi` (v0.0.1)
7. `frappe_assistant_core` (v2.3.3)
8. `swagger` (v0.0.1)
9. `optima_hr` (v15.0.0)
10. `integration_hub` (v0.0.1)
11. `surhan_scanner` (v0.0.1)
12. `surhan_signature` (v0.0.1)
13. `farabi_sms_gateway` (v1.1.0)
14. `farabi_esign` (v0.0.1)
15. `organization_position_management` (v0.2.0)
16. `snd_tinymce_editor` (v0.0.1)
17. `secure_vault` (v0.0.1)

### ب. إعدادات الموقع (`site_config.json`):
- `developer_mode`: 1 (مفعل، يسمح بإنشاء DocTypes وتطوير التطبيقات بسلاسة).
- `allow_tests`: true.
- `allow_cors`: `*` (مع تهيئة الترويسات المطلوبة لتطبيقات الموبايل).
- اتصالات الـ Scheduler والـ Workers: تعمل بصورة طبيعية (3 workers online).

---

## 4. خريطة ملكية البيانات ومصدر الحقيقة (Data Ownership & Source-of-Truth)

| الكيان (Entity) | مصدر الحقيقة (Authoritative Source) | الآلية والتحكم في تطبيق `ain_motabaq` |
| :--- | :--- | :--- |
| **حسابات مستخدمي الموبايل (Mobile Users)** | Frappe Backend (`ain_motabaq`) | إنشاء `Mobile User Profile` مرتبط بحساب `User` (أو هوية موبايل مركزية) مع رقم هاتف موثق وOTP، وفصل تام عن مستخدمي Desk الإداريين. |
| **بيانات التحقق من المنتجات (Product Conformity)** | Frappe Backend (`ain_motabaq` / YSMO Registry) | مطابقة الباركود مع السجلات الحقيقية الرسمية. إذا لم يوجد السجل يرجع النظام صراحة `NOT_FOUND`، ولا يتم تصنيع أي نتيجة وهمية. |
| **البلاغات (Violation Reports)** | Frappe Backend (`ain_motabaq`) | إنشاء `Ain Motabaq Report` مع رقم مرجعي تسلسلي فريد، تصنيف، صور ومرفقات، وتتبع لحالة البلاغ. |
| **الشكاوى (Consumer Complaints)** | Frappe Backend (`ain_motabaq`) | إنشاء `Ain Motabaq Complaint` مع دورة حياة (New, Under Review, In Progress, Resolved, Rejected)، ردود رسمية، ومرفقات. |
| **المنتجات المفضلة (Saved Products)** | Frappe Backend (`ain_motabaq`) | كيان `Ain Motabaq Saved Product` مرتبط بالمستخدم لضمان بقاء المفضلة بعد حذف أو إعادة تثبيت التطبيق. |
| **الإشعارات (Notifications)** | Frappe Backend (`ain_motabaq`) | كيان `Ain Motabaq Notification` لحفظ وتوزيع التنبيهات الموجهة للمستخدم، مع تتبع حالة القراءة. |
| **تسجيل الأجهزة (Device Registrations)** | Frappe Backend (`ain_motabaq`) | كيان `Ain Motabaq Device` لحفظ FCM push tokens مع حماية التوكن وإمكانية إلغاء التفعيل. |
| **إعدادات ومحتوى الموبايل (Settings & Content)** | Frappe Backend (`ain_motabaq`) | كيان `Ain Motabaq Settings` (Single DocType) لإدارة إصدار التطبيق، وضع الصيانة، شروط الاستخدام، والإعلانات العامة. |
| **سجل التدقيق (Audit Logs)** | Frappe Backend (`ain_motabaq`) | كيان `Ain Motabaq Audit Log` لتوثيق العمليات الحساسة وتغييرات الحالات دون تسجيل أسرار أو كلمات مرور. |

---

## 5. نتائج فحص الأمان والمصادقة (Authentication & Authorization Findings)

1. **الجمهور المستهدف**: مستخدمو تطبيق الأندرويد هم مستهلكون ومواطنون عامّون (Public Mobile Users)، ولا يجب منحهم أي صلاحيات على Desk أو الوصول إلى DocTypes الحساسة.
2. **آلية التوثيق والـ OTP**:
   - توفير مسار تسجيل/دخول آمن عبر رقم الهاتف والـ OTP.
   - التحقق من صلاحية الـ OTP على الخادم (صلاحية قصيرة، استخدام لمرة واحدة، معدل طلب محدود Rate-limited لمنع التخمين).
   - منع استخدام OTP ثابت أو مشفر مسبقاً في الإنتاج.
3. **الجلسات والتوكنات**:
   - إصدار توكن جلسة مشفر وموقّع خاص بتطبيق الموبايل (أو جلسة Frappe محمية) بدون تمرير API Secret أو API Key الخاص بالمسؤولين للـ APK إطلاقاً.
4. **حماية الموارد (Ownership Enforcement)**:
   - كل مستخدم يستعرض فقط بلاغاته وشكاويه ومنتجاته المحفوظة وإشعاراته، ومنع أي ثغرة IDOR عبر فحص ملكية المستند على مستوى السيرفر قبل إرجاع أو تعديل أي بيانات.

---

## 6. المخاطر والعيوب المحددة مسبقاً والحلول الهندسية

1. **خطر السجلات الوهمية**: كان تطبيق الأندرويد في نماذجه السابقة يعتمد على Mock / Fallback في حال عدم توفر السيرفر.
   - **الحل**: جعل السيرفر يرجع استجابة صريحة `NOT_FOUND` أو `VERIFICATION_UNAVAILABLE`، وحظر النماذج الوهمية تماماً.
2. **خطر إعادة التثبيت وفقدان البيانات**: كان حفظ البلاغات والشكاوى محلياً في Room Database دون مزامنة مؤكدة يؤدي لفقد البيانات عند تغيير الهاتف أو مسح التطبيق.
   - **الحل**: المزامنة الإلزامية المركزية عبر السيرفر، وجعل Room مجرد كاش (Cache) وقائمة انتظار للطلبات المعلقة.
3. **عدم وجود سورس كود الأندرويد محلياً**:
   - **الحل التوثيقي والهندسي**: توثيق غياب الملف محلياً بصراحة، وبناء التعاقد البرمجي الكامل للـ REST / Whitelisted APIs بما يطابق أسماء ونماذج `FarabiApiService` والمتطلبات المحددة بدقة متناهية، وتوفير دليل تكامل كامل (Phase 7 Deliverable) لمطوري الأندرويد لتحديث الكود فور توفره.

---

## 7. جاهزية الانتقال للمرحلة التالية (GATE 0 Passed)

- تم الانتهاء من فحص البيئة بالكامل.
- تم أخذ نسخة احتياطية كاملة موثقة للموقع.
- تم تحديد الهيكل الكامل للتطبيق المخصص `ain_motabaq`.
- ننتقل الآن إلى المرحلة الأولى والثانية: إنشاء التطبيق وهندسة المعمارية ونماذج البيانات.
