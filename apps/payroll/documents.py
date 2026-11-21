"""Payroll run report (PDF / Excel), with a bank-transfer sheet in Excel."""

from decimal import Decimal

from apps.core.documents import Labels, PdfDoc, range_text, xlsx

ZERO = Decimal("0")


def _figures(s):
    allowances = s.gross_salary - s.base_salary - s.overtime_pay
    other = s.total_deductions - s.absence_deduction - s.late_deduction - s.loan_deduction - s.insurance_employee
    return {
        "base": s.base_salary, "allowances": allowances, "overtime": s.overtime_pay, "gross": s.gross_salary,
        "insurance": s.insurance_employee, "tax": s.total_tax, "absence": s.absence_deduction,
        "late": s.late_deduction, "loan": s.loan_deduction, "other": other,
        "deductions": s.total_deductions + s.total_tax, "net": s.net_salary,
        "employer": s.insurance_employer,
    }


def payroll_report(run, lang, kind):
    """Returns (bytes, filename stem) for a payroll run."""
    t = Labels(lang)
    slips = list(run.payslips.select_related("employee__user", "employee__department").order_by("employee__employee_id"))
    title = f"{t('payroll_report')} {run.month:02d}/{run.year}"
    stem = f"payroll_{run.year}_{run.month:02d}"
    keys = ["base", "allowances", "overtime", "gross", "insurance", "tax", "absence", "late", "loan", "other",
            "deductions", "net"]
    labels = {
        "base": t("base_salary"), "allowances": t("allowances"), "overtime": t("overtime"), "gross": t("gross"),
        "insurance": t("insurance"), "tax": t("tax"), "absence": t("absence_deduction"),
        "late": t("late_deduction"), "loan": t("loan_deduction"), "other": t("other_deductions"),
        "deductions": t("total_deductions"), "net": t("net"),
    }
    totals = {k: ZERO for k in [*keys, "employer"]}
    rows = []
    for s in slips:
        f = _figures(s)
        for k in totals:
            totals[k] += f[k]
        e = s.employee
        rows.append((s, e, f))

    if kind == "xlsx":
        headers = [t("employee_code"), t("employee"), t("department"), t("policy"), t("working_days"),
                   t("present_days"), t("absent_days"), t("unpaid_days"), t("overtime_hours"),
                   *(labels[k] for k in keys), t("insurance_employer")]
        data = [
            [e.code, e.full_name, e.department_name, s.policy_name, s.working_days, s.present_days,
             s.absent_days, s.unpaid_days, s.overtime_hours, *(f[k] for k in keys), f["employer"]]
            for s, e, f in rows
        ]
        total_row = [t("total"), str(len(rows)), "", "", "", "", "", "", "", *(totals[k] for k in keys), totals["employer"]]
        bank = [[e.code, e.full_name, e.bank_name, e.bank_account_number, f["net"]] for s, e, f in rows]
        return xlsx([
            (t("payroll_report"), headers, data, total_row),
            (t("bank_sheet"), [t("employee_code"), t("employee"), t("bank"), t("account"), t("net")], bank,
             [t("total"), "", "", "", totals["net"]]),
        ], lang=lang, title=title), stem

    # PDF: the columns that fit a landscape page
    pdf_keys = ["base", "allowances", "overtime", "gross", "insurance", "tax", "absence", "late", "loan", "deductions", "net"]
    headers = [t("employee_code"), t("employee"), t("absent_days"), *(labels[k] for k in pdf_keys)]
    data = [[e.code, e.full_name, s.absent_days, *(f[k] for k in pdf_keys)] for s, e, f in rows]
    doc = PdfDoc(title, lang, landscape=True, subtitle=f"{t('status')}: {t.status(run.status)}")
    doc.table(headers, data, widths=[0.9, 2, 0.7, *([1] * len(pdf_keys))],
              totals=[t("total"), str(len(rows)), "", *(totals[k] for k in pdf_keys)], size=7.5)
    doc.spacer(10)
    doc.fields([
        (t("gross"), totals["gross"]), (t("total_deductions"), totals["deductions"]),
        (t("net"), totals["net"]), (t("insurance_employer"), totals["employer"]),
    ])
    doc.signatures([t("sig_payroll"), t("sig_hr")])
    return doc.build(), stem


