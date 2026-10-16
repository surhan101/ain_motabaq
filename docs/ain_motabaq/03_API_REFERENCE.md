# مرجع واجهات برمجة التطبيقات — Ain Motabaq Mobile API Reference (v1)

**الإصدار**: 1.0.0  
**بادئة المسار الأساسية**: `/api/method/ain_motabaq.api.v1`  
**بروتوكول النقل**: HTTPS (TLS 1.3)  
**نوع المحتوى**: `application/json`  
**ترويسة المصادقة**: `Authorization: Bearer <session_token>`

---

## 1. نموذج الاستجابة الموحد (Unified Response Schema)

### استجابة ناجحة (HTTP 200 / 201):
```json
{
  "success": true,
  "code": "OK",
  "message": "Operation completed successfully",
  "data": { ... }
}
```

### استجابة خطأ (HTTP 400 / 401 / 403 / 404 / 500):
```json
{
  "success": false,
  "code": "ERROR_CODE",
  "message": "User-friendly explanatory error message",
  "error_details": { ... }
}
```

---

## 2. واجهات المصادقة وإدارة الحساب (Authentication Endpoints)

### 2.1 طلب رمز التحقق (Request OTP Challenge)
* **المسار**: `/api/method/ain_motabaq.api.v1.auth.request_otp`
* **طريقة الطلب**: `POST`
* **المصادقة**: عام (Guest Allowed) — خاضع لقيود Rate Limiting (حد أقصى 5 طلبات في الساعة، وفترة تهدئة 60 ثانية).
* **جسم الطلب (Request Body)**:
  ```json
  {
    "mobile_number": "777123456",
    "purpose": "LOGIN"
  }
  ```
* **الاستجابة الناجحة**:
  ```json
  {
    "success": true,
    "code": "OK",
    "message": "Verification code sent successfully.",
    "data": {
      "challenge_id": "9a7f3c1b8e4d2a10...",
      "expires_at": "2026-10-16 04:30:00",
      "cooldown_seconds": 60
    }
  }
  ```

### 2.2 تأكيد رمز التحقق وإصدار توكن الجلسة (Verify OTP & Login)
* **المسار**: `/api/method/ain_motabaq.api.v1.auth.verify_otp`
* **طريقة الطلب**: `POST`
* **المصادقة**: عام (Guest Allowed)
* **جسم الطلب**:
  ```json
  {
    "challenge_id": "9a7f3c1b8e4d2a10...",
    "otp_code": "482910",
    "full_name": "أحمد محمد الحيمي",
    "email": "ahmed@example.com"
  }
  ```
* **الاستجابة الناجحة**:
  ```json
  {
    "success": true,
    "code": "OK",
    "message": "Authenticated successfully.",
    "data": {
      "token": "xJ8s9KlM4_N2oPqR5tUvWxYz1234567890abcdef...",
      "expires_at": "2026-11-15 04:30:00",
      "profile": {
        "name": "MBL-777123456",
        "mobile_number": "777123456",
        "full_name": "أحمد محمد الحيمي",
        "email": "ahmed@example.com",
        "status": "Active",
        "preferred_language": "ar"
      }
    }
  }
  ```

### 2.3 جلب الملف الشخصي (Get Current Profile)
* **المسار**: `/api/method/ain_motabaq.api.v1.auth.get_profile`
* **طريقة الطلب**: `GET` / `POST`
* **المصادقة**: تتطلب ترويسة `Authorization: Bearer <token>`
* **الاستجابة الناجحة**:
  ```json
  {
    "success": true,
    "code": "OK",
    "message": "Profile retrieved successfully.",
    "data": {
      "name": "MBL-777123456",
      "mobile_number": "777123456",
      "full_name": "أحمد محمد الحيمي",
      "email": "ahmed@example.com",
      "status": "Active",
      "phone_verified": 1,
      "preferred_language": "ar",
      "last_active_at": "2026-10-16 04:15:00"
    }
  }
  ```

