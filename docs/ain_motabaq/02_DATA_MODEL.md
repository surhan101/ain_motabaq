# وثيقة نموذج البيانات وسيادة السجلات — Ain Motabaq Data Model Document

**المشروع**: Ain Motabaq Mobile Platform (`ain_motabaq`)  
**المنصة**: Frappe Framework v16  
**الموقع**: `ysmo`  
**التاريخ**: 2026-10-16  

---

## 1. نموذج ملكية البيانات ومصدر الحقيقة (Authoritative Source of Truth)

جميع الكيانات المخصصة لتطبيق "عين مطابق" تُخزن مركزياً في قاعدة بيانات موقع `ysmo`.  
تطبيق الهاتف المحمول (Android) يعمل كواجهة للمستخدم مع تخزين محلي مؤقت (Room Cache) للأداء دون أن يكون هو مصدر الحقيقة لأي سجل رسمي.

---

## 2. النماذج المركزية المخصصة (DocTypes Specification)

### 1. `Ain Motabaq User Profile` (الملف التعريفي لمستخدم الهاتف)
* **الهدف**: تمثيل مستخدم الهاتف المحمول المسجل وتفضيلاته، مع فصله التام عن موظفي Desk الإداريين.
* **الحقول الرئيسية**:
  - `user` (Link -> User): المستخدم المرتبط في Frappe (فريد ومقيد الصلاحيات).
  - `mobile_number` (Data, Indexed): رقم هاتف المستخدم (مفتاح التحقق الأساسي).
  - `full_name` (Data): الاسم الكامل للظهور في التطبيق.
  - `email` (Data): البريد الإلكتروني للمستخدم (اختياري).
  - `status` (Select: `Active`, `Suspended`, `Pending Verification`, `Deactivated`): حالة الحساب.
  - `phone_verified` (Check): هل الهاتف موثق بـ OTP.
  - `phone_verified_at` (Datetime): وقت إتمام التوثيق.
  - `preferred_language` (Select: `ar`, `en`): لغة واجهة التطبيق المفضلة.
  - `privacy_policy_accepted` (Check): الموافقة على سياسة الخصوصية.
  - `privacy_policy_version` (Data): رقم إصدار سياسة الخصوصية المقبولة.
  - `last_active_at` (Datetime): آخر نشاط مسجل للتطبيق.
* **الأمان**: لا يتم تخزين أي كلمة مرور في هذا الـ DocType؛ إدارة كلمات المرور أو التوكنات تتم عبر آليات Frappe وخدمة التوكنات الآمنة.

---

### 2. `Ain Motabaq Product` (سجل بيانات المنتجات والمطابقة الرسمية)
* **الهدف**: المصدر الرسمي والموثوق للتحقق من مطابقة المنتجات والسلع للمواصفات القياسية اليمنية (YSMO Standards).
* **الحقول الرئيسية**:
  - `barcode` (Data, Unique, Indexed): رقم الباركود الدولي/المحلي (EAN-13, UPC, إلخ).
  - `product_name_ar` (Data): اسم المنتج باللغة العربية.
  - `product_name_en` (Data): اسم المنتج باللغة الإنجليزية (إن وجد).
  - `brand` (Data): العلامة التجارية أو اسم المصنع.
  - `manufacturer_name` (Data): الشركة المصنعة أو المستوردة.
  - `country_of_origin` (Link -> Country): بلد المنشأ.
  - `conformity_status` (Select: `CONFORMING`, `NON_CONFORMING`, `UNDER_INSPECTION`, `WITHDRAWN`, `NOT_REGISTERED`): حالة المطابقة الرسمية.
  - `standard_specification` (Data): رقم وعنوان المواصفة القياسية المعتمدة.
  - `certificate_number` (Data): رقم شهادة المطابقة / ترخيص علامة الجودة.
  - `certificate_issue_date` (Date): تاريخ إصدار شهادة المطابقة.
  - `certificate_expiry_date` (Date): تاريخ انتهاء شهادة المطابقة.
  - `description` (Small Text): وصف المنتج ومكوناته.
  - `image` (Attach Image): صورة المنتج الرسمية.
  - `organization_notes` (Small Text): ملاحظات وتوجيهات الهيئة للمستهلكين.
  - `is_active` (Check): حالة تفعيل السجل في نتائج البحث العامة.
