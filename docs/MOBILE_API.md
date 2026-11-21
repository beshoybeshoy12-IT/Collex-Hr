# Collex HR — دليل ربط تطبيق الموبايل (Mobile API Guide)

الدليل ده لمطوّر تطبيق الموبايل (Flutter / React Native / Native). كل اللي التطبيق محتاجه موجود تحت `/api/v1/`،
ومعظمه تحت `/api/v1/me/` (بيانات الموظف نفسه بس).

- التوثيق التفاعلي الكامل (Swagger): `http://<server>/api/docs/`
- ملف OpenAPI (لتوليد كود الـ client تلقائياً): `http://<server>/api/schema/`

---

## 1. أساسيات

| البند | القيمة |
|---|---|
| Base URL | `https://<your-domain>/api/v1` |
| التوثيق | JWT — هيدر `Authorization: Bearer <access>` |
| مدة الـ access token | 30 دقيقة |
| مدة الـ refresh token | 7 أيام (بيتجدد مع كل refresh — **احفظ الجديد دايماً**) |
| التوقيت | كل التواريخ ISO-8601 بتوقيت القاهرة (`+03:00` / `+02:00`) |
| الأرقام العشرية | بترجع **نصوص** `"12.50"` — حوّلها لـ number في التطبيق |
| الترقيم (pagination) | `?page=2&page_size=25` ← `{count, next, previous, results}` |

### شكل الأخطاء (موحّد في كل الـ API)

```json
{
  "success": false,
  "detail": "You are not inside the company premises. You are 1120 m away from the nearest site.",
  "error": {
    "code": "OUTSIDE_GEOFENCE",
    "message": "You are not inside the company premises. …",
    "details": { "...": "..." }
  }
}
```

اعرض `detail` للمستخدم، واستخدم `error.code` في منطق التطبيق.

### الاستجابات الناجحة

- الـ endpoints "العادية" (list/retrieve) بترجع الـ object مباشرة أو `{count, results}`.
- الـ endpoints المخصصة (actions) بترجع `{ "success": true, "message": "...", "data": {...} }`.

### نسخة التطبيق

`GET /health/` (بدون توثيق) بيرجع:

```json
{ "status": "ok", "min_mobile_version": "1.0.0", "server_time": "...", "time_zone": "Africa/Cairo", "time_format": "24h" }
```

لو نسخة التطبيق أقل من `min_mobile_version` اطلب من المستخدم يحدّث. ويمكن استخدام `server_time` لاكتشاف إن ساعة الموبايل متلاعب فيها.

`time_format` هو صيغة الوقت اللي الشركة اختارتها: `"24h"` (14:30) أو `"12h"` (2:30 م). اعرض كل الأوقات بيها، وخلي منتقي الوقت 12 أو 24 ساعة حسبها. القيم اللي بتتبعت للسيرفر دايماً بصيغة 24 ساعة (`"14:30"`). الإعداد بيتغير من الويب (`GET/PATCH /settings/`، والتعديل محتاج صلاحية `organization.manage`).

---

## 2. تسجيل الدخول والجلسة

### Login

> التطبيق **ما يبعتش** `client: "web"` (ده خاص بلوحة التحكم). ما تعرضش للموظف أي رابط أو ذكر للوحة الويب، وتجاهل `link` في الإشعارات لو وصل (بيبقى فاضي لحسابات الموظفين).
`POST /auth/login/`

