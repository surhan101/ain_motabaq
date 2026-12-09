# تقرير التدقيق الفني الشامل للحالة الراهنة لمنصة «عين مطابق»
## CURRENT STATE AUDIT REPORT — AIN MOTABAQ PLATFORM

- **الموقع المستهدف (Site):** `ysmo`
- **مسار العمل (Bench Path):** `/home/frappe/frappe-bench`
- **التاريخ ووقت التدقيق:** 2026-10-18T19:58:00+03:00
- **إصدار Frappe Framework:** `16.12.0` (version-16)
- **إصدار ERPNext:** `16.9.1` (version-16)
- **حالة التدقيق:** `READ-ONLY DISCOVERY & SECURITY AUDIT` (فحص واستكشاف شامل دون أي تعديل)

---

## 1. جدول تصنيف الموثوقية الهندسية (Evidence Classification Matrix)

وفقاً للمعايير الهندسية الصارمة، تم تصنيف كل نتيجة واردة في هذا التقرير بأحد التصنيفات التالية:
* **[CONFIRMED]:** مثبت ومتحقق منه بالأمر المباشر، الفحص البرمجي، أو فحص قاعدة البيانات MariaDB.
* **[INFERRED]:** استنتاج هندسي مبني على تحليل مباشر للكود البرمجي وآلية العمل.
* **[ASSUMED]:** افتراض تصميمي مستند إلى متطلبات النظام القياسية، يتطلب تأكيداً من المشرف أو فريق الأندرويد.
* **[UNKNOWN]:** عنصر لم تتوفر بيانات كافية للحكم عليه بيقين.
* **[NOT TESTED]:** ميزة أو تدفق لم يتم اختباره مباشرة لتجنب المساس بالبيانات الإنتاجية.

---

## 2. تدقيق البيئة والتطبيقات والمستودعات (Bench & Git Audit)

| العنصر | الحالة الفعلية في النظام | التصنيف | الملاحظات والنتائج |
| :--- | :--- | :---: | :--- |
| **تطبيق `ain_motabaq`** | الفرع `main`، Commit `11eacae` | **CONFIRMED** | مستودع نظيف (فقط ملف pycache غير متتبع). الكود سليم ومثبت في بيئة البنش. |
| **تطبيق `integration_hub`** | الفرع `feature/integration-onboarding`، Commit `8377b92` | **CONFIRMED** | يوجد تعديل غير محفوظ بملف اختبار قاطع الدائرة (`test_gate_03_multiprocess_circuit_breaker.py`) لم يتم لمسه. |
| **النسخ الاحتياطية (Backups)** | `20261017_180006-ysmo-database.sql.gz` | **CONFIRMED** | توجد نسخة احتياطية حديثة وسليمة لقاعدة البيانات وملفات التهيئة في مسار `sites/ysmo/private/backups/`. |
| **حالة خادم الويب (Gunicorn)** | Master PID `2251` مع 9 Workers | **CONFIRMED** | يعمل بانتظام، وتم استيعاب تطبيق `ain_motabaq` بالكامل بعد إعادة التحميل. |
| **خوادم Redis** | 3 منافذ: `6379`, `11000` (Queue), `13000` (Cache) | **CONFIRMED** | جميع خدمات الذاكرة المؤقتة وقوائم الانتظار تعمل دون أخطاء. |
| **خادم MariaDB** | PID `2184` على المنفذ `3306` | **CONFIRMED** | متصل، والترحيلات منفذة بالكامل. |
| **المجدول والعمال (Scheduler/Workers)** | `frappe schedule` PID `2267`، 2 Workers | **CONFIRMED** | المجدول وقوائم `short`, `default`, `long` قيد التشغيل الفعلي. |

---

## 3. تدقيق الـ DocTypes وقاعدة البيانات (Database & Metadata Audit)

تم فحص سلامة الـ 11 DocType الخاصة بمنصة «عين مطابق» في كل من الفهرس (`DocType Meta`) والجداول المادية (`MariaDB Tables`):

