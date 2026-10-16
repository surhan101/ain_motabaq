# وثيقة المعمارية الفنية والتصميم — Ain Motabaq Architecture Document

**المشروع**: Ain Motabaq Mobile Platform (`ain_motabaq`)  
**المنصة**: Frappe Framework v16 / ERPNext v16  
**الموقع**: `ysmo`  
**التاريخ**: 2026-10-16  
**المعمارية المعتمدة**: Gate 2 Approved Architecture  

---

## 1. الرؤية الهندسية ومبادئ التصميم

تم تصميم تطبيق `ain_motabaq` ليكون البنية الخلفية المركزية المعتمدة (Authoritative Backend) ومركز التحكم الإداري (Administrative Control Center) لتطبيق الأندرويد "عين مطابق" لهيئة المواصفات والمقاييس وضبط الجودة (YSMO).

### المبادئ الصارمة:
1. **العميل غير موثوق (Zero Trust Client)**: لا يتم الوثوق بأي مدخلات قادمة من تطبيق الهاتف دون فحص أمني وتدقيق لصلاحيات الملكية (Ownership Verification) على مستوى الخادم.
2. **منع السجلات والنتائج الوهمية (Zero Fake Data)**:
   - المنتجات غير الموجودة ترجع صراحة حالة `NOT_FOUND`.
   - في حال تعطل خدمة الربط أو انقطاع الاتصال يرجع الخادم `VERIFICATION_UNAVAILABLE`.
   - يمنع منعاً باتاً توليد حالات مطابقة وهمية من أرقام الباركود أو حفظ استجابات مضللة.
3. **دوام الحسابات والبيانات بعد إعادة التثبيت (Persistent Identity & Data)**:
   - السيرفر هو مصدر الحقيقة الدائم لكافة البلاغات والشكاوى والمنتجات المحفوظة وحالة الحساب.
   - عند حذف التطبيق من الهاتف وإعادة تثبيته، يستعيد المستخدم كافة سجلاته السابقة بمجرد تسجيل الدخول.
4. **حماية أسرار النظام وصلاحيات Desk**:
   - لا يتم منح مستخدم الموبايل أي دور إداري في Desk.
   - دور مستخدم الهاتف محدد بـ `Ain Motabaq Mobile User` بدون صلاحية الدخول لواجهة النظام الإدارية (`desk_access: 0`).
   - لا يتم إرسال أي API Secret أو مفاتيح خادم إلى تطبيق الأندرويد.

---

## 2. الهيكل البرمجي للتطبيق (`ain_motabaq`)

```text
apps/ain_motabaq/
├── pyproject.toml
├── README.md
├── license.txt
├── docs/
│   └── ain_motabaq/
└── ain_motabaq/
    ├── __init__.py
    ├── hooks.py
    ├── modules.txt
    ├── patches.txt
    ├── api/
    │   ├── __init__.py
    │   ├── v1/
    │   │   ├── __init__.py
    │   │   ├── auth.py          # تسجيل، OTP، دخول، جلسات، استرجاع وحذف حساب
    │   │   ├── products.py      # فحص الباركود، التفاصيل، البحث الحقيقي
    │   │   ├── reports.py       # إنشاء واستعراض وتتبع البلاغات والمرفقات
    │   │   ├── complaints.py    # إنشاء واستعراض وتتبع الشكاوى والردود
    │   │   ├── saved_products.py# المنتجات المفضلة والمحفوظة
    │   │   ├── notifications.py # قراءة وتحديث حالة إشعارات المستخدم
    │   │   ├── devices.py       # تسجيل رموز أجهزة الموبايل (FCM)
    │   │   ├── files.py         # رفع الملفات والمرفقات بأمان
    │   │   └── system.py        # الإعدادات العامة، الصيانة، والإصدار
    ├── services/
    │   ├── __init__.py
    │   ├── auth_service.py      # إدارة جلسات الموبايل وتشفير التوكن
    │   ├── otp_service.py       # توليد وفحص الـ OTP ومعدل الطلب
    │   ├── product_service.py   # محرك مطابقة المنتجات والباركود الرسمي
    │   ├── report_service.py    # إدارة دورة حياة البلاغات وترقيمها
    │   ├── complaint_service.py # إدارة دورة حياة الشكاوى وردودها
    │   └── audit_service.py     # تتبع وتدقيق العمليات الحساسة
    ├── doctype/
    │   ├── ain_motabaq_user_profile/
    │   ├── ain_motabaq_product/
    │   ├── ain_motabaq_report/
    │   ├── ain_motabaq_complaint/
    │   ├── ain_motabaq_saved_product/
    │   ├── ain_motabaq_notification/
    │   ├── ain_motabaq_device/
    │   ├── ain_motabaq_session_token/
    │   ├── ain_motabaq_otp_challenge/
    │   ├── ain_motabaq_settings/
    │   └── ain_motabaq_audit_log/
    ├── workspace/
    │   └── ain_motabaq/
    ├── tests/
    │   ├── __init__.py
    │   ├── test_auth.py
    │   ├── test_products.py
    │   ├── test_reports.py
    │   ├── test_complaints.py
    │   ├── test_security_idor.py
    │   └── test_persistence.py
    └── public/
```

