"""
API error messages in the caller's language.

The dashboard sends `Accept-Language: ar|en` (the UI language); a request
without it (older app versions, scripts) gets English. English is what the code writes; Arabic
comes from the catalog (our messages), BUILTIN (Django / DRF / password
messages) and FIELDS (the "field: " prefix). A value inside a message (a
status, a model name …) is translated through VALUES when known.
"""
import re

from .error_catalog_ar import CATALOG


def request_language(request) -> str:
    if request is None:
        return "en"
    header = (request.META.get("HTTP_ACCEPT_LANGUAGE") or "").strip().lower()
    return "ar" if header.startswith("ar") else "en"


BUILTIN = {
    "This field is required.": "هذا الحقل مطلوب.",
    "This field may not be blank.": "لا يمكن ترك هذا الحقل فارغًا.",
    "This field may not be null.": "هذا الحقل مطلوب.",
    "This list may not be empty.": "اختر عنصرًا واحدًا على الأقل.",
    "A valid number is required.": "أدخل رقمًا صحيحًا.",
    "A valid integer is required.": "أدخل عددًا صحيحًا.",
    "Must be a valid boolean.": "قيمة غير صالحة.",
    "Not a valid string.": "قيمة غير صالحة.",
    "Enter a valid email address.": "أدخل بريدًا إلكترونيًا صحيحًا.",
    "Enter a valid URL.": "أدخل رابطًا صحيحًا.",
    "Must be a valid UUID.": "المعرّف غير صالح.",
    "Invalid value.": "قيمة غير صالحة.",
    "Not found.": "العنصر غير موجود.",
    "Authentication credentials were not provided.": "يجب تسجيل الدخول أولًا.",
    "Incorrect authentication credentials.": "بيانات الدخول غير صحيحة.",
    "Given token not valid for any token type": "انتهت الجلسة، سجّل الدخول من جديد.",
    "Token is invalid or expired": "انتهت الجلسة، سجّل الدخول من جديد.",
    "User not found": "المستخدم غير موجود.",
    "User is inactive": "هذا الحساب موقوف.",
    "No active account found with the given credentials": "بيانات الدخول أو كلمة المرور غير صحيحة.",
    "You do not have permission to perform this action.": "ليست لديك صلاحية لتنفيذ هذا الإجراء.",
    "No file was submitted.": "لم يُرفع أي ملف.",
    "The submitted file is empty.": "الملف المرفوع فارغ.",
    "Upload a valid image. The file you uploaded was either not an image or a corrupted image.": "ارفع صورة صالحة.",
    "The submitted data was not a file. Check the encoding type on the form.": "لم يُرفع ملف صالح.",
    "Malformed request.": "الطلب غير صالح.",
    "This password is too common.": "كلمة المرور شائعة جدًا.",
    "This password is entirely numeric.": "لا يجوز أن تتكون كلمة المرور من أرقام فقط.",
    "Something went wrong. Please try again.": "حدث خطأ، حاول مرة أخرى.",
    "An error occurred.": "حدث خطأ.",
    "An error occurred during payroll calculation.": "حدث خطأ أثناء حساب الرواتب.",
    "Failed to sync with biometric device.": "تعذرت المزامنة مع جهاز البصمة.",
    "Attendance record validation failed.": "بيانات سجل الحضور غير صحيحة.",
    "Insufficient leave balance.": "رصيد الإجازات غير كافٍ.",
    "Attendance punch rejected.": "رُفض تسجيل البصمة.",
}