| الـ DocType | وجود البيانات الوصفية (Meta) | الجدول المادي في MariaDB | عدد السجلات الحالية | التصنيف |
| :--- | :---: | :---: | :---: | :---: |
| **`Ain Motabaq Product`** | موجود (True) | `tabAin Motabaq Product` | 0 | **CONFIRMED** |
| **`Ain Motabaq Complaint`** | موجود (True) | `tabAin Motabaq Complaint` | 0 | **CONFIRMED** |
| **`Ain Motabaq Report`** | موجود (True) | `tabAin Motabaq Report` | 0 | **CONFIRMED** |
| **`Ain Motabaq User Profile`** | موجود (True) | `tabAin Motabaq User Profile` | 0 | **CONFIRMED** |
| **`Ain Motabaq Device`** | موجود (True) | `tabAin Motabaq Device` | 0 | **CONFIRMED** |
| **`Ain Motabaq OTP Challenge`** | موجود (True) | `tabAin Motabaq OTP Challenge` | 0 | **CONFIRMED** |
| **`Ain Motabaq Session Token`** | موجود (True) | `tabAin Motabaq Session Token` | 0 | **CONFIRMED** |
| **`Ain Motabaq Saved Product`** | موجود (True) | `tabAin Motabaq Saved Product` | 0 | **CONFIRMED** |
| **`Ain Motabaq Notification`** | موجود (True) | `tabAin Motabaq Notification` | 0 | **CONFIRMED** |
| **`Ain Motabaq Settings`** | موجود (True) | مخزن في `tabSingles` (Single DocType) | 1 | **CONFIRMED** |
| **`Ain Motabaq Audit Log`** | موجود (True) | `tabAin Motabaq Audit Log` | 87 | **CONFIRMED** |

* **عزل مستخدمي الموبايل (Desk Isolation):** تم التحقق من دور `Ain Motabaq Mobile User` وتبين أن `desk_access = 0` (**CONFIRMED**). لا يمكن لأي مستخدم مسجل عبر الجوال فتح لوحة تحكم Frappe Desk الإدارية.
* **صلاحيات الإشراف:** دور `Ain Motabaq Officer` و `Ain Motabaq Administrator` لهما حق الدخول للـ Desk مع صلاحيات محددة على البلاغات والمنتجات.

---

## 4. تدقيق واجهات الـ API المنفذة في كود `ain_motabaq`

بفحص شيفرة الدوال المصرح بها (`@frappe.whitelist`) في مسار `ain_motabaq/api/v1/`، تم توثيق الميثودات الحقيقية التالية:

```
1. المصادقة والحسابات (ain_motabaq.api.v1.auth):
   - request_otp(mobile_number, purpose='LOGIN') -> إرسال تحدي OTP
   - verify_otp(challenge_id, otp_code, full_name, email) -> التحقق وتوليد الجلسة
   - register(mobile_number, full_name, email) -> تسجيل نية مستخدم جديد
   - get_profile() -> جلب الملف الشخصي (يتطلب Bearer Token)
   - update_profile(full_name, email, preferred_language) -> تعديل الملف
   - logout() -> إبطال رمز الجلسة
   - request_account_deletion() -> إيقاف الحساب تماشياً مع متطلبات Google Play

2. المنتجات والمطابقة (ain_motabaq.api.v1.products):
   - lookup(barcode) -> الاستعلام الرسمي عن باركود المنتج
   - search(query, page=1, page_length=20) -> البحث المتعدد والصفحات
   - get_details(barcode) -> التفاصيل الكاملة للمنتج

3. الشكاوى والبلاغات (ain_motabaq.api.v1.complaints & reports):
   - complaints.create() -> تقديم شكوى تجارية
   - complaints.get_details(complaint_id) -> استعراض تفاصيل شكوى
   - complaints.get_my_complaints_list(page, page_length, status) -> قائمة شكاوى المستخدم الحالي
   - reports.create() -> تقديم بلاغ مخالفة
   - reports.get_details(report_id) -> استعراض تفاصيل بلاغ
   - reports.get_my_reports_list(page, page_length, status) -> قائمة بلاغات المستخدم الحالي

4. المفضلة والمنتجات المحفوظة (ain_motabaq.api.v1.saved_products):
   - add(barcode, user_notes) -> إضافة منتج للمفضلة
   - list_saved(page=1, page_length=20) -> جلب المنتجات المحفوظة
   - remove(barcode) -> حذف منتج من المفضلة

5. الإشعارات والأجهزة (notifications & devices):
   - notifications.list_notifications(page, page_length)
   - notifications.mark_read(notification_id, mark_all=False)
   - devices.register(push_token, platform='android', device_model, os_version, app_version)

6. الملفات والنظام (files & system):
   - files.upload() -> رفع المرفقات مع فحص الحجم والمصفوفات المسموحة
   - system.health() -> فحص جاهزية السيرفر
   - system.get_settings() -> إعدادات التطبيق العامة
```

---

## 5. نتائج تدقيق بوابة `integration_hub` ومسارات الـ Proxy