---

## 3. معمارية المصادقة والجلسات (Authentication & Session Architecture)

1. **تسجيل الدخول وطلب التحقق**:
   - العميل يرسل رقم الهاتف (أو البريد الإلكتروني).
   - خادم `ain_motabaq` يقوم بالتحقق من صحة الرقم ومعدل الطلب (Rate Limiting).
   - يتم توليد رمز OTP عشوائي رقمي مكون من 6 خانات بواسطة مولد آمن شفراتياً (`secrets`).
   - يُخزن تجزئة (Hash) الـ OTP مع وقت انتهاء صلاحية محدد (5 دقائق) في `Ain Motabaq OTP Challenge`.
   - يتم إرسال الرمز عبر `farabi_sms_gateway` (أو بوابة الرسائل المعتمدة).
2. **تأكيد الـ OTP وإصدار توكن الجلسة**:
   - العميل يرسل الرمز المدخل ومعرف التحدي (`challenge_id`).
   - يقوم السيرفر بالمقارنة الآمنة في زمن ثابت (`secrets.compare_digest`).
   - عند المطابقة الناجحة يتم إتلاف الرمز فوراً (Single-use consumption).
   - يتم إنشاء أو استرجاع حساب المستخدم `User` وربطه مع `Ain Motabaq User Profile`.
   - يتم إصدار توكن جلسة آمن `Ain Motabaq Session Token` بقيمة عشوائية خالية من التنبؤ (256-bit entropy).
   - يتم حفظ تجزئة SHA-256 للتوكن في قاعدة البيانات لضمان عدم حفظ التوكن بصيغة نصية واضحة.
   - ترجع الاستجابة التوكن ومعلومات الملف الشخصي للعميل، ويستخدم العميل الترويسة:  
     `Authorization: Bearer <mobile_token>`  
     في كافة الطلبات المحمية اللاحقة.
3. **إنهاء الجلسة واسترجاع الحساب**:
   - عند الضغط على تسجيل الخروج (`logout`)، يُبطل السيرفر التوكن فوراً ويمنع إعادة استخدامه.
   - يتوفر مسار صريح لطلب حذف الحساب وفق متطلبات متجر Google Play مع حفظ السجلات الرسمية السابقة للمساءلة القانونية.

---

## 4. مصفوفة الصلاحيات والأدوار (Role & Permission Matrix)

| الدور (Role) | الصلاحيات والمسؤوليات |
| :--- | :--- |
| **System Manager / Administrator** | تحكم كامل في إعدادات التطبيق، إصدارات النظام، إعدادات البوابة، ومراجعة سجلات التدقيق الكاملة. |
| **Ain Motabaq Administrator** | إدارة جميع البلاغات والشكاوى، اعتماد مطابقة المنتجات، إدارة المستخدمين، ونشر الإعلانات والإشعارات. |
| **Ain Motabaq Officer** | مراجعة وفحص البلاغات والشكاوى المسندة إليه، تسجيل الإجراءات الرسمية، وتحديث الحالات. |
| **Ain Motabaq Mobile User** | مستخدم خارجي بدون وصول لـ Desk؛ صلاحيات محدودة عبر API فقط: قراءة المنتجات العامة، إنشاء واستعراض بلاغاته وشكاويه الخاصة، حفظ منتجاته، واستقبال إشعاراته. |

---

## 5. التعاقد البرمجي للـ API (REST & Whitelisted Contract)

- جميع نقاط الاتصال تتبع المعيار:  
  `/api/method/ain_motabaq.api.v1.<module>.<action>`
- الترويسات المدعومة:  
  `Content-Type: application/json`  
  `Authorization: Bearer <session_token>` (للطلبات المصادقة)
- استجابة موحدة بصيغة JSON:
  ```json
  {
    "success": true,
    "code": "OK",
    "message": "Operation completed successfully",
    "data": { ... }
  }
  ```
- في حال الخطأ:
  ```json
  {
    "success": false,
    "code": "ERROR_CODE",
    "message": "Human readable message",
    "error_details": { ... }
  }
  ```

---

## 6. خطة اختبارات الأمان والاعتمادية

1. **اختبارات عدم التعارض (Non-interference)**: التحقق من أن تثبيت وتشغيل `ain_motabaq` لا يؤثر إطلاقاً على التطبيقات القائمة (`erpnext`, `surhan_scanner`, `organization_position_management`, إلخ).
2. **اختبارات IDOR**: التأكد من أن المستخدم "أ" يفشل برمجياً في عرض أو تعديل بلاغات أو شكاوى أو ملفات المستخدم "ب".
3. **اختبارات دوام البيانات**: محاكاة سيناريو حذف التطبيق وإعادة تسجيل الدخول، والتأكد من استرجاع كامل السجلات.
4. **اختبارات موثوقية فحص المنتجات**: التحقق من أن الباركود غير المسجل يرجع `NOT_FOUND` بدون أي سجلات وهمية.
