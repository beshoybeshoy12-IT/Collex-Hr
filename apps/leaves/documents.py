"""Leave request form (filled or blank) and the leave report (PDF / Excel)."""

from collections import defaultdict
from decimal import Decimal

from apps.core.documents import Labels, PdfDoc, approval_section, date_range_label, report_stem, days, employee_section, fmt, xlsx

from .models import LeaveBalance, LeaveType


def leave_form(leave, lang) -> bytes:
    doc = PdfDoc(Labels(lang)("leave_form"), lang, subtitle=f"#{str(leave.id)[:8].upper()}")
    t = doc.t
    employee_section(doc, leave.employee)

    doc.heading(t("leave_details"))
    doc.fields([
        (t("leave_type"), leave.leave_type.name), (t("days"), days(leave.total_days)),
        (t("from"), leave.start_date), (t("to"), leave.end_date),
        (t("half_day"), t.yes_no(leave.is_half_day)), (t("attachment"), t.yes_no(bool(leave.attachment))),
    ])
    doc.fields([(t("reason"), leave.reason or "—")], cols=1)
    if leave.substitute_id:
        doc.fields([(t("substitute"), f"{leave.substitute.full_name} ({leave.substitute.code}) — "
                                      f"{t('sub_' + leave.substitute_status) if leave.substitute_status else ''}")], cols=1)

    balance = LeaveBalance.objects.filter(
        employee=leave.employee, leave_type=leave.leave_type, year=leave.start_date.year
    ).first()
    if balance is not None:
        doc.heading(f"{t('balance')} {leave.start_date.year}")
        doc.fields([
            (t("allocated"), days(balance.total_allocated + balance.carried_forward)),
            (t("used"), days(balance.total_used)),
            (t("remaining"), days(balance.total_remaining)),
        ], cols=3)

    approval_section(doc, leave)
    doc.signatures([t("sig_employee"), *([t("substitute")] if leave.substitute_id else []), t("sig_manager"), t("sig_hr")])
    return doc.build()


def blank_leave_form(lang) -> bytes:
    """Paper form: blank fields, every active leave type to tick."""
    doc = PdfDoc(Labels(lang)("leave_form"), lang)
    t = doc.t
    doc.text(t("blank_hint"), size=8.5)
    employee_section(doc)
    doc.heading(t("leave_details"))
    doc.checklist(t("leave_type"), [lt.name for lt in LeaveType.objects.filter(is_active=True).order_by("name")])
    doc.fields([(t("from"), None), (t("to"), None), (t("days"), None), (t("half_day"), None)])
    doc.fields([(t("reason"), None), ("", None), ("", None)], cols=1)
    doc.fields([(t("substitute"), None)], cols=1)
    doc.signatures([t("sig_employee"), t("substitute"), t("sig_manager"), t("sig_hr")])
    return doc.build()


# ─── Report ───────────────────────────────────────────────────────────────────


def _rows(leaves, t):
    for lv in leaves:
        e = lv.employee
        reviewer = lv.reviewed_by.get_full_name() if lv.reviewed_by_id else (
            lv.manager_approved_by.get_full_name() if lv.manager_approved_by_id else ""
        )
        by_hr = lv.created_by_id is not None and lv.created_by_id != e.user_id
        yield [
            e.code, e.full_name, e.department_name, lv.leave_type.name,
            lv.start_date, lv.end_date, days(lv.total_days), t.status(lv.status),
            lv.created_at, reviewer or "—", t.yes_no(by_hr),
            lv.substitute.full_name if lv.substitute_id else "—", lv.reason,
        ]


def leaves_report(leaves, lang, kind, start=None, end=None):
    """`leaves`: a filtered LeaveRequest queryset. Returns (bytes, filename stem)."""
    t = Labels(lang)
    leaves = list(leaves.select_related(
        "employee__user", "employee__department", "leave_type", "reviewed_by", "manager_approved_by",
        "substitute__user",
    ).order_by("start_date", "employee__employee_id"))
    headers = [t("employee_code"), t("employee"), t("department"), t("leave_type"), t("from"), t("to"),
               t("days"), t("status"), t("submitted_at"), t("reviewed_by"), t("by_hr"), t("substitute"), t("reason")]
    rows = list(_rows(leaves, t))
    total_days = sum((lv.total_days for lv in leaves), Decimal("0"))
    totals = [t("total"), f"{len(rows)}", "", "", "", "", days(total_days), "", "", "", "", "", ""]

    # approved days per employee and type
    summary = defaultdict(lambda: defaultdict(Decimal))
    types = []
    for lv in leaves:
        if lv.status == "APPROVED":
            summary[(lv.employee.code, lv.employee.full_name)][lv.leave_type.name] += lv.total_days
            if lv.leave_type.name not in types:
                types.append(lv.leave_type.name)
    sum_headers = [t("employee_code"), t("employee"), *types, t("total")]
    sum_rows = [
        [code, name, *[days(by_type.get(x, 0)) for x in types], days(sum(by_type.values(), Decimal("0")))]
        for (code, name), by_type in sorted(summary.items())
    ]
    period = date_range_label(t, start, end)
    stem = report_stem("leaves", start, end)

    if kind == "xlsx":
        return xlsx([
            (t("leaves_report"), headers, rows, totals),
            (t("by_employee"), sum_headers, sum_rows, None),
        ], lang=lang, title=f"{t('leaves_report')} — {period}"), stem

    doc = PdfDoc(t("leaves_report"), lang, landscape=True, subtitle=f"{t('period')}: {period}")
    doc.table(headers[:-1], [r[:-1] for r in rows], widths=[1, 2, 1.4, 1.4, 1, 1, 0.7, 1, 1.4, 1.5, 0.7, 1.6],
              totals=totals[:-1])
    if sum_rows:
        doc.heading(f"{t('summary')} — {t('by_employee')} ({t.status('APPROVED')})")
        doc.table(sum_headers, sum_rows, widths=[1, 2, *[1] * len(types), 1])
    return doc.build(), stem


__all__ = ["leave_form", "blank_leave_form", "leaves_report", "fmt"]