* **قاعدة صارمة**: يمنع تخزين أو إرجاع سجلات وهمية أو توليد حالة مطابقة من مجرد أرقام باركود. إذا لم يوجد السجل يرجع النظام `NOT_FOUND`.

---

### 3. `Ain Motabaq Report` (سجل البلاغات عن المخالفات)
* **الهدف**: توثيق ومتابعة بلاغات المستهلكين عن السلع الفاسدة أو المخالفة للمواصفات أو الغش التجاري.
* **الحقول الرئيسية**:
  - `name` (Naming Series: `REP-.YYYY.-.#####`): الرقم المرجعي الفريد للبلاغ.
  - `user_profile` (Link -> Ain Motabaq User Profile): المستخدم مقدم البلاغ.
  - `report_category` (Select: `EXPIRED_PRODUCT`, `COUNTERFEIT`, `NON_CONFORMING`, `DAMAGED_PACKAGING`, `UNAUTHORIZED_FACILITY`, `PRICE_FRAUD`, `OTHER`): تصنيف المخالفة.
  - `subject` (Data): عنوان البلاغ.
  - `description` (Text): تفاصيل المخالفة والمشاهدات.
  - `product_barcode` (Data): الباركود المتعلق بالبلاغ (إن وجد).
  - `product_name` (Data): اسم المنتج المخالف (إن وجد).
  - `store_name` (Data): اسم المتجر أو المنشأة المخالفة.
  - `location_address` (Data): عنوان المنشأة أو المحل.
  - `latitude` (Float): إحداثيات الموقع الجغرافي (خط العرض).
  - `longitude` (Float): إحداثيات الموقع الجغرافي (خط الطول).
  - `status` (Select: `SUBMITTED`, `UNDER_REVIEW`, `INSPECTOR_ASSIGNED`, `ACTION_TAKEN`, `REJECTED`, `CLOSED`): حالة البلاغ الإجرائية.
  - `assigned_to` (Link -> User): المفتش أو المسؤول المكلف بمتابعة البلاغ.
  - `official_response` (Small Text): الرد الرسمي الموجه لمقدم البلاغ.
  - `admin_notes` (Small Text): ملاحظات سرية للمفتشين والمسؤولين (لا تظهر للمستهلك).
  - `attachment_1`, `attachment_2`, `attachment_3` (Attach): صور الإثبات والمستندات.

---

### 4. `Ain Motabaq Complaint` (سجل شكاوى المستهلكين)
* **الهدف**: قناة رسمية لتلقي شكاوى المواطنين والمستهلكين ضد منشآت تجارية أو خدمات غير مطابقة.
* **الحقول الرئيسية**:
  - `name` (Naming Series: `CMP-.YYYY.-.#####`): الرقم المرجعي الفريد للشكوى.
  - `user_profile` (Link -> Ain Motabaq User Profile): المستخدم صاحب الشكوى.
  - `complaint_category` (Select: `DEFECTIVE_PRODUCT`, `COMMERCIAL_FRAUD`, `WARRANTY_DENIAL`, `POOR_SERVICE`, `UNSAFE_PRODUCT`, `OTHER`): تصنيف الشكوى.
  - `facility_name` (Data): اسم المنشأة أو التاجر المشتكى عليه.
  - `description` (Text): شرح موضوع الشكوى بالتفصيل.
  - `status` (Select: `SUBMITTED`, `UNDER_REVIEW`, `IN_MEDIATION`, `RESOLVED`, `REJECTED`, `CLOSED`): حالة الشكوى.
  - `assigned_officer` (Link -> User): الموظف المسؤول عن معالجة الشكوى.
  - `official_resolution` (Text): نص القرار والحل الرسمي للشكوى.
  - `attachment_1`, `attachment_2` (Attach): فواتير الشراء أو وثائق الضمان.