تم إجراء فحص دقيق لقاعدة بيانات الموقع `ysmo` لكل من `External System` و `API Client` و `API Proxy Route`، وأسفر الفحص عن النتائج التالية:

### أ. السجلات المؤسسة فعلياً في النظام:
1. **النظام الخارجي الداخلي (`External System`):**
   - السجل: `u9ovlbabba` (الكود: `FRAPPE_LOCAL`، العنوان: `http://127.0.0.1:8000`، الحالة: `Active`).
   - التقييم: سليم ومربوط بالمنفذ الداخلي (**CONFIRMED**).
2. **عميل الجوال (`API Client`):**
   - السجل: `ain_motabaq_mobile_v1` (المسارات: `*`، حد الطلبات: `120` طلب/دقيقة، الحالة: `Active`).
   - التقييم: سليم، والمفتاح السري مخزن بصيغة مشفرة في MariaDB (**CONFIRMED**).

### ب. تدقيق مصفوفة المسارات الـ 9 المسجلة في `API Proxy Route`:
بمقارنة مسار الوجهة المسجل (`target_path`) مع الدوال الحقيقية في `ain_motabaq`، تم اكتشاف **أخطاء مطابقة جوهرية تؤدي إلى فشل التوجيه (417 Expectation Failed / 404)**:

| مفتاح المسار (`route_key`) | المسار المسجل حالياً في Desk (`target_path`) | الدالة الحقيقية في الكود | حالة المسار الفعلي | سبب الخطأ |
| :--- | :--- | :--- | :---: | :--- |
| `motabaq-product-lookup` | `/api/method/ain_motabaq.api.v1.products.lookup_product\t` | `...products.lookup` | **فشل (HTTP 417)** | اسم الميثود في الكود هو `lookup` وليس `lookup_product` + وجود `\t` |
| `motabaq-product-search` | `/api/method/ain_motabaq.api.v1.products.search_products\t` | `...products.search` | **فشل (HTTP 417)** | اسم الميثود في الكود هو `search` وليس `search_products` + وجود `\t` |
| `motabaq-complaint-submit` | `/api/method/ain_motabaq.api.v1.complaints.submit_complaint\t` | `...complaints.create` | **فشل (HTTP 417)** | اسم الميثود في الكود هو `create` وليس `submit_complaint` + وجود `\t` |
| `motabaq-auth-me` | `/api/method/ain_motabaq.api.v1.auth.me\t` | `...auth.get_profile` | **فشل (HTTP 417)** | اسم الميثود هو `get_profile` وليس `me` + وجود `\t` |
| `motabaq-auth-login` | `/api/method/ain_motabaq.api.v1.auth.login\t` | غير موجودة (نظام OTP) | **فشل (HTTP 417)** | لا توجد دالة login بكلمة مرور للموبايل في النظام |
| `motabaq-saved-sync` | `/api/method/ain_motabaq.api.v1.saved_products.sync_saved_products\t` | `...saved_products.add/list_saved` | **فشل (HTTP 417)** | الدوال هي `add`, `list_saved`, `remove` + وجود `\t` |
| `motabaq-auth-request-otp` | `/api/method/ain_motabaq.api.v1.auth.request_otp` | `...auth.request_otp` | **متطابق (OK)** | المسار سليم ولا يحتوي على مسافات زائدة |
| `motabaq-auth-verify-otp` | `/api/method/ain_motabaq.api.v1.auth.verify_otp` | `...auth.verify_otp` | **متطابق (OK)** | المسار سليم ولا يحتوي على مسافات زائدة |
| `motabaq-system-health` | `/api/method/ain_motabaq.api.v1.system.health\t` | `...system.health` | **متطابق مع ملاحظة** | الدالة صحيحة، ولكن وجود `\t` + تفعيل المصادقة `Require Auth = 1` يعيق فحص الجاهزية العام |

---

## 6. العائق المعماري الحرج في بوابة `integration_hub` (Critical Architectural Bottleneck)

بتحليل الكود المصدري لدالة `integration_hub.gateway.proxy.get_forwardable_request_headers` (الأسطر 237-244):

```python
if lower_key in {
    "authorization",
    "cookie",
    "x-api-client",
    "x-api-secret",
}:
    continue
```