خانة `email` بتقبل **الإيميل أو رقم الموبايل أو كود الموظف**. الموبايل بأي شكل (`01001234567` أو `+20 100 123 4567`)، والكود والإيميل من غير فرق بين الحروف الكبيرة والصغيرة. الإيميل اختياري للموظفين، فممكن `user.email` يرجع `null`.
```json
{ "email": "ahmed@company.com", "password": "••••••••" }
```
الرد:
```json
{
  "access": "eyJ...", "refresh": "eyJ...",
  "user": {
    "id": "…", "email": "…", "full_name": "Ahmed Hassan", "role": "EMPLOYEE",
    "must_change_password": false, "preferred_language": "ar",
    "employee_id": "uuid-of-employee", "employee_code": "EMP-0004"
  }
}
```
- لو `must_change_password = true` → حوّل المستخدم فوراً لشاشة تغيير كلمة المرور.
- `role` بيحدد هل تظهر شاشات المدير (`DEPT_MANAGER`, `HR_MANAGER`, `SUPER_ADMIN`).
- محدود بـ 10 محاولات/دقيقة (الرد 429 لو زاد).

### Refresh
`POST /auth/token/refresh/` → `{ "refresh": "…" }` ← `{ "access": "…", "refresh": "…" }`
لو رجع 401 → الجلسة انتهت، رجّع المستخدم لشاشة الدخول.

### Logout
`POST /auth/logout/`
```json
{ "refresh": "…", "device_id": "…" }
```
بيلغي الـ refresh token وبيوقف الإشعارات على الجهاز ده.

### نسيت كلمة المرور (OTP بالإيميل)
1. `POST /auth/forgot-password/` → `{ "email": "…" }` (الإيميل أو الموبايل أو الكود؛ دايماً 200). الكود بيتبعت على إيميل الحساب، ولو الحساب ملوش إيميل مفيش حاجة بتتبعت، والموظف ياخد كلمة مرور مؤقتة من HR.
2. `POST /auth/reset-password/` → `{ "email": "…", "code": "123456", "new_password": "…" }`
   - الكود صالح 10 دقائق و5 محاولات. الخطأ: `error.code = "INVALID_OTP"`.

### تغيير كلمة المرور
`POST /auth/change-password/` → `{ "old_password": "…", "new_password": "…" }`
الرد فيه `data.access` و `data.refresh` جداد (الأجهزة التانية بتتعمل لها logout) — **استبدل التوكنز المحفوظة**.

### الدخول بالبصمة / Face ID
ده بيتعمل جوه التطبيق: احفظ الـ refresh token في الـ Secure Storage (Keychain / Keystore) واقفله ببصمة الجهاز.
مفيش endpoint إضافي مطلوب.

---

## 3. تسجيل الجهاز (Device Binding) — إجباري قبل البصمة

بعد كل login، ولما الـ FCM token يتغيّر:

`POST /me/devices/register/`
```json
{
  "device_id": "stable-install-id",
  "platform": "ANDROID",           // ANDROID | IOS
  "device_model": "Samsung A54",
  "os_version": "Android 14",
  "app_version": "1.0.0",
  "fcm_token": "firebase-registration-token"
}
```
الرد: الجهاز وحالته `status`:

| status | المعنى |
|---|---|
| `APPROVED` | يقدر يبصم |
| `PENDING` | مستني موافقة HR (اعرض رسالة للموظف) |
| `BLOCKED` | محظور |

- **أول جهاز للموظف بيتعتمد تلقائياً**. أي جهاز تاني بيستنى موافقة HR (بيوصلهم إشعار).
- لو نفس الموبايل متسجل لموظف تاني، مش بيتعتمد تلقائياً (منع البصمة لزميل).
- `device_id`: ولّده مرة واحدة عند أول تشغيل واحفظه (UUID في Secure Storage)، أو استخدم `ANDROID_ID` / `identifierForVendor`.

`GET /me/devices/` — أجهزة الموظف وحالتها.

---

## 4. الحضور والانصراف من الموبايل

### قبل البصمة: حالة اليوم
`GET /me/attendance/today/` (أو جزء `today` في `GET /me/home/`)
```json
{
  "date": "2026-10-12",
  "is_working_day": true,
  "holiday": null,
  "on_leave": null,
  "on_mission": false,
  "work_from_home": false,
  "shift": { "name": "Day shift", "start": "2026-10-12T09:00:00+03:00", "end": "2026-10-12T17:00:00+03:00", "grace_minutes": 15 },
  "record": { "...": "سجل اليوم أو null" },
  "checked_in": false,
  "checked_out": false,
  "can_check_in": true,
  "can_check_out": false,
  "remote_punch_allowed": false
}
```
استخدم `can_check_in` / `can_check_out` لتحديد الزرار الظاهر.