---

### 5. `Ain Motabaq Saved Product` (المنتجات المفضلة والمحفوظة للمستخدم)
* **الهدف**: تمكين المستهلك من حفظ المنتجات المفضلة في حسابه، واستعادتها تلقائياً بعد حذف التطبيق أو تغيير الهاتف.
* **الحقول الرئيسية**:
  - `user_profile` (Link -> Ain Motabaq User Profile): معرف المستخدم صاحب المفضلة.
  - `product` (Link -> Ain Motabaq Product): المنتج المحفوظ.
  - `barcode` (Data): رقم الباركود المحفوظ كنسخة سريعة.
  - `user_notes` (Small Text): ملاحظات خاصة كتبها المستخدم للمنتج.
  - `saved_at` (Datetime): تاريخ ووقت الإضافة للمفضلة.
* **قيد الفرادة**: فريد للزوج (`user_profile`, `product`).

---

### 6. `Ain Motabaq Notification` (إشعارات وتنبيهات المستخدم)
* **الهدف**: سجل إشعارات الهاتف الموجهة لكل مستخدم (تحديثات البلاغات، نتائج الشكاوى، وتنبيهات الهيئة).
* **الحقول الرئيسية**:
  - `user_profile` (Link -> Ain Motabaq User Profile): المستلم.
  - `notification_type` (Select: `SYSTEM_ALERT`, `REPORT_UPDATE`, `COMPLAINT_UPDATE`, `PRODUCT_RECALL`, `GENERAL_ANNOUNCEMENT`): نوع الإشعار.
  - `title` (Data): عنوان الإشعار.
  - `body` (Small Text): نص الرسالة (خالٍ من أي معلومات سرية).
  - `reference_doctype` (Data): اسم الـ DocType المرتبط (مثل Ain Motabaq Report).
  - `reference_name` (Data): الرقم المرجعي للمستند المرتبط.
  - `is_read` (Check): هل تمت قراءة الإشعار في التطبيق.
  - `read_at` (Datetime): وقت القراءة.

---

### 7. `Ain Motabaq Device` (سجل أجهزة الهواتف الموثقة والـ FCM Tokens)
* **الهدف**: إدارة رموز أجهزة الموبايل لإرسال الإشعارات اللحظية (Push Notifications) بشكل آمن.
* **الحقول الرئيسية**:
  - `user_profile` (Link -> Ain Motabaq User Profile): الحساب المرتبط.
  - `platform` (Select: `android`, `ios`): نظام تشغيل الجهاز.
  - `push_token` (Text): رمز الدفع (FCM Token).
  - `device_model` (Data): موديل الهاتف (مثل Galaxy S23).
  - `os_version` (Data): إصدار نظام التشغيل.
  - `app_version` (Data): رقم إصدار تطبيق عين مطابق المثبت.
  - `is_active` (Check): هل الجهاز فعال حالياً.
  - `last_registered_at` (Datetime): آخر تاريخ تحديث للتوكن.

---

### 8. `Ain Motabaq Session Token` (توكنات جلسات الموبايل الآمنة)
* **الهدف**: التحقق الشفراتي الآمن من هوية مستخدم الموبايل دون إرسال كلمات مرور أو مفاتيح إدارة.
* **الحقول الرئيسية**:
  - `token_hash` (Data, Unique, Indexed): تجزئة SHA-256 للتوكن الصادر للعميل.
  - `user_profile` (Link -> Ain Motabaq User Profile): الملف الشخصي للمستخدم.
  - `user` (Link -> User): المستخدم المرتبط في Frappe.
  - `expires_at` (Datetime): وقت انتهاء صلاحية الجلسة.
  - `is_revoked` (Check): هل الجلسة ملغاة (مثل بعد تسجيل الخروج).
  - `last_used_at` (Datetime): وقت آخر طلب ورد بهذا التوكن.
  - `ip_address` (Data): عنوان IP الخاص بالاتصال.
  - `user_agent` (Data): وسيط العميل.