# (English pattern, Arabic) — groups go into the Arabic {} in order
BUILTIN_PATTERNS = [
    (r"Ensure this field has no more than (\d+) characters\.", "يجب ألا يزيد هذا الحقل على {} حرفًا."),
    (r"Ensure this field has at least (\d+) characters\.", "يجب ألا يقل هذا الحقل عن {} أحرف."),
    (r"Ensure this value is greater than or equal to (.+)\.", "يجب أن تكون القيمة {} أو أكثر."),
    (r"Ensure this value is less than or equal to (.+)\.", "يجب أن تكون القيمة {} أو أقل."),
    (r"Ensure that there are no more than (\d+) digits in total\.", "يجب ألا يزيد عدد الأرقام على {}."),
    (r"Ensure that there are no more than (\d+) decimal places\.", "يجب ألا يزيد عدد الخانات العشرية على {}."),
    (r"Ensure that there are no more than (\d+) digits before the decimal point\.", "يجب ألا يزيد عدد الأرقام الصحيحة على {}."),
    (r'"(.*)" is not a valid choice\.', "«{}» ليس اختيارًا صالحًا."),
    (r'Invalid pk "(.*)" - object does not exist\.', "العنصر المحدد غير موجود."),
    (r"[“\"](.*)[”\"] is not a valid UUID\.", "المعرّف غير صالح."),
    (r"Date has wrong format\..*", "صيغة التاريخ غير صحيحة."),
    (r"Time has wrong format\..*", "صيغة الوقت غير صحيحة."),
    (r"Datetime has wrong format\..*", "صيغة التاريخ والوقت غير صحيحة."),
    (r"Expected a (?:list|dictionary) of items but got type .*", "قيمة غير صالحة."),
    (r"Expected a list of items but got type .*", "قيمة غير صالحة."),
    (r'Method "(.*)" not allowed\.', "هذا الإجراء غير مسموح."),
    (r"Request was throttled\. Expected available in (\d+) seconds?\.", "طلبات كثيرة، حاول مرة أخرى بعد {} ثانية."),
    (r"No (.*) matches the given query\.", "العنصر غير موجود."),
    (r"(.*) with this (.*) already exists\.", "هذه القيمة مسجلة من قبل."),
    (r"The fields (.*) must make a unique set\.", "هذه البيانات مسجلة من قبل."),
    (r"This password is too short\. It must contain at least (\d+) characters?\.", "كلمة المرور قصيرة؛ يجب ألا تقل عن {} أحرف."),
    (r"The password is too similar to the (.*)\.", "كلمة المرور قريبة جدًا من {}."),
]

FIELDS = {
    "name": "الاسم", "first_name": "الاسم الأول", "last_name": "اسم العائلة", "email": "البريد الإلكتروني",
    "user_email": "البريد الإلكتروني", "password": "كلمة المرور", "new_password": "كلمة المرور الجديدة",
    "old_password": "كلمة المرور الحالية", "confirm_password": "تأكيد كلمة المرور", "phone_number": "رقم الهاتف",
    "national_id": "الرقم القومي", "employee_id": "الرقم الوظيفي", "substitute": "القائم بالعمل", "url": "الرابط", "job_note": "الوظيفة أو القسم", "biometric_id": "رقم البصمة",
    "department": "القسم", "designation": "الوظيفة", "grade": "الدرجة الوظيفية", "salary_min": "الحد الأدنى للراتب", "salary_max": "الحد الأعلى للراتب", "responsibilities": "المهام والمسؤوليات", "qualifications": "المؤهلات المطلوبة", "parent": "الوحدة الأعلى",
    "head": "المدير", "kind": "النوع", "code": "الرمز", "title": "العنوان", "description": "الوصف",
    "serial_number": "الرقم التسلسلي", "serial number": "الرقم التسلسلي", "asset_tag": "الرمز",
    "category": "الفئة", "store": "المخزن", "asset": "العهدة", "employee": "الموظف", "amount": "المبلغ",
    "specs": "المواصفات", "fields": "المواصفات", "code_prefix": "بادئة الرمز", "files": "الملفات", "file": "الملف",
    "purchase_date": "تاريخ الشراء", "purchase_cost": "التكلفة", "condition": "الحالة الفنية",
    "assigned_date": "تاريخ التسليم", "returned_date": "تاريخ الإرجاع", "settled_date": "تاريخ التسوية",
    "spent_amount": "المصروف", "returned_amount": "المبلغ المردود", "shortage_resolution": "تسوية العجز",
    "shortage_reason": "السبب", "deduction_installments": "عدد الأشهر",
    "start_date": "تاريخ البداية", "end_date": "تاريخ النهاية", "date": "التاريخ", "date_of_joining": "تاريخ التعيين",
    "date_of_birth": "تاريخ الميلاد", "date_of_leaving": "تاريخ ترك العمل", "action_date": "تاريخ القرار",
    "reason": "السبب", "notes": "الملاحظات", "subject": "الموضوع", "days": "عدد الأيام",
    "termination_reason": "سبب إنهاء الخدمة", "new_designation": "الوظيفة الجديدة", "action_type": "نوع الإجراء",
    "leave_type": "نوع الإجازة", "request_type": "نوع الطلب", "from_time": "من الساعة", "to_time": "إلى الساعة",
    "check_in": "الحضور", "check_out": "الانصراف", "shift": "الوردية", "start_time": "وقت البداية",
    "end_time": "وقت النهاية", "weekend_days": "أيام العطلة", "latitude": "خط العرض", "longitude": "خط الطول",
    "role": "مستوى الوصول", "user_role": "مستوى الوصول", "access_role": "دور الصلاحيات", "permissions": "الصلاحيات",
    "base_role": "المستوى", "base_salary": "الراتب الأساسي", "installments": "عدد الأقساط",
    "effective_from": "تاريخ السريان", "apply_departments": "الوحدات", "apply_employees": "الموظفون",
    "employees": "الموظفون", "departments": "الأقسام", "avatar": "الصورة", "web_enabled": "دخول الويب",
    "is_active": "الحالة", "payroll_policy": "سياسة الرواتب", "insurable_wage": "الأجر التأميني",
    "company_name_ar": "اسم المؤسسة بالعربية", "company_name_en": "اسم المؤسسة بالإنجليزية", "logo": "الشعار",
}