### أماكن العمل المسموحة (للخريطة)
`GET /me/work-locations/`
```json
{ "data": { "remote_punch_allowed": false,
  "locations": [ { "id": "…", "name": "HQ", "latitude": "30.044420", "longitude": "31.235712", "radius_meters": 150, "wifi_bssids": [] } ] } }
```
اعرض دايرة النطاق على الخريطة، واحسب المسافة محلياً لتنبيه الموظف **قبل** ما يضغط (السيرفر هو اللي بيقرر في الآخر).

### البصمة
- `POST /me/attendance/check-in/`
- `POST /me/attendance/check-out/`

```json
{
  "device_id": "stable-install-id",
  "latitude": 30.04461,
  "longitude": 31.23570,
  "accuracy": 12.5,
  "is_mock_location": false,
  "wifi_bssid": "aa:bb:cc:dd:ee:ff",
  "note": ""
}
```
- لو الشركة مفعّلة السيلفي (`MOBILE_REQUIRE_SELFIE=True`) ابعت الطلب `multipart/form-data` ومعاه `selfie` (صورة).
- `is_mock_location`: على أندرويد من `Location.isMock()` / `isFromMockProvider()` — **لازم تبعتها**.
- `wifi_bssid` اختياري (لو الموبايل متوصل بواي فاي الشركة بيعتبر داخل الموقع حتى لو الـ GPS ضعيف). على iOS محتاج صلاحية خاصة. ابعته بس لو متاح.
- الضغط مرتين في أقل من 60 ثانية بيرجّع نفس البصمة (مش بيعمل خطأ).

**الرد الناجح:**
```json
{ "success": true, "message": "Checked in.",
  "data": { "punch": { "result": "ACCEPTED", "location_name": "HQ", "distance_meters": 41.3, "...": "..." },
            "today": { "...نفس شكل today..." } } }
```

**أكواد الرفض (`error.code`):**

| الكود | المعنى / اللي يظهر للموظف |
|---|---|
| `DEVICE_NOT_REGISTERED` | الجهاز مش متسجل — نادِ `/me/devices/register/` |
| `DEVICE_NOT_APPROVED` | الجهاز مستني موافقة HR |
| `DEVICE_BLOCKED` | الجهاز محظور |
| `EMPLOYEE_INACTIVE` | حالة الموظف لا تسمح بالبصمة |
| `EMPLOYEE_SUSPENDED` | الموظف موقوف عن العمل (وقف احتياطي أو إيقاف) |
| `MOCK_LOCATION` | تم اكتشاف GPS وهمي |
| `LOCATION_REQUIRED` | لازم تفعّل الـ GPS |
| `LOW_ACCURACY` | دقة الموقع ضعيفة (أكثر من 100 متر) — جرّب في مكان مفتوح |
| `OUTSIDE_GEOFENCE` | خارج نطاق الشركة (الرسالة فيها المسافة) |
| `NO_WORK_LOCATION` | مفيش مواقع عمل متسجلة — كلّم HR |
| `SELFIE_REQUIRED` | السيلفي مطلوب |
| `ALREADY_CHECKED_IN` | مسجّل حضور بالفعل |
| `ALREADY_CHECKED_OUT` | مسجّل انصراف بالفعل |
| `NO_CHECK_IN` | انصراف من غير حضور |

كل محاولة (مقبولة أو مرفوضة) بتتسجل وبيشوفها المدير و HR.

> **ملاحظة:** لو الموظف سجّل انصراف ورجع تاني نفس اليوم، `check-in` تاني مسموح، والفترة اللي بره بتتحسب استراحة.
> الوردية الليلية (مثلاً 10 م – 6 ص) مدعومة: انصراف الصبح بيتسجل على يوم الوردية.

