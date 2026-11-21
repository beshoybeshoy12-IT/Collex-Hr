"""Monthly attendance report (PDF / Excel); the CSV stays in reports.views."""

from decimal import Decimal

from apps.core.documents import Labels, PdfDoc, date_range_label, days, xlsx
from apps.core.utils import month_bounds

# (summary key, label key) in column order
COLUMNS = [
    ("working_days", "working_days"),
    ("present_days", "present_days"),
    ("late_days", "late_days"),
    ("half_days", "half_days"),
    ("absent_days", "absent_days"),
    ("paid_leave_days", "paid_leave"),
    ("unpaid_leave_days", "unpaid_leave"),
    ("mission_days", "mission_days"),
    ("total_late_minutes", "late_minutes"),
    ("total_early_exit_minutes", "early_minutes"),
    ("total_work_hours", "work_hours"),
    ("total_overtime_hours", "overtime_hours"),
]
HOURS = {"total_work_hours", "total_overtime_hours"}


def _value(key, value):
    if key in HOURS:
        return Decimal(str(value or 0)).quantize(Decimal("0.01"))
    return days(value)


def _whole_month(first, last):
    return first.day == 1 and month_bounds(first.year, first.month)[1] == last


def attendance_stem(first, last):
    if _whole_month(first, last):
        return f"attendance_{first.year}_{first.month:02d}"
    return f"attendance_{first}_{last}"


def attendance_report(rows, first, last, lang, kind):
    """`rows`: period summaries (with employee_name / department_name). Returns (bytes, stem)."""
    t = Labels(lang)
    if _whole_month(first, last):
        title = f"{t('attendance_report')} {first.month:02d}/{first.year}"
    else:
        title = f"{t('attendance_period_report')}: {date_range_label(t, first, last)}"
    headers = [t("employee_code"), t("employee"), t("department"), *(t(label) for _, label in COLUMNS)]
    data, totals = [], {key: Decimal("0") for key, _ in COLUMNS}
    for r in rows:
        values = [_value(key, r.get(key)) for key, _ in COLUMNS]
        for (key, _), v in zip(COLUMNS, values):
            totals[key] += Decimal(v)
        data.append([r["employee_code"], r["employee_name"], r["department_name"], *values])
    total_row = [t("total"), str(len(data)), "", *(_value(key, totals[key]) if key in HOURS else days(totals[key])
                                                   for key, _ in COLUMNS)]
    stem = attendance_stem(first, last)

    if kind == "xlsx":
        return xlsx([(t("attendance_period_report"), headers, data, total_row)], lang=lang, title=title), stem

    doc = PdfDoc(title, lang, landscape=True)
    doc.table(headers, data, widths=[0.9, 2, 1.4, *([0.8] * len(COLUMNS))], totals=total_row, size=7.5)
    doc.signatures([t("sig_hr"), t("sig_manager")])
    return doc.build(), stem