VALUES = {
    "Available": "متاحة", "Assigned": "مُسلَّمة", "In Maintenance": "في الصيانة", "Retired": "مُستبعَدة",
    "Settled": "مسوّاة", "department": "هذا القسم", "job title": "هذه الوظيفة",
    "other records (e.g. administrative actions)": "سجلات أخرى (مثل الإجراءات الإدارية)",
    " Deactivate it instead.": " أوقفه بدلًا من ذلك.", "": "",
}
VALUE_PATTERNS = [(r"(\d+) employee\(s\) \(archived included\)", "{} موظف (بمن فيهم المؤرشفون)")]


def _compile(template):
    return re.compile("^" + re.escape(template).replace(r"\{\}", "(.*?)") + "$", re.S)


_OWN = [(_compile(en), ar) for en, ar in CATALOG.items() if "{}" in en]
_BUILT = [(re.compile("^" + p + "$", re.S), ar) for p, ar in BUILTIN_PATTERNS]


def _value(v):
    if v in VALUES:
        return VALUES[v]
    for p, ar in VALUE_PATTERNS:
        m = re.fullmatch(p, v)
        if m:
            return ar.format(*m.groups())
    return FIELDS.get(v, v)


def to_arabic(message: str) -> str:
    """Arabic for one English message (unchanged if unknown)."""
    text = str(message)
    if text in CATALOG:
        return CATALOG[text]
    if text in BUILTIN:
        return BUILTIN[text]
    # "field: message" (the envelope's own prefix) before the patterns, which could swallow it
    prefixed = re.fullmatch(r"([a-z][a-z0-9_]*): (.+)", text, re.S)
    if prefixed:
        field, rest = prefixed.groups()
        inner = to_arabic(rest)
        label = FIELDS.get(field)
        return f"{label}: {inner}" if label else inner
    for pattern, ar in _OWN + _BUILT:
        m = pattern.match(text)
        if m:
            groups = [_value(g) for g in m.groups()]
            return ar.format(*groups)
    return text


def translate(data, lang):
    """Every message string inside an error body (keys stay as they are)."""
    if lang != "ar":
        return data
    if isinstance(data, dict):
        return {k: translate(v, lang) for k, v in data.items()}
    if isinstance(data, list):
        return [translate(v, lang) for v in data]
    if isinstance(data, str):
        return to_arabic(data)
    return data