def payroll_period_report(slips, start, end, lang, kind):
    """
    Totals over several months (e.g. a quarter or the tax year): one row per
    employee, plus a month-by-month sheet. `start` / `end` are (year, month).
    Returns (bytes, filename stem).
    """
    t = Labels(lang)
    label = range_text(t, f"{start[1]:02d}/{start[0]}", f"{end[1]:02d}/{end[0]}")
    title = f"{t('payroll_period_report')} {label}"
    stem = f"payroll_{start[0]}-{start[1]:02d}_{end[0]}-{end[1]:02d}"
    keys = ["base", "allowances", "overtime", "gross", "insurance", "tax", "absence", "late", "loan", "other",
            "deductions", "net", "employer"]
    labels = {
        "base": t("base_salary"), "allowances": t("allowances"), "overtime": t("overtime"), "gross": t("gross"),
        "insurance": t("insurance"), "tax": t("tax"), "absence": t("absence_deduction"),
        "late": t("late_deduction"), "loan": t("loan_deduction"), "other": t("other_deductions"),
        "deductions": t("total_deductions"), "net": t("net"), "employer": t("insurance_employer"),
    }
    per_employee, per_month = {}, {}
    totals = {k: ZERO for k in keys}
    for s in slips:
        f = _figures(s)
        e = s.employee
        emp = per_employee.setdefault(e.code, {"name": e.full_name, "dept": e.department_name, "n": 0,
                                                      **{k: ZERO for k in keys}})
        run = s.payroll_run
        month = per_month.setdefault((run.year, run.month), {"n": 0, **{k: ZERO for k in keys}})
        for k in keys:
            emp[k] += f[k]
            month[k] += f[k]
            totals[k] += f[k]
        emp["n"] += 1
        month["n"] += 1

    emp_headers = [t("employee_code"), t("employee"), t("department"), t("payslips"), *(labels[k] for k in keys)]
    emp_rows = [[code, v["name"], v["dept"], v["n"], *(v[k] for k in keys)] for code, v in sorted(per_employee.items())]
    emp_total = [t("total"), str(len(emp_rows)), "", sum(v["n"] for v in per_employee.values()), *(totals[k] for k in keys)]
    month_headers = [t("month"), t("employees_count"), t("gross"), t("insurance"), t("tax"), t("total_deductions"),
                     t("net"), t("insurance_employer")]
    month_keys = ["gross", "insurance", "tax", "deductions", "net", "employer"]
    month_rows = [[f"{m:02d}/{y}", v["n"], *(v[k] for k in month_keys)] for (y, m), v in sorted(per_month.items())]
    month_total = [t("total"), "", *(totals[k] for k in month_keys)]

    if kind == "xlsx":
        return xlsx([
            (t("by_employee"), emp_headers, emp_rows, emp_total),
            (t("by_month"), month_headers, month_rows, month_total),
        ], lang=lang, title=title), stem

    pdf_keys = ["base", "allowances", "overtime", "gross", "insurance", "tax", "deductions", "net"]
    doc = PdfDoc(title, lang, landscape=True)
    doc.heading(t("by_employee"))
    doc.table(
        [t("employee_code"), t("employee"), t("payslips"), *(labels[k] for k in pdf_keys)],
        [[code, v["name"], v["n"], *(v[k] for k in pdf_keys)] for code, v in sorted(per_employee.items())],
        widths=[0.9, 2, 0.7, *([1] * len(pdf_keys))],
        totals=[t("total"), str(len(emp_rows)), emp_total[3], *(totals[k] for k in pdf_keys)], size=7.5,
    )
    if month_rows:
        doc.heading(t("by_month"))
        doc.table(month_headers, month_rows, widths=[1, 1, *([1.2] * len(month_keys))], totals=month_total, size=8)
    doc.signatures([t("sig_payroll"), t("sig_hr")])
    return doc.build(), stem