### سجل الحضور والملخص
- `GET /me/attendance/?from_date=2026-10-01&to_date=2026-10-31` — سجلات يومية (status, first_check_in, last_check_out, late_entry_minutes, overtime_hours, breaks…)
- `GET /me/attendance/summary/?year=2026&month=10` — ملخص الشهر:
  `working_days, present_days, late_days, absent_days, half_days, paid_leave_days, unpaid_leave_days, mission_days, late_count, total_late_minutes, total_work_hours, total_overtime_hours`
- `GET /me/attendance/punches/` — محاولات البصمة من الموبايل (وسبب الرفض).

قيم `status`: `PRESENT, LATE, ABSENT, HALF_DAY, ON_LEAVE, ON_MISSION, HOLIDAY, WEEKEND`.

### جدول ورديّاتي
`GET /me/schedule/?from=2026-10-12&to=2026-10-25` (الافتراضي: النهارده + 13 يوم، وأقصى حاجة 62 يوم)

HR يقدر يغيّر وردية موظف أو قسم كامل لفترة معينة، زي مواعيد رمضان أو التناوب أو وردية ليلية مؤقتة. الـ endpoint ده بيرجّع الوردية الفعلية لكل يوم:
```json
{"success": true, "data": [
  {"date": "2026-10-14", "weekday": 2, "is_working_day": true, "is_weekend": false,
   "holiday": null, "on_leave": null, "on_mission": null,
   "shift": {"id": "…", "name": "Evening shift", "start": "2026-10-14T14:00:00+03:00",
             "end": "2026-10-14T22:00:00+03:00", "crosses_midnight": false}}
]}
```
`weekday`: من 0 (الاتنين) لـ 6 (الحد). ووردية النهارده موجودة كمان في `/me/home/` تحت `today.shift`، ومحسوبة على الجدول ده.

---

## 5. الشاشة الرئيسية — طلب واحد

`GET /me/home/`
```json
{ "data": {
  "today": { "...": "حالة اليوم" },
  "month_summary": { "...": "ملخص الشهر" },
  "leave_balances": [ { "leave_type_name": "Annual Leave", "total_remaining": "18.0", "pending_days": "2.0", "...": "" } ],
  "pending_requests": 1,
  "unread_notifications": 3,
  "announcements": [ { "title": "…", "body": "…", "is_read": false } ],
  "next_holiday": { "name": "Armed Forces Day", "date": "2026-10-06" },
  "celebrations": [ { "type": "birthday", "employee_name": "…", "date": "…" } ],
  "approvals_waiting": { "leaves": 2, "requests": 1 }   // للمديرين فقط، وإلا null
} }
```

---

## 6. الإجازات

| العملية | الطلب |
|---|---|
| أنواع الإجازات | `GET /leaves/types/` |
| الأرصدة | `GET /me/leave-balances/?year=2026` |
| طلباتي | `GET /me/leaves/` |
| طلب جديد | `POST /leaves/requests/` |
| إلغاء | `POST /leaves/requests/{id}/cancel/` |

طلب جديد:
```json
{ "leave_type": "uuid", "start_date": "2026-11-01", "end_date": "2026-11-03", "is_half_day": false, "reason": "Family trip" }
```
- **عدد الأيام بيتحسب في السيرفر** (من غير الويك إند والإجازات الرسمية) — متبعتش `total_days`.
- لو النوع `requires_attachment` ابعت `multipart/form-data` ومعاه `attachment`.
- أخطاء شائعة: `INSUFFICIENT_LEAVE_BALANCE`، تداخل مع طلب تاني، فترة كلها إجازات، إخطار مسبق غير كافٍ.
- `can_cancel` في كل طلب بيقولك تظهر زرار الإلغاء ولا لأ.

الحالات: `PENDING → MANAGER_APPROVED → APPROVED` أو `REJECTED` / `CANCELLED`.