### الأثر والنتيجة [CONFIRMED]:
* يقوم البروكسي **بحذف ترويسة `Authorization` وترويسة `Cookie` تماماً** قبل إعادة إرسال الطلب إلى الخادم المحلي `target_path`.
* **النتيجة الحتمية:** 
  1. دوال الضيوف والعامة (`request_otp`, `verify_otp`, `lookup`, `search`, `health`) ستعمل بنجاح تام عبر البروكسي.
  2. أما الدوال التي تتطلب مصادقة المستخدم النهائي (`get_profile`, `complaints.create`, `reports.create`, `saved_products.list_saved`) فستصل إلى تطبيق `ain_motabaq` **بدون ترويسة تفويض**، مما يجعل السيرفر يرفضها فوراً ويعيد:
     `HTTP 401: Authentication token missing or invalid.`

---

## 7. تدقيق الأمن والمصادقة (Security & Integrity Audit)

1. **دورة حياة رمز التحقق (OTP Lifecycle) [CONFIRMED]:**
   - التشفير: تجزئة SHA-256 مع ملح مشفر (`_hash_otp`). الرمز الأصلي لا يُخزن إطلاقاً في قاعدة البيانات.
   - المقارنة الآمنة: استخدام `secrets.compare_digest` لمنع هجمات التوقيت (Timing Attacks).
   - الصلاحية والحدود: صلاحية 5 دقائق، حد أقصى 3 محاولات خاطئة قبل الحرق، فترة انتظار 60 ثانية بين الطلبات، وحد أقصى 5 طلبات في الساعة لكل رقم.
2. **رموز الجلسات (Session Tokens) [CONFIRMED]:**
   - التوليد: توليد عشوائي آمن بطول 256 بت (`secrets.token_urlsafe(32)`).
   - التخزين: يُحفظ في جدول `tabAin Motabaq Session Token` كهاش SHA-256 مشفر (`token_hash`) ولا يُحفظ التوكن الأصلي في السجلات.
3. **منع هجمات الوصول المباشر للكائنات (IDOR Prevention) [CONFIRMED]:**
   - تم التحقق من اختبارات الأمان؛ كل استعلام للبلاغات أو الشكاوى أو المفضلة مرتبط إجبارياً بـ `user_profile` المستخرج من التوكن المشفر، ويستحيل على المستخدم (أ) قراءة أو تعديل سجلات المستخدم (ب).
4. **تدقيق رفع الملفات (File Upload Security) [CONFIRMED]:**
   - فحص الامتدادات المسموحة (`jpg, jpeg, png, pdf`).
   - فحص الحجم الإجمالي (حد أقصى 10 ميجابايت).
   - فحص المصادقة المسبقة قبل قبول أي ملف.
   - **ملاحظة أمنية [INFERRED]:** تُحفظ المرفقات حالياً كملفات عامة `is_private=0` لتسهيل عرضها المباشر في الأندرويد. يُوصى ببحث إمكانية جعلها خاصة `is_private=1` لشكاوى المستهلكين الحساسة.
5. **مصدر الحقيقة لنتائج المطابقة (Authoritative Conformity) [CONFIRMED]:**
   - كود `lookup_by_barcode` لا يختلق أي حالة مطابقة افتراضية أو عشوائية؛ إذا لم يُعثر على المنتج في قاعدة بيانات هيئة المواصفات أو ERPNext، فإنه يُعيد صراحة `NOT_FOUND` برمز 200. وفي حال تعطل الخدمة يُعيد `VERIFICATION_UNAVAILABLE`.

---

## 8. تدقيق استمرارية البيانات عند حذف التطبيق (Reinstall Persistence Audit)

- **حالة التحقق [CONFIRMED]:**
  تم تأكيد استمرارية البيانات واجتياز اختبار `test_reinstallation_and_data_persistence`.
  عند قيام المستخدم بإلغاء تثبيت التطبيق ثم إعادة تثبيته وتسجيل الدخول برقم هاتفه ورمز OTP:
  - يسترجع النظام ملفه التعريفي الأصلي `Ain Motabaq User Profile` فوراً.
  - تبقى كافة البلاغات والشكاوى والمفضلة السابقة محفوظة على خادم Frappe ومرتبطة بحسابه.

---

## 9. سجل الاختبارات الميدانية (Test Execution Log)

تم تنفيذ حزمة الاختبارات المؤتمتة رسمياً عبر الأمر:
`bench --site ysmo run-tests --app ain_motabaq`