---

### 9. `Ain Motabaq OTP Challenge` (تحديات التحقق عبر الرسائل القصيرة)
* **الهدف**: إدارة دورة حياة رموز التحقق المؤقتة مع تطبيق قيود منع التخمين ومعدل الطلب.
* **الحقول الرئيسية**:
  - `challenge_id` (Data, Unique, Indexed): معرف عشوائي فريد لكل محاولة تحقق.
  - `mobile_number` (Data, Indexed): رقم الهاتف المستهدف.
  - `otp_hash` (Data): تجزئة شفراتية للرمز السري (SHA-256 مع ملح أمان).
  - `purpose` (Select: `REGISTRATION`, `LOGIN`, `PASSWORD_RESET`, `ACCOUNT_DELETION`): الغرض من التحقق.
  - `attempts_count` (Int): عدد محاولات الإدخال الفاشلة (الحد الأقصى 3).
  - `expires_at` (Datetime): وقت انتهاء الصلاحية (5 دقائق).
  - `is_consumed` (Check): هل تم استخدام الرمز بنجاح.

---

### 10. `Ain Motabaq Settings` (إعدادات النظام العامة وتوافق التطبيق - Single)
* **الهدف**: تزويد تطبيق الأندرويد بالإعدادات التشغيلية المعتمدة وشروط الاستخدام ووضع الصيانة.
* **الحقول الرئيسية**:
  - `app_display_name` (Data): الاسم الظاهر للتطبيق (عين مطابق).
  - `current_version` (Data): الإصدار المستقر الأحدث المتاح على Google Play.
  - `min_supported_version` (Data): الحد الأدنى لإصدار التطبيق الإلزامي للعمل (Force Update).
  - `maintenance_mode` (Check): وضع الصيانة المؤقت.
  - `maintenance_message` (Small Text): الرسالة المعروضة للمستخدم أثناء الصيانة.
  - `privacy_policy_url` (Data): رابط سياسة الخصوصية الرسمي.
  - `terms_of_service_url` (Data): رابط الشروط والأحكام.
  - `support_phone` (Data): هاتف خدمة المستهلكين بالهيئة.
  - `support_email` (Data): بريد الدعم الفني.
  - `announcement_enabled` (Check): تفعيل شريط إعلان رئيسي في واجهة التطبيق.
  - `announcement_title` (Data): عنوان الإعلان العام.
  - `announcement_body` (Small Text): نص الإعلان العام للمستهلكين.
  - `max_upload_size_mb` (Int): الحد الأقصى لحجم المرفقات المسموح به (افتراضياً 10MB).

---

### 11. `Ain Motabaq Audit Log` (سجل تدقيق العمليات والأمان)
* **الهدف**: توثيق التغييرات والعمليات الحساسة (إنشاء بلاغات، شكاوى، دخول، تغييرات الحالات) للمراجعة الإدارية.
* **الحقول الرئيسية**:
  - `event_type` (Select: `AUTH_SUCCESS`, `AUTH_FAILURE`, `OTP_REQUEST`, `REPORT_CREATED`, `COMPLAINT_CREATED`, `STATUS_CHANGED`, `SETTING_UPDATED`, `ACCOUNT_DELETED`): نوع الحدث.
  - `user` (Data): المستخدم المنفذ.
  - `reference_doctype` (Data): اسم الكيان المرتبط.
  - `reference_name` (Data): معرف السجل المرتبط.
  - `ip_address` (Data): عنوان IP.
  - `details` (Code, JSON): تفاصيل العملية الخالية تماماً من كلمات المرور أو الأسرار أو أرقام OTP.
  - `timestamp` (Datetime): وقت وقوع الحدث بدقة.