---

## 7. الطلبات (أذونات، مأموريات، تصحيح بصمة، سلف، زيادة مرتب، شهادات)

| العملية | الطلب |
|---|---|
| الأنواع | `GET /requests/types/` |
| طلباتي | `GET /me/requests/?request_type=PERMISSION` |
| طلب جديد | `POST /requests/` |
| إلغاء | `POST /requests/{id}/cancel/` |
| نموذج الطلب PDF | `GET /requests/{id}/pdf/?lang=ar` |
| نموذج فاضي للطباعة | `GET /requests/blank-form/?request_type=PERMISSION&lang=ar` |

`request_type` والحقول المطلوبة لكل نوع:

| النوع | الحقول | بيتعتمد من |
|---|---|---|
| `PERMISSION` إذن | `permission_kind` (`LATE_ARRIVAL`/`EARLY_LEAVE`/`MID_DAY`), `start_date`, `from_time`, `to_time` | المدير (نهائي) |
| `MISSION` مأمورية | `start_date`, `end_date`, `destination` | المدير (نهائي) |
| `WORK_FROM_HOME` | `start_date`, `end_date` | المدير (نهائي) |
| `ATTENDANCE_CORRECTION` تصحيح بصمة | `start_date`, `corrected_check_in` و/أو `corrected_check_out` (datetime), `reason` | المدير ثم HR |
| `SALARY_ADVANCE` سلفة | `amount`, `installments`, `reason` | HR |
| `SALARY_INCREASE` زيادة مرتب | `amount` (قيمة الزيادة الشهرية), `start_date` (تبدأ من، غالبًا أول الشهر الجاي), `reason` | المدير ثم HR (لازم يكون معاه صلاحية إدارة الرواتب) |
| `SALARY_CERTIFICATE` شهادة مفردات | `addressed_to` (اختياري) | HR |
| `EXPERIENCE_LETTER` شهادة خبرة | `addressed_to` (اختياري) | HR |
| `OTHER` | `reason` | المدير ثم HR |

أمثلة:
```json
{ "request_type": "PERMISSION", "permission_kind": "LATE_ARRIVAL", "start_date": "2026-10-12", "from_time": "09:00", "to_time": "10:30", "reason": "Doctor" }
{ "request_type": "ATTENDANCE_CORRECTION", "start_date": "2026-10-11", "corrected_check_out": "2026-10-11T17:05:00+03:00", "reason": "Forgot to punch out" }
{ "request_type": "SALARY_ADVANCE", "amount": "3000", "installments": 3, "reason": "Emergency" }
```

اللي بيحصل تلقائياً بعد الاعتماد:
- **إذن**: دقائق الإذن بتتخصم من التأخير / الانصراف المبكر في اليوم ده.
- **مأمورية**: الأيام بتتسجل `ON_MISSION` ومش بتتحسب غياب.
- **عمل من المنزل**: الموظف يقدر يبصم من أي مكان في الأيام دي.
- **تصحيح بصمة**: سجل اليوم بيتعدل وبيتحسب من جديد.
- **سلفة**: بتتعمل أقساط بتتخصم من المرتب ابتداءً من الشهر الجاي (`GET /me/loans/`).
- **زيادة مرتب**: المرتب الأساسي بيزيد بالقيمة دي ابتداءً من شهر `start_date`. وقبل الاعتماد، `current_salary` بيرجّع المرتب الحالي علشان تعرض "الحالي ← بعد الزيادة".
- **الشهادات**: ملف PDF بيتولّد تلقائياً، رابطه في `result_file`.

**نماذج PDF:** نموذج الإجازة متاح على `GET /leaves/requests/{id}/pdf/` والنموذج الفاضي على `GET /leaves/requests/blank-form/`. والنماذج دي بتتعرض بالعربي أو الإنجليزي حسب `?lang=`، ولو مفيش `lang` بتتعرض بلغة المستخدم. وفي الموبايل افتح الرابط ومعاه الـ token، واعرض الملف أو اعمله share.