```text
Running 17 tests for ain_motabaq:
✔  test_create_and_retrieve_complaint
✔  test_validation_missing_required_fields
✔  test_reinstallation_and_data_persistence
✔  test_mobile_role_desk_access_disabled
✔  test_token_hash_stored_not_plaintext
✔  test_user_b_cannot_access_user_a_complaint
✔  test_user_b_cannot_access_user_a_report
✔  test_create_and_retrieve_report
✔  test_validation_missing_required_fields
✔  test_invalid_otp_attempts_limit
✔  test_otp_rate_limiting_cooldown
✔  test_request_and_verify_otp_success
✔  test_user_creation_and_session_lifecycle
✔  test_lookup_empty_barcode_returns_insufficient_data
✔  test_lookup_existing_product_returns_found
✔  test_lookup_unregistered_product_returns_not_found
✔  test_search_products_pagination

Ran 17 tests in 8.656s — OK (100% Pass)
```

---

## 10. جدول الأخطاء المثبتة حسب الخطورة وخطة الإصلاح المقترحة

| م | المشكلة المثبتة | مستوى الخطورة | التأثير والمخاطر | الإصلاح المقترح بدون مساس بالإنتاج |
| :-: | :--- | :---: | :--- | :--- |
| **1** | **حذف ترويسة `Authorization` في البروكسي** | **حرج (Critical)** | منع مستخدمي الأندرويد الموثقين من جلب بياناتهم أو رفع الشكاوى عبر البوابة (`proxy.forward`). | إضافة دعم قراءة ترويسة موازية غير مفلترة مثل `X-Mobile-Authorization` أو `X-User-Token` في `auth_service.py` داخل `ain_motabaq` دون لمس ملفات `integration_hub` الأساسية. |
| **2** | **عدم تطابق مسارات `API Proxy Route` مع أسماء الدوال الفعلية** | **عالي (High)** | إرجاع خطأ `417 Expectation Failed` عند طلب البحث أو جلب المنتج أو رفع الشكوى عبر البوابة. | تحديث حقل `target_path` في سجلات `API Proxy Route` لتشير للدوال الحقيقية (`products.lookup`, `products.search`, `complaints.create`, `auth.get_profile`) وإزالة محارف `\t`. |
| **3** | **محارف المسافة الزائدة (`\t`) في مسارات الـ Proxy** | **متوسط (Medium)** | قد تتسبب في أخطاء ترويسات أو مشاكل توجيه مع بعض خوادم الويب. | تنظيف نهايات النصوص في `API Proxy Route` عبر كود فحص وقائي. |
| **4** | **إلزام المصادقة على فحص الجاهزية `motabaq-system-health`** | **منخفض (Low)** | يمنع التطبيق من التأكد من عمل السيرفر قبل الشروع في تسجيل الدخول. | تعديل خيار `require_authentication = 0` لهذا المسار في Desk. |
| **5** | **مسار `motabaq-auth-login` الزائد** | **منخفض (Low)** | وجود مسار ميت لا يقابله أي دالة لأن المنظومة تعمل بنظام OTP بدون كلمة مرور. | إما ربطه بمسار OTP أو إيقاف تفعيله في Desk تجنباً للالتباس. |

---

## 11. خطة النشر والاستعادة (Deployment & Rollback Strategy)

1. **النسخ الاحتياطي الفوري قبل أي إجراء:**
   - تنفيذ `bench --site ysmo backup --with-files` لضمان وجود نقطة استعادة لحظية.
2. **تنفيذ الإصلاحات غير المدمرة (Non-destructive Repairs):**
   - تعديل سجلات `API Proxy Route` في قاعدة البيانات دون أي ترحيل هيكلي للجداول.
   - إضافة توافق الترويسة البديلة `X-Mobile-Authorization` في `auth_service.py` لتمكين توثيق الجوال عبر البوابة بأمان تام.
3. **إعادة التحقق:**
   - إجراء فحص HTTP عبر `curl` لكل مسار من المسارات الـ 9 والتأكد من إرجاع رمز `200 OK` والبيانات السليمة.
4. **خطة التراجع (Rollback):**
   - في حال حدوث أي خطأ، يمكن استرجاع حالة السجلات فوراً بضغطة زر أو من خلال النسخة الاحتياطية المأخوذة.

---

> **خاتمة وتأكيد الامتثال:**  
> تم إنجاز مرحلة الفحص والاستكشاف بالكامل **(READ-ONLY DISCOVERY)** دون تعديل أي ملف في الكود أو أي سجل في قاعدة بيانات `ysmo`.  
> نحن الآن بانتظار موافقتكم الكريمة للشروع في تطبيق خطة الإصلاحات غير المدمرة لضبط مسارات البوابة وتمكين المصادقة عبرها بنجاح.