### 2.4 تحديث الملف الشخصي (Update Profile)
* **المسار**: `/api/method/ain_motabaq.api.v1.auth.update_profile`
* **طريقة الطلب**: `POST`
* **المصادقة**: تتطلب ترويسة `Authorization: Bearer <token>`
* **جسم الطلب**:
  ```json
  {
    "full_name": "أحمد محمد علي",
    "email": "ahmed.ali@example.com",
    "preferred_language": "ar"
  }
  ```

### 2.5 تسجيل الخروج وإبطال الجلسة (Logout)
* **المسار**: `/api/method/ain_motabaq.api.v1.auth.logout`
* **طريقة الطلب**: `POST`
* **المصادقة**: تتطلب ترويسة `Authorization: Bearer <token>`
* **الاستجابة**: يبطل السيرفر التوكن فوراً ويمنع إعادة استخدامه.

### 2.6 طلب حذف الحساب (Request Account Deactivation / Deletion)
* **المسار**: `/api/method/ain_motabaq.api.v1.auth.request_account_deletion`
* **طريقة الطلب**: `POST`
* **المصادقة**: تتطلب ترويسة `Authorization: Bearer <token>`
* **الأثر**: إلغاء كافة الجلسات وتعيين حالة الحساب إلى `Deactivated` مع حفظ السجلات الرسمية السابقة قانونياً.

---

## 3. واجهات فحص المنتجات والمطابقة (Products & Conformity Endpoints)

### 3.1 فحص المنتج بالباركود (Lookup by Barcode)
* **المسار**: `/api/method/ain_motabaq.api.v1.products.lookup`
* **طريقة الطلب**: `GET` / `POST`
* **المصادقة**: عام (Guest Allowed)
* **المعاملات**: `barcode=6281006560021`
* **استجابة منتج مطابق مسجل (FOUND)**:
  ```json
  {
    "success": true,
    "code": "OK",
    "message": "Lookup completed.",
    "data": {
      "status": "FOUND",
      "found": true,
      "product": {
        "barcode": "6281006560021",
        "product_name_ar": "حليب مبستر كامل الدسم",
        "product_name_en": "Pasteurized Full Cream Milk",
        "brand": "المراعي",
        "manufacturer_name": "شركة المراعي المحدودة",
        "country_of_origin": "Saudi Arabia",
        "conformity_status": "CONFORMING",
        "standard_specification": "المواصفة القياسية اليمنية رقم 154/2018",
        "certificate_number": "YSMO-CERT-2026-0891",
        "certificate_issue_date": "2026-01-10",
        "certificate_expiry_date": "2027-01-09",
        "organization_notes": "المنتج حاصل على علامة الجودة ومطابق للمواصفات القياسية المعتمدة.",
        "description": "حليب بقري طازج معالج حرارياً ومعبأ في عبوات معقمة.",
        "image": "/files/milk_bottle.jpg"
      }
    }
  }
  ```
* **استجابة منتج غير مسجل (NOT_FOUND)**:
  ```json
  {
    "success": true,
    "code": "OK",
    "message": "Lookup completed.",
    "data": {
      "status": "NOT_FOUND",
      "found": false,
      "message": "المنتج غير مسجل في قاعدة بيانات هيئة المواصفات والمقاييس وضبط الجودة.",
      "barcode": "9999999999999"
    }
  }
  ```
* **استجابة عند تعطل الخدمة (VERIFICATION_UNAVAILABLE)**:
  ```json
  {
    "success": true,
    "code": "OK",
    "message": "Lookup completed.",
    "data": {
      "status": "VERIFICATION_UNAVAILABLE",
      "found": false,
      "message": "خدمة التحقق غير متاحة مؤقتاً، يرجى المحاولة لاحقاً."
    }
  }
  ```

### 3.2 البحث في المنتجات المعتمدة (Search Products)
* **المسار**: `/api/method/ain_motabaq.api.v1.products.search`
* **المعاملات**: `query=حليب&page=1&page_length=20`

---

## 4. واجهات البلاغات والشكاوى (Reports & Complaints Endpoints)