**طلبات بتسجّلها الموارد البشرية:** HR يقدر يسجّل إجازة أو طلب بالنيابة عن الموظف، أو يعدّل فيه. الطلبات دي بتظهر عادي في `GET /me/leaves/` و`GET /me/requests/`، وفيها `entered_by_hr: true` و`created_by_name`، فاعرض عليها "سجّلتها الموارد البشرية". ولو HR عدّل طلب، الموظف بيوصله إشعار. والموظف نفسه مايقدرش يعدّل طلب بعد ما يبعته، لكن يقدر يلغيه ويبعته تاني (`PATCH` بيرجّع 403).

الحدود (قابلة للتعديل من السيرفر): 3 أذونات / 240 دقيقة في الشهر، 180 دقيقة للإذن الواحد، السلفة حتى مرتب شهر و12 قسط، تصحيح البصمة لحد 7 أيام فاتوا.

---

## 8. الإشعارات

### داخل التطبيق
| العملية | الطلب |
|---|---|
| القائمة | `GET /notifications/?is_read=false&category=LEAVE` |
| عدد غير المقروء | `GET /notifications/unread-count/` |
| تعليم كمقروء | `POST /notifications/{id}/mark-read/` |
| تعليم الكل | `POST /notifications/mark-all-read/` |

كل إشعار فيه `data` للتنقّل (deep link):

| `data.type` | افتح |
|---|---|
| `leave_request` | تفاصيل الإجازة `data.id` (ولو `data.action = "approve"` افتح شاشة الموافقة) |
| `hr_request` | تفاصيل الطلب `data.id` |
| `payslip` | قسيمة المرتب `data.id` |
| `attendance` | سجل اليوم (`data.date`) |
| `check_in_reminder` | شاشة البصمة |
| `announcement` | الإعلان `data.id` |
| `device` | أجهزتي |
| `document` | مستنداتي |
| `performance_review` | التقييم `data.id` |
| `asset` | عُهدي |
| `birthday` / `anniversary` | الرئيسية |

الفئات `category`: `LEAVE, REQUEST, ATTENDANCE, PAYROLL, ANNOUNCEMENT, DOCUMENT, DEVICE, PERFORMANCE, CELEBRATION, ASSET, SYSTEM`.

### Push (Firebase)
1. اعمل مشروع Firebase وضيف تطبيقات Android/iOS.
2. في السيرفر: نزّل Service Account JSON وحط مساره في `.env`:
   `FCM_CREDENTIALS_FILE=/path/to/firebase-service-account.json`
3. التطبيق يبعت `fcm_token` في `/me/devices/register/` (وكل ما يتغيّر عبر `onTokenRefresh`).
4. الـ push بيوصل بنفس `title` و `body` و `data` الموجودين في الإشعار + `notification_id`.

### الإعلانات
`GET /notifications/announcements/` و `POST /notifications/announcements/{id}/mark-read/`.

---

## 9. المرتبات والمستندات والعُهد

| الشاشة | الطلب |
|---|---|
| قسائم المرتب | `GET /me/payslips/` (بتظهر بعد اعتماد المسير بس) |
| قسيمة PDF | `GET /me/payslips/{id}/download/` (binary PDF) |
| السلف والأقساط | `GET /me/loans/` |
| مستنداتي | `GET /me/documents/` (فيها `expiry_date` و `days_to_expiry`) |
| الإجراءات الإدارية (تحقيق، جزاءات، مكافآت، إنهاء خدمة) | `GET /me/actions/` — فيها `action_type`, `status`, `reference`, `subject`, `start_date`, `end_date`, `days`, `amount`, `payroll_month`, `investigation_at` |
| خطاب الإجراء PDF | `GET /me/actions/{id}/pdf/?lang=ar` |
| عُهدي | `GET /me/assets/` |
| الإجازات الرسمية | `GET /me/holidays/?year=2026` |
| تقييمات الأداء | `GET /me/reviews/` |

