# Ain Motabaq – Farabi Direct Android API Contract
**Version:** 3.0.0 (Unified Farabi Direct Integration Contract)  
**Authoritative Backend:** Farabi ERPNext 16 (`ain_motabaq` on MariaDB)  
**Target Environment:** Android Client (Windows / Device) ↔ Direct REST API ↔ Linux Server (`192.168.71.128`)  

---

## 1. Architecture & Elimination of Gateway (`integration_hub`)

### Why the Previous Gateway Failed with HTTP 400
The previous Android app was configured to call:
`http://192.168.71.128/api/method/integration_hub.api.v1.proxy.forward?route_key=motabaq-product-lookup&barcode=...`

This failed with `Farabi Gateway | HTTP 400` because:
1. `integration_hub` was a proxy requiring synthetic client headers (`X-API-CLIENT`, `X-API-SECRET`).
2. Any route key mismatch or missing client permission caused immediate rejection at the proxy layer before reaching business logic.
3. It decoupled the mobile app from the true MariaDB schema.

### The Unified Direct Architecture
In Version 3.0.0, the mobile application connects directly to Frappe native `@frappe.whitelist()` methods under `ain_motabaq.api.v1.*`:

$$\text{Android App (Retrofit)} \xrightarrow[\text{Port 80 (LAN) / 443 (Prod)}]{\text{Direct Native REST}} \text{Frappe Web (Nginx + Gunicorn)} \longrightarrow \text{ain\_motabaq.api.v1} \longrightarrow \text{MariaDB}$$

- **No `integration_hub`**
- **No `proxy.forward`**
- **No `route_key`**
- **No `X-API-CLIENT` or `X-API-SECRET`**

---

## 2. Network Configuration & Base URLs

### Local Development on LAN (Current Environment)
When developing on a separate Windows machine or testing on a physical Android device connected to the same local network:
```http
Base URL: http://192.168.71.128/
```
> [!IMPORTANT]
> Do NOT use `10.0.2.2` when connecting from a separate Windows computer or physical device. `10.0.2.2` is only valid for Android emulators running on the exact same physical host as the Linux server. For this multi-machine environment, always use `http://192.168.71.128/`.
> Ensure Android's `AndroidManifest.xml` allows cleartext traffic for local LAN development:
> ```xml
> android:usesCleartextTraffic="true"
> ```

### Production Environment
```http
Base URL: https://<FARABI_PRODUCTION_DOMAIN>/
```

### Full Endpoint URI Format
Every endpoint follows the standard Frappe RPC path:
`http://192.168.71.128/api/method/ain_motabaq.api.v1.<MODULE>.<FUNCTION>`

---

## 3. Headers and Authentication Specification

| Header | Required? | Applicable Endpoints | Format / Example | Purpose |
| :--- | :---: | :--- | :--- | :--- |
| `Authorization` | **Yes** | Protected routes | `Bearer <256-bit-token>` | Authenticates mobile user session. |
| `Content-Type` | **Yes** | `POST` endpoints | `application/json` or `multipart/form-data` | Specifies payload format. |
| `Accept` | **Yes** | All endpoints | `application/json` | Requests JSON response envelope. |
| `Idempotency-Key`| Optional / Recommended | Creation `POST` (`reports`, `complaints`, `files`) | UUID v4: `550e8400-e29b-41d4-a716-446655440000` | Prevents duplicate records on network retries. |

> [!NOTE]
> `X-API-SECRET`, `X-API-CLIENT`, and `X-Device-Id` are **NOT** required by the backend. Do not send static API secrets from mobile clients.

---

## 4. Response Envelope and HTTP Status Codes

Frappe wraps all method responses inside a standard top-level JSON envelope:

### Successful Response Envelope
```json
{
  "message": {
    "success": true,
    "code": "OK",
    "message": "Operation completed successfully.",
    "data": { ... }
  }
}
```

