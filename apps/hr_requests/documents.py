"""Request forms (filled or blank, per type) and the requests report (PDF / Excel)."""

from collections import Counter
from decimal import Decimal

from apps.core.documents import (
    PERMISSION_KINDS, REQUEST_TYPES, Labels, PdfDoc, approval_section, date_range_label, report_stem, employee_section, fmt, xlsx,
)
from apps.core.utils import format_time

from . import services
from .models import EmployeeRequest

RT = EmployeeRequest.RequestType
# who signs each form, besides the employee
SIGNERS = {
    RT.SALARY_ADVANCE: ("sig_hr", "sig_payroll"),
    RT.SALARY_INCREASE: ("sig_manager", "sig_hr", "sig_payroll"),
    RT.SALARY_CERTIFICATE: ("sig_hr",),
    RT.EXPERIENCE_LETTER: ("sig_hr",),
}


def _local_time(value, lang="ar"):
    return format_time(value, lang) if value else None


def details(t, rtype, req=None, show_salary=True):
    """Type-specific (label, value) pairs; values are None on a blank form."""
    blank = req is None

    def v(attr, conv=None):
        if blank:
            return None
        value = getattr(req, attr)
        if value in (None, ""):
            return "—"
        return conv(value) if conv else value

    if rtype == RT.PERMISSION:
        return [
            (t("permission_kind"), None if blank else t.pick(PERMISSION_KINDS, req.permission_kind)),
            (t("date"), v("start_date")),
            (t("from_time"), v("from_time", lambda x: format_time(x, t.lang))),
            (t("to_time"), v("to_time", lambda x: format_time(x, t.lang))),
            (t("minutes"), v("duration_minutes")),
        ]
    if rtype == RT.MISSION:
        return [(t("from"), v("start_date")), (t("to"), v("end_date")), (t("destination"), v("destination"))]
    if rtype == RT.WORK_FROM_HOME:
        return [(t("from"), v("start_date")), (t("to"), v("end_date"))]
    if rtype == RT.ATTENDANCE_CORRECTION:
        return [
            (t("date"), v("start_date")),
            (t("corrected_in"), v("corrected_check_in", _local_time)),
            (t("corrected_out"), v("corrected_check_out", _local_time)),
        ]
    if rtype == RT.SALARY_ADVANCE:
        rows = [(t("amount"), v("amount")), (t("installments"), v("installments"))]
        if not blank and req.amount and req.installments:
            rows.append((t("installment"), (req.amount / req.installments).quantize(Decimal("0.01"))))
        return rows
    if rtype == RT.SALARY_INCREASE:
        if blank:
            return [(t("current_salary"), None), (t("increase"), None), (t("new_salary"), None),
                    (t("effective_from"), None)]
        if not show_salary:
            return [(t("effective_from"), req.start_date)]
        rows = [(t("increase"), req.amount), (t("effective_from"), req.start_date)]
        if req.status in services.EDITABLE:
            current = services.current_base_salary(req.employee)
            rows = [(t("current_salary"), current), *rows, (t("new_salary"), current + (req.amount or 0))]
        return rows
    if rtype in (RT.SALARY_CERTIFICATE, RT.EXPERIENCE_LETTER):
        return [(t("addressed_to"), v("addressed_to"))]
    return []


def _signers(t, rtype):
    roles = SIGNERS.get(rtype, ("sig_manager", "sig_hr"))
    return [t("sig_employee"), *(t(r) for r in roles)]


def request_form(req, lang, user) -> bytes:
    t = Labels(lang)
    type_name = t.pick(REQUEST_TYPES, req.request_type)
    doc = PdfDoc(f"{t('request_form')}: {type_name}", lang, subtitle=f"#{str(req.id)[:8].upper()}")
    employee_section(doc, req.employee)
    doc.heading(t("request_details"))
    doc.fields([(t("request_type"), type_name), *details(t, req.request_type, req, services.sees_salary(user, req))])
    doc.fields([(t("reason"), req.reason or "—")], cols=1)
    approval_section(doc, req)
    doc.signatures(_signers(t, req.request_type))
    return doc.build()