### 4.1 تقديم بلاغ مخالفة (Create Report)
* **المسار**: `/api/method/ain_motabaq.api.v1.reports.create`
* **طريقة الطلب**: `POST`
* **المصادقة**: تتطلب ترويسة `Authorization: Bearer <token>`
* **جسم الطلب**:
  ```json
  {
    "report_category": "EXPIRED_PRODUCT",
    "subject": "سلعة منتهية الصلاحية معروضة للبيع",
    "description": "تم العثور على أجبان منتهية الصلاحية منذ شهرين في البقالة الموضحة أدناه.",
    "product_barcode": "6281006560021",
    "product_name": "جبنة مثلثات",
    "store_name": "بقالة البركة",
    "location_address": "صنعاء - شارع حدة بجوار مجمع العز",
    "latitude": 15.3694,
    "longitude": 44.1910,
    "attachment_1": "/files/evidence_photo.jpg"
  }
  ```
* **الاستجابة الناجحة**:
  ```json
  {
    "success": true,
    "code": "OK",
    "message": "Report submitted successfully.",
    "data": {
      "report_id": "REP-2026-00001",
      "status": "SUBMITTED",
      "creation": "2026-10-16 04:15:20"
    }
  }
  ```

### 4.2 استعراض بلاغاتي الخاصة (Get My Reports)
* **المسار**: `/api/method/ain_motabaq.api.v1.reports.get_my_reports_list`
* **المعاملات**: `page=1&page_length=20`
* **المصادقة**: تتطلب توكن الجلسة (حماية تامة من IDOR).

### 4.3 تفاصيل بلاغ محدد (Get Report Details)
* **المسار**: `/api/method/ain_motabaq.api.v1.reports.get_details`
* **المعاملات**: `report_id=REP-2026-00001`
* **الأمان**: يتحقق الخادم من أن صاحب البلاغ هو المستخدم المصادق ذاته.

### 4.4 تقديم شكوى مستهلك (Create Complaint)
* **المسار**: `/api/method/ain_motabaq.api.v1.complaints.create`
* **جسم الطلب**:
  ```json
  {
    "complaint_category": "DEFECTIVE_PRODUCT",
    "facility_name": "مركز النجم التجاري",
    "description": "شراء جهاز كهربائي غير مطابق وتالف ورفض المركز استبداله أو تطبيق الضمان.",
    "attachment_1": "/files/invoice.jpg"
  }
  ```

---

## 5. واجهات المنتجات المحفوظة والإشعارات (Saved Products & Notifications)

### 5.1 قائمة المنتجات المحفوظة (List Saved Products)
* **المسار**: `/api/method/ain_motabaq.api.v1.saved_products.list_saved`

### 5.2 إضافة منتج للمفضلة (Add Saved Product)
* **المسار**: `/api/method/ain_motabaq.api.v1.saved_products.add`
* **جسم الطلب**: `{"barcode": "6281006560021", "user_notes": "منتج ممتاز"}`

### 5.3 حذف منتج من المفضلة (Remove Saved Product)
* **المسار**: `/api/method/ain_motabaq.api.v1.saved_products.remove`
* **جسم الطلب**: `{"barcode": "6281006560021"}`

### 5.4 استعراض وتحديث الإشعارات (Notifications)
* **قائمة الإشعارات**: `/api/method/ain_motabaq.api.v1.notifications.list_notifications`
* **تحديد كمقروء**: `/api/method/ain_motabaq.api.v1.notifications.mark_read`

---

## 6. واجهات النظام ورفع الملفات (System & File Upload)

### 6.1 إعدادات التطبيق العامة والإصدار (Get Settings)
* **المسار**: `/api/method/ain_motabaq.api.v1.system.get_settings`
* **المصادقة**: عام (Guest Allowed)

### 6.2 فحص جاهزية النظام (Health Check)
* **المسار**: `/api/method/ain_motabaq.api.v1.system.health`

### 6.3 رفع المرفقات والصور (Upload File)
* **المسار**: `/api/method/ain_motabaq.api.v1.files.upload`
* **طريقة الطلب**: `POST` (multipart/form-data مع حقل `file`)
* **المصادقة**: تتطلب ترويسة `Authorization: Bearer <token>`
