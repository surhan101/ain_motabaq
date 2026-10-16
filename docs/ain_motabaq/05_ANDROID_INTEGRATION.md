# دليل التكامل والتوافق مع تطبيق الأندرويد — Ain Motabaq Android Integration Guide

**المشروع**: تطبيق أندرويد "عين مطابق" (Ain Motabaq) مع خلفية Frappe v16  
**حالة سورس الأندرويد في البيئة**: **ABSENT (غير متوفر في نظام الملفات الحالي)**  
**مستوى التوافق**: جاهز للربط الفوري (Production Contract Ready)  
**التاريخ**: 2026-10-16  

---

## 1. ملخص متطلبات تكامل الأندرويد

تطبيق الأندرويد "عين مطابق" (Kotlin, Jetpack, Room, Retrofit) يجب أن يعتمد على السيرفر المركزي لموقع `ysmo` كمصدر وحيد للحقيقة (Authoritative Source of Truth).
يجب إجراء التعديلات التالية على ملفات الأندرويد بمجرد توفر الكود:

1. **إلغاء السجلات الوهمية والـ Mock Data**:
   - حذف أي دالة تقوم بتوليد منتج مطابق من أرقام الباركود محلياً.
   - الاعتماد التام على رد السيرفر: إذا كانت الحالة `FOUND` يتم عرض تفاصيل المواصفة، وإذا كانت `NOT_FOUND` يتم إبلاغ المستخدم بوضوح أن المنتج غير مسجل في قاعدة بيانات الهيئة.
2. **إلغاء كلمات المرور ورموز التحقق الثابتة في الـ APK**:
   - إزالة أي أكواد OTP ثابتة (مثل "123456" أو "0000").
   - استقبال الرمز الحقيقي من الخادم عبر رسالة SMS والتحقق منه عبر السيرفر.
3. **تخزين Room كـ Cache مؤقت وقائمة انتظار**:
   - جدول Room لا يعتبر مصدر نهائي.
   - عند حذف التطبيق وإعادة تثبيته (Reinstall)، يتم استرجاع كافة البلاغات والشكاوى والمنتجات المحفوظة من السيرفر فور تسجيل الدخول.

---

## 2. واجهة الاتصال البرمجي بلغة كوتلن (Retrofit Interface)

تحديث `FarabiApiService.kt`:

```kotlin
package com.ysmo.ainmotabaq.data.api

import retrofit2.Response
import retrofit2.http.*

interface FarabiApiService {

    // --- المصادقة ---
    @FormUrlEncoded
    @POST("api/method/ain_motabaq.api.v1.auth.request_otp")
    suspend fun requestOtp(
        @Field("mobile_number") mobileNumber: String,
        @Field("purpose") purpose: String = "LOGIN"
    ): Response<ApiResponse<OtpChallengeResponse>>

    @FormUrlEncoded
    @POST("api/method/ain_motabaq.api.v1.auth.verify_otp")
    suspend fun verifyOtp(
        @Field("challenge_id") challengeId: String,
        @Field("otp_code") otpCode: String,
        @Field("full_name") fullName: String? = null,
        @Field("email") email: String? = null
    ): Response<ApiResponse<AuthSessionResponse>>

    @GET("api/method/ain_motabaq.api.v1.auth.get_profile")
    suspend fun getProfile(
        @Header("Authorization") token: String
    ): Response<ApiResponse<UserProfileResponse>>

    @POST("api/method/ain_motabaq.api.v1.auth.logout")
    suspend fun logout(
        @Header("Authorization") token: String
    ): Response<ApiResponse<Any>>

    // --- فحص المنتجات ---
    @GET("api/method/ain_motabaq.api.v1.products.lookup")
    suspend fun lookupBarcode(
        @Query("barcode") barcode: String
    ): Response<ApiResponse<ProductLookupResponse>>

    @GET("api/method/ain_motabaq.api.v1.products.search")
    suspend fun searchProducts(
        @Query("query") query: String,
        @Query("page") page: Int = 1
    ): Response<ApiResponse<ProductSearchResponse>>

    // --- البلاغات والشكاوى ---
    @FormUrlEncoded
    @POST("api/method/ain_motabaq.api.v1.reports.create")
    suspend fun createReport(
        @Header("Authorization") token: String,
        @FieldMap fields: Map<String, String>
    ): Response<ApiResponse<ReportCreateResponse>>

    @GET("api/method/ain_motabaq.api.v1.reports.get_my_reports_list")
    suspend fun getMyReports(
        @Header("Authorization") token: String,
        @Query("page") page: Int = 1
    ): Response<ApiResponse<ReportListResponse>>

    @FormUrlEncoded
    @POST("api/method/ain_motabaq.api.v1.complaints.create")
    suspend fun createComplaint(
        @Header("Authorization") token: String,
        @FieldMap fields: Map<String, String>
    ): Response<ApiResponse<ComplaintCreateResponse>>

    @GET("api/method/ain_motabaq.api.v1.complaints.get_my_complaints_list")
    suspend fun getMyComplaints(
        @Header("Authorization") token: String,
        @Query("page") page: Int = 1
    ): Response<ApiResponse<ComplaintListResponse>>

    // --- المنتجات المحفوظة والإشعارات ---
    @GET("api/method/ain_motabaq.api.v1.saved_products.list_saved")
    suspend fun getSavedProducts(
        @Header("Authorization") token: String,
        @Query("page") page: Int = 1
    ): Response<ApiResponse<SavedProductsResponse>>

    @FormUrlEncoded
    @POST("api/method/ain_motabaq.api.v1.saved_products.add")
    suspend fun addSavedProduct(
        @Header("Authorization") token: String,
        @Field("barcode") barcode: String,
        @Field("user_notes") notes: String? = null
    ): Response<ApiResponse<Any>>

    @FormUrlEncoded
    @POST("api/method/ain_motabaq.api.v1.saved_products.remove")
    suspend fun removeSavedProduct(
        @Header("Authorization") token: String,
        @Field("barcode") barcode: String
    ): Response<ApiResponse<Any>>

    @GET("api/method/ain_motabaq.api.v1.notifications.list_notifications")
    suspend fun getNotifications(
        @Header("Authorization") token: String,
        @Query("page") page: Int = 1
    ): Response<ApiResponse<NotificationsResponse>>

    // --- إعدادات النظام ---
    @GET("api/method/ain_motabaq.api.v1.system.get_settings")
    suspend fun getSettings(): Response<ApiResponse<SettingsResponse>>
}
```

---

## 3. استراتيجية المزامنة (CloudSyncManager & Persistence)

1. **إدارة الجلسات في DataStore**:
   - حفظ التوكن فقط في Android Jetpack DataStore المشفر عبر Android Keystore.
   - في كل طلب يُمرر التوكن: `Bearer ${token}`.
   - إذا رد السيرفر بـ HTTP 401: يتم مسح التوكن محلياً وتوجيه المستخدم لشاشة تسجيل الدخول عبر OTP.
2. **استعادة السجلات بعد إعادة التثبيت (Reinstall Recovery)**:
   - بمجرد نجاح تسجيل الدخول بالرقم وتأكيد الـ OTP:
   - يستدعي `CloudSyncManager.syncAllUserData()`:
     - `getMyReports()` -> يحدث جدول Room المحلي للبلاغات.
     - `getMyComplaints()` -> يحدث جدول Room المحلي للشكاوى.
     - `getSavedProducts()` -> يحدث جدول Room المحلي للمفضلة.
   - وبالتالي يستعيد المستخدم بياناته بالكامل حتى بعد تهيئة الهاتف أو استبداله.