### Error Response Envelope
```json
{
  "message": {
    "success": false,
    "code": "ERROR_CODE",
    "message": "Human-readable Arabic/English error message.",
    "error_details": { ... }
  }
}
```

### Verified HTTP Status Codes (On-the-Wire)
- `200 OK`: Successful retrieval, update, or unlisted lookup.
- `201 CREATED`: Resource successfully created (`reports.create`, `complaints.create`, `files.upload`, `saved_products.add`).
- `400 BAD REQUEST`: Missing required parameter or invalid phone format.
- `401 UNAUTHORIZED`: Missing, expired, or revoked Bearer session token.
- `403 FORBIDDEN`: IDOR access violation (attempting to view another user's report/complaint).
- `404 NOT FOUND`: Target document does not exist.
- `413 PAYLOAD TOO LARGE`: Uploaded file exceeds configured limit (default: 10 MB).
- `422 UNPROCESSABLE ENTITY`: Idempotency payload mismatch (same key reused with altered payload).
- `429 TOO MANY REQUESTS`: Rate limit exceeded (OTP cooldown < 60s or > 5 OTP requests/hour).

---

## 5. Reconciled API Endpoints Reference

### 5.1 Authentication (`ain_motabaq.api.v1.auth`)

#### 1. Request OTP
- **Endpoint:** `POST /api/method/ain_motabaq.api.v1.auth.request_otp`
- **Auth:** Public
- **Request Body:**
  ```json
  {
    "mobile_number": "771234567",
    "purpose": "LOGIN"
  }
  ```
  *(Supported purposes: `LOGIN`, `REGISTRATION`, `PHONE_VERIFICATION`)*
- **Response (`200 OK`):**
  ```json
  {
    "message": {
      "success": true,
      "code": "OK",
      "message": "Verification code sent successfully.",
      "data": {
        "challenge_id": "9a5b3c1d4e7f8021a3b4c5d6e7f8091a",
        "expires_at": "2026-11-23 21:15:00.123456",
        "cooldown_seconds": 60
      }
    }
  }
  ```

#### 2. Verify OTP (Reconciled: Supports Both Version 1 & Version 2)
The backend accepts **either** Version 2 (`challenge_id` + `otp_code`) or Version 1 (`mobile_number` + `otp`):

- **Endpoint:** `POST /api/method/ain_motabaq.api.v1.auth.verify_otp`
- **Auth:** Public

**Option A (Version 2 - Recommended Canonical):**
```json
{
  "challenge_id": "9a5b3c1d4e7f8021a3b4c5d6e7f8091a",
  "otp_code": "123456",
  "full_name": "أحمد محمد",
  "purpose": "LOGIN"
}
```

**Option B (Version 1 - Direct Mobile Number):**
```json
{
  "mobile_number": "771234567",
  "otp": "123456",
  "full_name": "أحمد محمد",
  "purpose": "LOGIN"
}
```

- **Response (`200 OK`):**
  ```json
  {
    "message": {
      "success": true,
      "code": "OK",
      "message": "Authenticated successfully.",
      "data": {
        "token": "n5lo-oVGjLu-Rtl2zbNKTq80bSJplTEJti7j7xIIN8c",
        "expires_at": "2026-12-23 20:57:55.323483",
        "profile": {
          "name": "MBL-771234567",
          "mobile_number": "771234567",
          "full_name": "أحمد محمد",
          "email": "",
          "status": "Active",
          "preferred_language": "ar"
        }
      }
    }
  }
  ```

#### 3. Get User Profile
- **Endpoint:** `GET /api/method/ain_motabaq.api.v1.auth.get_profile`  
  *(Alias: `GET /api/method/ain_motabaq.api.v1.auth.me`)*
- **Auth:** `Bearer <TOKEN>`
- **Response (`200 OK`):**
  ```json
  {
    "message": {
      "success": true,
      "code": "OK",
      "message": "Profile retrieved successfully.",
      "data": {
        "name": "MBL-771234567",
        "mobile_number": "771234567",
        "full_name": "أحمد محمد",
        "email": "ahmed@example.com",
        "status": "Active",
        "phone_verified": 1,
        "preferred_language": "ar",
        "last_active_at": "2026-11-23 20:57:55"
      }
    }
  }
  ```

#### 4. Update Profile
- **Endpoint:** `POST /api/method/ain_motabaq.api.v1.auth.update_profile`
- **Auth:** `Bearer <TOKEN>`
- **Request Body:**
  ```json
  {
    "full_name": "أحمد محمد علي",
    "email": "ahmed.ali@example.com",
    "preferred_language": "ar"
  }
  ```

#### 5. Logout
- **Endpoint:** `POST /api/method/ain_motabaq.api.v1.auth.logout`
- **Auth:** `Bearer <TOKEN>`
- **Response (`200 OK`):**
  ```json
  {
    "message": {
      "success": true,
      "code": "OK",
      "message": "Logged out successfully.",
      "data": {
        "revoked": true
      }
    }
  }
  ```

---

### 5.2 Products Catalog (`ain_motabaq.api.v1.products`)

#### 1. Barcode Lookup (The Primary Scanning Operation)
- **Endpoint:** `GET /api/method/ain_motabaq.api.v1.products.lookup?barcode={barcode}`
- **Auth:** Public / Bearer
- **Query Parameter:** `barcode` (string, EAN/GTIN)

**Case A: Product Found in Registry (`200 OK`)**
```json
{
  "message": {
    "success": true,
    "code": "OK",
    "message": "Lookup completed.",
    "data": {
      "status": "FOUND",
      "found": true,
      "product": {
        "barcode": "6281001234567",
        "product_name_ar": "عصير تفاح طبيعي مطابق",
        "product_name_en": "Natural Apple Juice",
        "brand": "الواحة",
        "manufacturer_name": "",
        "country_of_origin": "",
        "conformity_status": "CONFORMING",
        "is_conforming": true,
        "status_label_ar": "مطابق للمواصفات القياسية المعتمدة",
        "standard_specification": "YSMO-2024-88",
        "certificate_number": "CERT-2024-9912",
        "certificate_issue_date": null,
        "certificate_expiry_date": null,
        "organization_notes": "",
        "description": "",
        "image": ""
      }
    }
  }
}
```

**Case B: Product Not in Registry (`200 OK`)**
```json
{
  "message": {
    "success": true,
    "code": "OK",
    "message": "Lookup completed.",
    "data": {
      "status": "NOT_FOUND",
      "found": false,
      "message": "المنتج غير مسجل في قاعدة بيانات هيئة المواصفات والمقاييس وضبط الجودة.",
      "barcode": "9999999999999",
      "conformity_status": "NOT_REGISTERED",
      "is_conforming": false
    }
  }
}
```

#### 2. Search Products
- **Endpoint:** `GET /api/method/ain_motabaq.api.v1.products.search?query={query}&page=1&page_length=20`
- **Auth:** Public / Bearer

#### 3. Product Alerts / Recalls
- **Endpoint:** `GET /api/method/ain_motabaq.api.v1.products.get_alerts?page=1&page_length=20`
- **Auth:** Public / Bearer

---

### 5.3 Reports (`ain_motabaq.api.v1.reports`)

#### 1. Submit Report
- **Endpoint:** `POST /api/method/ain_motabaq.api.v1.reports.create`  
  *(Alias: `POST /api/method/ain_motabaq.api.v1.reports.submit`)*
- **Auth:** `Bearer <TOKEN>`
- **Header:** `Idempotency-Key: <UUID>`
- **Request Body:**
  ```json
  {
    "report_category": "NON_CONFORMING",
    "subject": "سلعة مخالفة للمواصفات",
    "description": "تم العثور على منتج بدون تاريخ صلاحية أو بيانات الشركة في المتجر.",
    "product_barcode": "6281001234567",
    "product_name": "عصير تفاح بدون ملصق",
    "store_name": "سوبرماركت الأمل",
    "location_address": "شارع الزبيري، صنعاء",
    "latitude": 15.3547,
    "longitude": 44.2065
  }
  ```
  *(Accepted categories: `EXPIRED_PRODUCT`, `COUNTERFEIT`, `NON_CONFORMING`, `DAMAGED_PACKAGING`, `UNAUTHORIZED_FACILITY`, `PRICE_FRAUD`, `OTHER`)*
- **Response (`201 CREATED`):**
  ```json
  {
    "message": {
      "success": true,
      "code": "REPORT_CREATED",
      "message": "Report submitted successfully.",
      "data": {
        "success": true,
        "report_id": "REP-2026-00067",
        "status": "SUBMITTED",
        "creation": "2026-11-23 20:58:04.923462"
      }
    }
  }
  ```

#### 2. List Reports
- **Endpoint:** `GET /api/method/ain_motabaq.api.v1.reports.get_my_reports_list?page=1&page_length=20`  
  *(Alias: `GET /api/method/ain_motabaq.api.v1.reports.list_reports`)*
- **Auth:** `Bearer <TOKEN>`

#### 3. Get Report Details
- **Endpoint:** `GET /api/method/ain_motabaq.api.v1.reports.get_details?report_id=REP-2026-00067`
- **Auth:** `Bearer <TOKEN>`

---

### 5.4 Complaints (`ain_motabaq.api.v1.complaints`)

#### 1. Submit Complaint (Reconciled: All Fields Captured)
The backend accepts both canonical fields and Version 2 fields without discarding anything:

- **Endpoint:** `POST /api/method/ain_motabaq.api.v1.complaints.create`  
  *(Alias: `POST /api/method/ain_motabaq.api.v1.complaints.submit`)*
- **Auth:** `Bearer <TOKEN>`
- **Header:** `Idempotency-Key: <UUID>`
- **Request Body:**
  ```json
  {
    "complaint_category": "POOR_SERVICE",
    "facility_name": "مركز خدمة العملاء",
    "description": "تأخر غير مبرر في تقديم الخدمة",
    "invoice_number": "INV-2026-0881",
    "transaction_amount": "15000",
    "preferred_resolution": "إعادة الفحص الميداني"
  }
  ```
  *(Accepted categories / types: `DEFECTIVE_PRODUCT`, `COMMERCIAL_FRAUD`, `WARRANTY_DENIAL`, `POOR_SERVICE`, `UNSAFE_PRODUCT`, `OTHER`)*  
  *(Field aliases accepted: `complaint_type` for `complaint_category`, `store_name` / `establishment_name` for `facility_name`, `incident_details` for `description`)*
- **Response (`201 CREATED`):**
  ```json
  {
    "message": {
      "success": true,
      "code": "COMPLAINT_CREATED",
      "message": "Complaint submitted successfully.",
      "data": {
        "success": true,
        "complaint_id": "CMP-2026-00052",
        "status": "SUBMITTED",
        "creation": "2026-11-23 20:58:15.622476"
      }
    }
  }
  ```

#### 2. List Complaints
- **Endpoint:** `GET /api/method/ain_motabaq.api.v1.complaints.get_my_complaints_list?page=1&page_length=20`  
  *(Alias: `GET /api/method/ain_motabaq.api.v1.complaints.list_complaints`)*
- **Auth:** `Bearer <TOKEN>`

#### 3. Get Complaint Details
- **Endpoint:** `GET /api/method/ain_motabaq.api.v1.complaints.get_details?complaint_id=CMP-2026-00052`
- **Auth:** `Bearer <TOKEN>`

---

### 5.5 Saved Products / Favorites (`ain_motabaq.api.v1.saved_products`)

#### 1. Add to Saved Products
- **Endpoint:** `POST /api/method/ain_motabaq.api.v1.saved_products.add`  
  *(Alias: `POST /api/method/ain_motabaq.api.v1.saved_products.save`)*
- **Auth:** `Bearer <TOKEN>`
- **Request Body:**
  ```json
  {
    "barcode": "6281001234567",
    "user_notes": "السلعة المفضلة"
  }
  ```
  *(Also accepts `product_barcode` and `notes`)*
- **Response (`201 CREATED`):**
  ```json
  {
    "message": {
      "success": true,
      "code": "OK",
      "message": "Product saved successfully.",
      "data": {
        "saved_id": "SP-00012",
        "saved_at": "2026-11-23 20:59:00"
      }
    }
  }
  ```

#### 2. List Saved Products
- **Endpoint:** `GET /api/method/ain_motabaq.api.v1.saved_products.list_saved?page=1&page_length=20`
- **Auth:** `Bearer <TOKEN>`

#### 3. Remove Saved Product
- **Endpoint:** `POST /api/method/ain_motabaq.api.v1.saved_products.remove`
- **Auth:** `Bearer <TOKEN>`
- **Request Body:**
  ```json
  {
    "barcode": "6281001234567"
  }
  ```

---

### 5.6 File Uploads (`ain_motabaq.api.v1.files`)

Supports both **Multipart** and **Base64 JSON**:

- **Endpoint:** `POST /api/method/ain_motabaq.api.v1.files.upload`
- **Auth:** `Bearer <TOKEN>`
- **Header:** `Idempotency-Key: <UUID>`

**Option A (Multipart / Form-Data):**
- `file`: (Binary data)
- `doctype`: `"Ain Motabaq Report"` or `"Ain Motabaq Complaint"` or `"Ain Motabaq User Profile"`
- `docname`: Target document name (e.g. `REP-2026-00067`)

**Option B (Base64 JSON Payload):**
```json
{
  "file_name": "evidence.png",
  "content": "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJ...",
  "doctype": "Ain Motabaq Report",
  "docname": "REP-2026-00067"
}
```

- **Response (`201 CREATED`):**
  ```json
  {
    "message": {
      "success": true,
      "code": "FILE_UPLOADED",
      "message": "File uploaded and attached successfully.",
      "data": {
        "file_url": "/private/files/evidence.png",
        "file_name": "evidence.png",
        "attached_to_doctype": "Ain Motabaq Report",
        "attached_to_name": "REP-2026-00067",
        "success": true
      }
    }
  }
  ```

---

### 5.7 Bidirectional Cursor Synchronization (`ain_motabaq.api.v1.sync`)

For offline-first Android SQLite (Room) synchronization:

- **Endpoint:** `GET /api/method/ain_motabaq.api.v1.sync.pull_changes`
- **Auth:** `Bearer <TOKEN>`
- **Query Parameters:**
  - `cursor`: Continuation cursor (`modified::name`). Omit on initial sync.
  - `last_sync_timestamp`: Datetime string (`YYYY-MM-DD HH:MM:SS`). Alternative to cursor.
  - `limit`: Batch limit (default 50, max 100).
  - `include_products`: `1` to include catalog changes, `0` for user records only.

- **Response (`200 OK` - Reconciled Dual Structure):**
  ```json
  {
    "message": {
      "success": true,
      "code": "SYNC_SUCCESS",
      "data": {
        "server_time": "2026-11-23T20:58:30.123456",
        "next_cursor": "2026-11-23 20:58:04.923462::REP-2026-00067",
        "has_more": false,
        "reports": [ ... ],
        "complaints": [ ... ],
        "notifications": [ ... ],
        "saved_products": [ ... ],
        "products": [ ... ],
        "changes": {
          "reports": [ ... ],
          "complaints": [ ... ],
          "notifications": [ ... ],
          "saved_products": [ ... ],
          "products": [ ... ]
        }
      }
    }
  }
  ```

#### How the Android Client Must Advance the Cursor
1. The app calls `pull_changes(cursor = localLastCursor)`.
2. Inside a Room database transaction, it inserts/updates the returned `reports`, `complaints`, etc.
3. **Only after** the Room transaction commits successfully, update the stored `localLastCursor = response.data.next_cursor`.
4. If `response.data.has_more == true`, immediately fetch the next batch with `cursor = localLastCursor`.

---

### 5.8 System Status (`ain_motabaq.api.v1.system`)

- **Endpoint:** `GET /api/method/ain_motabaq.api.v1.system.health`
- **Auth:** Public
- **Response (`200 OK`):**
  ```json
  {
    "message": {
      "success": true,
      "code": "OK",
      "message": "Ain Motabaq API is healthy and operational.",
      "data": {
        "status": "healthy",
        "service": "ain_motabaq",
        "version": "1.0.0"
      }
    }
  }
  ```

---

## 6. Kotlin / Android Retrofit Implementation Reference

```kotlin
package com.ysmo.motabaq.network

import retrofit2.Response
import retrofit2.http.*

interface AinMotabaqDirectApi {

    // 1. Barcode Lookup (Fixes HTTP 400 Farabi Gateway Error)
    @GET("api/method/ain_motabaq.api.v1.products.lookup")
    suspend fun lookupProduct(
        @Query("barcode") barcode: String
    ): Response<FrappeEnvelope<ProductLookupDto>>

    // 2. Auth: Request OTP
    @POST("api/method/ain_motabaq.api.v1.auth.request_otp")
    suspend fun requestOtp(
        @Body request: OtpRequestDto
    ): Response<FrappeEnvelope<OtpResponseDto>>

    // 3. Auth: Verify OTP (Accepts Version 2 challenge_id or Version 1 mobile_number)
    @POST("api/method/ain_motabaq.api.v1.auth.verify_otp")
    suspend fun verifyOtp(
        @Body request: VerifyOtpRequestDto
    ): Response<FrappeEnvelope<AuthSessionDto>>

    // 4. Reports: Submit Report
    @POST("api/method/ain_motabaq.api.v1.reports.create")
    suspend fun submitReport(
        @Header("Authorization") bearerToken: String,
        @Header("Idempotency-Key") idempotencyKey: String,
        @Body report: ReportSubmissionDto
    ): Response<FrappeEnvelope<ReportCreatedDto>>

    // 5. Complaints: Submit Complaint
    @POST("api/method/ain_motabaq.api.v1.complaints.create")
    suspend fun submitComplaint(
        @Header("Authorization") bearerToken: String,
        @Header("Idempotency-Key") idempotencyKey: String,
        @Body complaint: ComplaintSubmissionDto
    ): Response<FrappeEnvelope<ComplaintCreatedDto>>

    // 6. Incremental Pull Changes
    @GET("api/method/ain_motabaq.api.v1.sync.pull_changes")
    suspend fun pullChanges(
        @Header("Authorization") bearerToken: String,
        @Query("cursor") cursor: String?,
        @Query("last_sync_timestamp") lastSyncTimestamp: String? = null,
        @Query("limit") limit: Int = 50,
        @Query("include_products") includeProducts: Int = 1
    ): Response<FrappeEnvelope<SyncPullDto>>

    // 7. System Health
    @GET("api/method/ain_motabaq.api.v1.system.health")
    suspend fun checkHealth(): Response<FrappeEnvelope<HealthDto>>
}

// Frappe Generic Response Wrapper
data class FrappeEnvelope<T>(
    val message: ApiResponse<T>
)

data class ApiResponse<T>(
    val success: Boolean,
    val code: String,
    val message: String,
    val data: T?
)

// Data Transfer Objects (DTOs)
data class ProductLookupDto(
    val status: String, // "FOUND", "NOT_FOUND", "INSUFFICIENT_DATA"
    val found: Boolean,
    val message: String? = null,
    val barcode: String? = null,
    val conformity_status: String? = null,
    val is_conforming: Boolean = false,
    val product: ProductDetailsDto? = null
)

data class ProductDetailsDto(
    val barcode: String,
    val product_name_ar: String,
    val product_name_en: String?,
    val brand: String?,
    val manufacturer_name: String?,
    val country_of_origin: String?,
    val conformity_status: String,
    val is_conforming: Boolean,
    val status_label_ar: String,
    val standard_specification: String?,
    val certificate_number: String?,
    val certificate_issue_date: String?,
    val certificate_expiry_date: String?,
    val organization_notes: String?,
    val description: String?,
    val image: String?
)

data class OtpRequestDto(
    val mobile_number: String,
    val purpose: String = "LOGIN"
)

data class OtpResponseDto(
    val challenge_id: String,
    val expires_at: String,
    val cooldown_seconds: Int
)

data class VerifyOtpRequestDto(
    val challenge_id: String? = null,
    val otp_code: String? = null,
    val mobile_number: String? = null,
    val otp: String? = null,
    val full_name: String? = null,
    val email: String? = null,
    val purpose: String = "LOGIN"
)

data class AuthSessionDto(
    val token: String,
    val expires_at: String,
    val profile: UserProfileDto
)

data class UserProfileDto(
    val name: String,
    val mobile_number: String,
    val full_name: String?,
    val email: String?,
    val status: String,
    val preferred_language: String
)

data class ReportSubmissionDto(
    val report_category: String,
    val subject: String,
    val description: String,
    val product_barcode: String? = null,
    val product_name: String? = null,
    val store_name: String? = null,
    val location_address: String? = null,
    val latitude: Double? = null,
    val longitude: Double? = null
)

data class ReportCreatedDto(
    val success: Boolean,
    val report_id: String,
    val status: String,
    val creation: String
)

data class ComplaintSubmissionDto(
    val complaint_category: String,
    val facility_name: String,
    val description: String,
    val invoice_number: String? = null,
    val transaction_amount: String? = null,
    val preferred_resolution: String? = null
)

data class ComplaintCreatedDto(
    val success: Boolean,
    val complaint_id: String,
    val status: String,
    val creation: String
)

data class SyncPullDto(
    val server_time: String,
    val next_cursor: String?,
    val has_more: Boolean,
    val reports: List<Map<String, Any?>> = emptyList(),
    val complaints: List<Map<String, Any?>> = emptyList(),
    val notifications: List<Map<String, Any?>> = emptyList(),
    val saved_products: List<Map<String, Any?>> = emptyList(),
    val products: List<Map<String, Any?>> = emptyList(),
    val changes: SyncChangesDto? = null
)

data class SyncChangesDto(
    val reports: List<Map<String, Any?>>,
    val complaints: List<Map<String, Any?>>,
    val notifications: List<Map<String, Any?>>,
    val saved_products: List<Map<String, Any?>>,
    val products: List<Map<String, Any?>>
)

data class HealthDto(
    val status: String,
    val service: String,
    val version: String
)
```

---

## 7. Android Developer Migration Checklist

To migrate successfully from the failing gateway to the direct Farabi backend:

1. **Base URL Configuration:**
   - In `RetrofitClient` or `SystemSettingsEntity.kt`, set Base URL to:
     ```text
     http://192.168.71.128/
     ```
2. **Clear Obsolete Headers:**
   - Remove `X-API-CLIENT` and `X-API-SECRET` interceptors completely.
3. **Remove `route_key` Parameters:**
   - Remove query parameter `route_key=...` from all HTTP calls.
4. **Endpoint Path Mapping:**
   - Barcode lookup: `GET api/method/ain_motabaq.api.v1.products.lookup?barcode={barcode}`
   - OTP request: `POST api/method/ain_motabaq.api.v1.auth.request_otp`
   - OTP verify: `POST api/method/ain_motabaq.api.v1.auth.verify_otp`
   - Report submission: `POST api/method/ain_motabaq.api.v1.reports.create`
   - Complaint submission: `POST api/method/ain_motabaq.api.v1.complaints.create`
   - Offline sync: `GET api/method/ain_motabaq.api.v1.sync.pull_changes?cursor={cursor}`
5. **Response Extraction:**
   - Access the returned payload via `response.body().message.data`.
