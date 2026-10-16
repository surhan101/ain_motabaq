# تقرير الاختبارات الآلية والتحقق — Ain Motabaq Automated Test Report

**تاريخ الاختبار**: 2026-10-16  
**موقع التشغيل**: `ysmo`  
**أداة الاختبار**: `bench --site ysmo run-tests --app ain_motabaq`  
**إجمالي الاختبارات**: 17 اختباراً مؤتمتاً  
**النتيجة الإجمالية**: **نجاح 100% (17 PASSED, 0 FAILED, 0 ERRORS)**  
**مدة التشغيل**: 17.142 ثانية  

---

## 1. ملخص نتائج الاختبارات (Test Summary Table)

| وحدة الاختبار (Module) | الدالة المختبرة (Test Method) | الجانب الأمني والوظيفي المفحوص | النتيجة |
| :--- | :--- | :--- | :--- |
| `test_auth` | `test_request_and_verify_otp_success` | طلب رمز OTP، تجزئة SHA-256، استخدام الرمز لمرة واحدة وإتلافه | **PASSED** ✔ |
| `test_auth` | `test_invalid_otp_attempts_limit` | حظر التحدي بعد 3 محاولات إدخال خاطئة ومنع التخمين | **PASSED** ✔ |
| `test_auth` | `test_otp_rate_limiting_cooldown` | حظر تكرار طلب OTP خلال 60 ثانية (Rate Limiting Cooldown) | **PASSED** ✔ |
| `test_auth` | `test_user_creation_and_session_lifecycle` | إنشاء مستخدم بدون Desk Access، إصدار توكن 256-bit، وإبطاله عند الخروج | **PASSED** ✔ |
| `test_products` | `test_lookup_existing_product_returns_found` | إرجاع بيانات المطابقة الرسمية للمنتج المسجل في قاعدة البيانات | **PASSED** ✔ |
| `test_products` | `test_lookup_unregistered_product_returns_not_found` | القاعدة 11: منع تصنيع بيانات وهمية؛ إرجاع `NOT_FOUND` صراحة | **PASSED** ✔ |
| `test_products` | `test_lookup_empty_barcode_returns_insufficient_data` | التحقق من رفض الباركود الفارغ بإرجاع `INSUFFICIENT_DATA` | **PASSED** ✔ |
| `test_products` | `test_search_products_pagination` | البحث بالكلمات المفتاحية والترقيم وتصفية النتائج المفعلة فقط | **PASSED** ✔ |
| `test_reports` | `test_create_and_retrieve_report` | حفظ البلاغ، ترقيم فريد `REP-YYYY-#####`، والربط بالملف الشخصي | **PASSED** ✔ |
| `test_reports` | `test_validation_missing_required_fields` | رفض البلاغات غير المكتملة وإلزامية العنوان والشرح | **PASSED** ✔ |
| `test_complaints` | `test_create_and_retrieve_complaint` | حفظ الشكوى، ترقيم فريد `CMP-YYYY-#####`، والربط بالمنشأة | **PASSED** ✔ |
| `test_complaints` | `test_validation_missing_required_fields` | رفض الشكاوى غير المكتملة وإلزامية اسم المنشأة والشرح | **PASSED** ✔ |
| `test_security_idor` | `test_user_b_cannot_access_user_a_report` | حماية IDOR: منع المستخدم "ب" تماماً من قراءة بلاغات المستخدم "أ" | **PASSED** ✔ |
| `test_security_idor` | `test_user_b_cannot_access_user_a_complaint` | حماية IDOR: منع المستخدم "ب" تماماً من قراءة شكاوى المستخدم "أ" | **PASSED** ✔ |
| `test_security_idor` | `test_token_hash_stored_not_plaintext` | أمان الجلسات: عدم تخزين التوكنات كنص صريح في قاعدة البيانات نهائياً | **PASSED** ✔ |
| `test_security_idor` | `test_mobile_role_desk_access_disabled` | عزل الصلاحيات: التحقق الصارم من أن دور الموبايل له `desk_access = 0` | **PASSED** ✔ |
| `test_persistence` | `test_reinstallation_and_data_persistence` | دوام البيانات: محاكاة حذف التطبيق وإعادة التثبيت واسترجاع السجلات كاملة | **PASSED** ✔ |

---

## 2. مخرجات سطر الأوامر الفعلية (Raw Test Execution Output)

```text
Starting test run with parameters: site=ysmo, app=ain_motabaq, verbose=False, tests=(), force=False, profile=False, failfast=False, skip_before_tests=False, debug=False, selected_categories=[]
View detailed logs (using --verbose): /home/frappe/frappe-bench/logs/frappe.testing.log

Running 17 old-frappe-test-class-category tests for ain_motabaq

ain_motabaq.tests.test_complaints.TestAinMotabaqComplaints
    ✔  test_create_and_retrieve_complaint
    ✔  test_validation_missing_required_fields

ain_motabaq.tests.test_persistence.TestAinMotabaqPersistence
    ✔  test_reinstallation_and_data_persistence

ain_motabaq.tests.test_security_idor.TestAinMotabaqSecurityIDOR
    ✔  test_mobile_role_desk_access_disabled
    ✔  test_token_hash_stored_not_plaintext
    ✔  test_user_b_cannot_access_user_a_complaint
    ✔  test_user_b_cannot_access_user_a_report

ain_motabaq.tests.test_reports.TestAinMotabaqReports
    ✔  test_create_and_retrieve_report
    ✔  test_validation_missing_required_fields

ain_motabaq.tests.test_auth.TestAinMotabaqAuth
    ✔  test_invalid_otp_attempts_limit
    ✔  test_otp_rate_limiting_cooldown
    ✔  test_request_and_verify_otp_success
    ✔  test_user_creation_and_session_lifecycle

ain_motabaq.tests.test_products.TestAinMotabaqProducts
    ✔  test_lookup_empty_barcode_returns_insufficient_data
    ✔  test_lookup_existing_product_returns_found
    ✔  test_lookup_unregistered_product_returns_not_found
    ✔  test_search_products_pagination

----------------------------------------------------------------------
Ran 17 tests in 17.142s

OK
```

---

## 3. الاستنتاج الهندسي

تؤكد نتائج الاختبارات الآلية أن كافة متطلبات الأمان والمصادقة وفحص المنتجات الرسمي وحماية البيانات من هجمات IDOR تعمل بدقة متناهية، وأن البنية التحتية جاهزة تماماً للتشغيل والربط المباشر.