---

## 10. الملف الشخصي

- `GET /me/` → `user` + `employee` + `manager` + `is_manager` + `is_hr` + `permissions`
  (`permissions` قايمة أكواد زي `team.approve` و`leaves.approve`. اعرض شاشات المدير على حسبها، مثلًا صندوق الموافقات لو فيه `team.approve` أو `leaves.approve` أو `requests.approve`.)
- `PATCH /me/` → `phone_number`, `emergency_contact`, `address`, `profile_picture` (multipart للصورة)
- `PATCH /auth/profile/` → `first_name`, `last_name`, `preferred_language` (`ar`/`en`)
- `POST /auth/profile/avatar/` (multipart، حقل `avatar`) → رفع صورة الحساب، و`DELETE` بنفس الرابط لإزالتها. السيرفر بيقص الصورة مربع 512×512 JPEG، والحد الأقصى 3 ميجا. الرد هو `user` بعد التعديل.
  `user.avatar` بيرجع في الدخول و`/me/` و`/auth/profile/`. لو المستخدم ليه ملف موظف، هي نفس `employee.profile_picture`.

---

## 11. شاشات المدير (لو `is_manager = true`)

| الشاشة | الطلب |
|---|---|
| فريقي النهارده | `GET /me/team/` → حالة كل موظف: `present / late / not_checked_in / on_leave / day_off` |
| صندوق الموافقات | `GET /me/approvals/` → `leaves[]` + `requests[]` + `counts` |
| موافقة إجازة | `POST /leaves/requests/{id}/approve/` `{ "remarks": "…" }` |
| رفض إجازة | `POST /leaves/requests/{id}/reject/` `{ "remarks": "…" }` |
| موافقة / رفض طلب | `POST /requests/{id}/approve/` و `/reject/` |
| بصمات الفريق | `GET /attendance/mobile-punches/?result=REJECTED` |
| حضور الفريق | `GET /attendance/?from_date=…&to_date=…` |
| تقييمات مطلوبة | `GET /performance/reviews/to-review/` و `POST /performance/reviews/{id}/manager-review/` |

قواعد: محدش يقدر يوافق على طلبه هو، والمدير يشوف فريقه بس (قسمه + اللي بيتبعوه مباشرة).

---

## 12. الشاشات المقترحة للتطبيق

1. **تسجيل الدخول** (+ نسيت كلمة المرور + تغيير إجباري لكلمة المرور)
2. **الرئيسية**: زرار حضور/انصراف كبير + حالة اليوم + أرصدة + إعلانات (`/me/home/`)
3. **البصمة**: خريطة + دايرة النطاق + المسافة + الدقة + زرار
4. **سجل الحضور**: تقويم شهري ملوّن بالحالة + ملخص الشهر + جدول ورديّاتي الجاية (`/me/schedule/`)
5. **الإجازات**: الأرصدة + طلب جديد + طلباتي
6. **الطلبات**: إذن / مأمورية / تصحيح بصمة / سلفة / شهادة
7. **الإشعارات** (مع deep links)
8. **المرتبات**: القسائم + تحميل PDF + السلف
9. **حسابي**: البيانات + المستندات + العُهد + الأجهزة + اللغة
10. **للمديرين**: فريقي النهارده + صندوق الموافقات

### ملاحظات أمان للتطبيق
- خزّن التوكنز في Secure Storage بس (مش SharedPreferences / AsyncStorage العادي).
- اقرأ علامة الـ mock location وابعتها دايماً. على أندرويد ممكن كمان تكشف تطبيقات الـ Fake GPS المثبّتة وتمنع البصمة.
- اطلب صلاحية الموقع "أثناء الاستخدام" بدقة عالية، واستنى قراءة دقتها أقل من 50 متر قبل ما تبعت.
- متعتمدش على ساعة الموبايل: السيرفر بيسجل وقت البصمة بتوقيته هو.