def blank_request_form(rtype, lang) -> bytes:
    t = Labels(lang)
    type_name = t.pick(REQUEST_TYPES, rtype)
    doc = PdfDoc(f"{t('request_form')}: {type_name}", lang)
    doc.text(t("blank_hint"), size=8.5)
    employee_section(doc)
    doc.heading(t("request_details"))
    fields = details(t, rtype)
    if rtype == RT.PERMISSION:
        # paper version: tick the kind instead of writing it
        doc.checklist(t("permission_kind"), [t.pick(PERMISSION_KINDS, k) for k in PERMISSION_KINDS])
        fields = fields[1:]
    if fields:
        doc.fields(fields)
    doc.fields([(t("reason"), None), ("", None), ("", None)], cols=1)
    doc.signatures(_signers(t, rtype))
    return doc.build()


# ─── Report ───────────────────────────────────────────────────────────────────


def _summary_text(t, req, show_salary):
    parts = []
    for label, value in details(t, req.request_type, req, show_salary):
        if value not in (None, "—"):
            parts.append(f"{label}: {fmt(value)}")
    return " · ".join(parts)


def requests_report(reqs, lang, kind, user, start=None, end=None):
    """`reqs`: a filtered EmployeeRequest queryset. Returns (bytes, filename stem)."""
    t = Labels(lang)
    reqs = list(reqs.select_related(
        "employee__user", "employee__department", "reviewed_by", "manager_approved_by",
    ).order_by("created_at"))
    headers = [t("employee_code"), t("employee"), t("department"), t("request_type"), t("details"),
               t("amount"), t("status"), t("submitted_at"), t("reviewed_by"), t("by_hr"), t("reason")]
    rows, total = [], Decimal("0")
    for r in reqs:
        e = r.employee
        show = services.sees_salary(user, r)
        amount = r.amount if r.request_type in (RT.SALARY_ADVANCE, RT.SALARY_INCREASE) and r.amount else None
        if r.request_type == RT.SALARY_INCREASE and not show:
            amount = None
        if amount:
            total += amount
        reviewer = r.reviewed_by.get_full_name() if r.reviewed_by_id else (
            r.manager_approved_by.get_full_name() if r.manager_approved_by_id else ""
        )
        rows.append([
            e.code, e.full_name, e.department_name, t.pick(REQUEST_TYPES, r.request_type),
            _summary_text(t, r, show), amount, t.status(r.status), r.created_at, reviewer or "—",
            t.yes_no(r.created_by_id is not None and r.created_by_id != e.user_id), r.reason,
        ])
    totals = [t("total"), str(len(rows)), "", "", "", total or None, "", "", "", "", ""]

    counts = Counter((r.request_type, r.status) for r in reqs)
    statuses = ["PENDING", "MANAGER_APPROVED", "APPROVED", "REJECTED", "CANCELLED"]
    types = [x for x in REQUEST_TYPES if any(k[0] == x for k in counts)]
    sum_headers = [t("request_type"), *(t.status(s) for s in statuses), t("total")]
    sum_rows = [
        [t.pick(REQUEST_TYPES, x), *(counts.get((x, s), 0) for s in statuses), sum(counts.get((x, s), 0) for s in statuses)]
        for x in types
    ]
    period = date_range_label(t, start, end)
    stem = report_stem("requests", start, end)

    if kind == "xlsx":
        return xlsx([
            (t("requests_report"), headers, rows, totals),
            (t("by_type"), sum_headers, sum_rows, None),
        ], lang=lang, title=f"{t('requests_report')} — {period}"), stem

    doc = PdfDoc(t("requests_report"), lang, landscape=True, subtitle=f"{t('period')}: {period}")
    doc.table(headers[:-1], [r[:-1] for r in rows], widths=[0.9, 1.7, 1.2, 1.2, 3.2, 1, 1, 1.3, 1.4, 0.6],
              totals=totals[:-1])
    if sum_rows:
        doc.heading(f"{t('summary')} — {t('by_type')}")
        doc.table(sum_headers, sum_rows, widths=[2, 1, 1, 1, 1, 1, 1])
    return doc.build(), stem
