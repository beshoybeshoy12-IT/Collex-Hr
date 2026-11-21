"""Administrative-action letters, investigation minutes and the actions report (PDF / Excel)."""

from collections import Counter

from apps.core.documents import Labels, PdfDoc, date_range_label, days, employee_section, fmt, report_stem, xlsx

from .models import EmployeeAction

Type = EmployeeAction.ActionType

ACTION_TYPES = {
    "INVESTIGATION": ("إحالة للتحقيق", "Referral to investigation"),
    "PRECAUTIONARY_SUSPENSION": ("وقف احتياطي", "Precautionary suspension"),
    "NOTICE": ("لفت نظر", "Notice"),
    "WARNING": ("إنذار كتابي", "Written warning"),
    "DEDUCTION": ("خصم من الأجر", "Pay deduction"),
    "SUSPENSION": ("إيقاف عن العمل", "Suspension from work"),
    "RAISE_POSTPONEMENT": ("تأجيل / حرمان من العلاوة", "Annual raise postponed / reduced"),
    "PROMOTION_POSTPONEMENT": ("تأجيل الترقية", "Promotion postponed"),
    "REWARD": ("مكافأة", "Reward"),
    "PROMOTION": ("ترقية", "Promotion"),
    "TRANSFER": ("نقل", "Transfer"),
    "DEMOTION": ("خفض الوظيفة", "Demotion"),
    "TERMINATION": ("إنهاء خدمة", "End of service"),
}

LETTER_TITLES = {
    "INVESTIGATION": ("إخطار بالإحالة للتحقيق", "Notice of referral to investigation"),
    "PRECAUTIONARY_SUSPENSION": ("قرار وقف احتياطي عن العمل", "Precautionary suspension decision"),
    "NOTICE": ("لفت نظر", "Notice"),
    "WARNING": ("إنذار كتابي", "Written warning"),
    "DEDUCTION": ("قرار جزاء بالخصم من الأجر", "Pay deduction decision"),
    "SUSPENSION": ("قرار إيقاف عن العمل", "Suspension decision"),
    "RAISE_POSTPONEMENT": ("قرار جزاء بشأن العلاوة السنوية", "Decision on the annual raise"),
    "PROMOTION_POSTPONEMENT": ("قرار جزاء بتأجيل الترقية", "Promotion postponement decision"),
    "REWARD": ("قرار منح مكافأة", "Reward decision"),
    "PROMOTION": ("قرار ترقية", "Promotion decision"),
    "TRANSFER": ("قرار نقل", "Transfer decision"),
    "DEMOTION": ("قرار جزاء بالخفض إلى وظيفة أدنى", "Demotion decision"),
    "TERMINATION": ("قرار إنهاء خدمة", "End of service decision"),
}

ACTION_STATUS = {
    "OPEN": ("جاري", "In progress"),
    "CLOSED": ("مكتمل", "Completed"),
    "CANCELLED": ("ملغي", "Cancelled"),
}

OUTCOMES = {
    "CLEARED": ("حفظ التحقيق (لا جزاء)", "Cleared — no penalty"),
    "PENALIZED": ("توقيع جزاء", "Penalty imposed"),
}

TERMINATION_REASONS = {
    "RESIGNATION": ("استقالة", "Resignation"),
    "END_OF_CONTRACT": ("انتهاء مدة العقد", "End of contract"),
    "DISMISSAL": ("فصل", "Dismissal"),
    "MUTUAL": ("اتفاق الطرفين", "Mutual agreement"),
    "RETIREMENT": ("بلوغ سن المعاش", "Retirement"),
    "DEATH": ("وفاة", "Death"),
    "OTHER": ("أخرى", "Other"),
}

TEXT = {
    "action_details": ("بيانات الإجراء", "Action details"),
    "action_type": ("نوع الإجراء", "Action"),
    "decision_date": ("تاريخ القرار", "Decision date"),
    "subject": ("المخالفة / السبب", "Violation / reason"),
    "session": ("موعد التحقيق", "Investigation session"),
    "investigator": ("المحقق", "Investigator"),
    "period_days": ("المدة (يوم)", "Duration (days)"),
    "pay_percent": ("نسبة الأجر المصروف", "Pay kept"),
    "payroll_month": ("شهر التطبيق على المرتب", "Payroll month"),
    "deduction_days": ("أيام الخصم", "Days deducted"),
    "termination_reason": ("سبب انتهاء الخدمة", "Reason"),
    "last_day": ("آخر يوم عمل", "Last working day"),
    "parent": ("بناءً على التحقيق رقم", "Following investigation"),
    "outcome": ("نتيجة التحقيق", "Outcome"),
    "outcome_notes": ("ما انتهى إليه التحقيق", "Findings"),
    "details": ("تفاصيل", "Details"),
    "cancelled": ("تم إلغاء هذا الإجراء", "This action was cancelled"),
    "sig_receipt": ("الموظف (بالاستلام)", "Employee (received)"),
    "sig_gm": ("المدير العام / المفوض", "General manager"),
    "sig_investigator": ("المحقق", "Investigator"),
    "sig_witness": ("الشاهد / أمين السر", "Witness / clerk"),
    "minutes": ("محضر تحقيق", "Investigation minutes"),
    "minutes_place": ("مكان التحقيق", "Place"),
    "minutes_attendees": ("الحاضرون", "Present"),
    "statements": ("أقوال المحال للتحقيق", "Statement of the employee"),
    "q": ("س", "Q"),
    "a": ("ج", "A"),
    "investigator_opinion": ("رأي المحقق والجزاء المقترح", "Investigator's opinion and proposed penalty"),
    "minutes_hint": ("يحرر المحضر أثناء الجلسة ويوقع عليه المحقق والموظف في نهاية كل صفحة.",
                     "Written during the session; the investigator and the employee sign every page."),
    "actions_report": ("تقرير الإجراءات الإدارية", "Administrative actions report"),
    "period_or_value": ("المدة / القيمة", "Period / value"),
    "employees": ("موظفين", "employees"),
    "currency": ("جنيه", "EGP"),
    "effective": ("اعتباراً من", "Effective from"),
    "previous_job": ("الوظيفة السابقة", "Previous job"),
    "new_job": ("الوظيفة الجديدة", "New job"),
    "previous_department": ("القسم السابق", "Previous department"),
    "new_department": ("القسم الجديد", "New department"),
    "previous_salary": ("الأجر الأساسي السابق", "Previous basic salary"),
    "new_salary": ("الأجر الأساسي الجديد", "New basic salary"),
}

BODY = {
    "INVESTIGATION": (
        "نحيطكم علماً بأنه تقرر إحالتكم للتحقيق فيما نسب إليكم بشأن: {subject}.{session} "
        "ولكم الحق في الاطلاع على ما نسب إليكم وإبداء دفاعكم، ويعد تخلفكم عن الحضور دون عذر مقبول تنازلاً عن حقكم في سماع أقوالكم.",
        "You are referred to an investigation about: {subject}.{session} You may review the charges and present "
        "your defence; failing to attend without an acceptable excuse waives your right to be heard.",
    ),
    "PRECAUTIONARY_SUSPENSION": (
        "تقرر وقفكم احتياطياً عن العمل لمصلحة التحقيق بشأن: {subject}، اعتباراً من {start} وحتى {end} ({n} يوم)، "
        "مع صرف أجركم كاملاً خلال مدة الوقف.",
        "You are suspended from work, as a precaution pending the investigation about: {subject}, from {start} to "
        "{end} ({n} days), on full pay.",
    ),
    "NOTICE": (
        "نلفت نظركم إلى: {subject}، ونأمل الالتزام بتعليمات ولوائح العمل وعدم تكرار ذلك.",
        "We draw your attention to: {subject}. Please follow the work rules and avoid any repetition.",
    ),
    "WARNING": (
        "نوجه إليكم إنذاراً كتابياً بسبب: {subject}، وفي حالة التكرار يتم توقيع جزاء أشد وفقاً للائحة الجزاءات.",
        "This is a written warning for: {subject}. A repetition will lead to a heavier penalty under the "
        "disciplinary regulations.",
    ),
    "DEDUCTION": (
        "تقرر مجازاتكم بخصم {days} يوم من أجركم بسبب: {subject}، ويطبق الخصم على مرتب شهر {month}.",
        "A deduction of {days} day(s) of pay is imposed for: {subject}, applied to the payroll of {month}.",
    ),
    "SUSPENSION": (
        "تقرر إيقافكم عن العمل بسبب: {subject}، اعتباراً من {start} وحتى {end} ({n} يوم)، "
        "مع صرف {pay}% من الأجر عن مدة الإيقاف.",
        "You are suspended from work for: {subject}, from {start} to {end} ({n} days), with {pay}% of your pay "
        "for the period.",
    ),
    "RAISE_POSTPONEMENT": (
        "تقرر مجازاتكم بتأجيل موعد استحقاق العلاوة السنوية أو الحرمان من جزء منها بسبب: {subject}.",
        "Your annual raise is postponed / reduced for: {subject}.",
    ),
    "PROMOTION_POSTPONEMENT": (
        "تقرر مجازاتكم بتأجيل الترقية عند استحقاقها بسبب: {subject}.",
        "Your promotion is postponed for: {subject}.",
    ),
    "REWARD": (
        "تقديراً لجهودكم تقرر منحكم مكافأة قدرها {amount} {currency}، تصرف مع مرتب شهر {month}، وذلك لـ: {subject}.",
        "In recognition of your efforts you are granted a reward of {amount} {currency}, paid with the payroll of "
        "{month}, for: {subject}.",
    ),
    "PROMOTION": (
        "يسعدنا إخطاركم بأنه تقرر ترقيتكم إلى وظيفة {job}{dept} اعتباراً من {start}{salary}، "
        "متمنين لكم دوام التوفيق.{subject_line}",
        "We are pleased to inform you of your promotion to {job}{dept} effective {start}{salary}. "
        "We wish you continued success.{subject_line}",
    ),
    "TRANSFER": (
        "تقرر نقلكم إلى وظيفة {job}{dept} اعتباراً من {start}{salary}.{subject_line}",
        "You are transferred to {job}{dept} effective {start}{salary}.{subject_line}",
    ),
    "DEMOTION": (
        "تقرر مجازاتكم بالخفض إلى وظيفة {job}{dept} في الدرجة الأدنى مباشرة اعتباراً من {start}، "
        "مع الاحتفاظ بقيمة أجركم الحالي، وذلك بسبب: {subject}.",
        "As a penalty you are moved to {job}{dept}, in the level directly below, effective {start}, "
        "keeping your current pay, for: {subject}.",
    ),
    "TERMINATION": (
        "تقرر إنهاء خدمتكم بالشركة، السبب: {reason}، على أن يكون آخر يوم عمل لكم {end}. "
        "ويتم تسليم العهد وتسوية مستحقاتكم وفقاً للقانون ولوائح الشركة.{subject_line}",
        "Your employment ends — reason: {reason}; your last working day is {end}. Company property is to be "
        "returned and your dues settled according to the law and company rules.{subject_line}",
    ),
}


class T(Labels):
    def __call__(self, key):
        pair = TEXT.get(key)
        return pair[self.i] if pair else super().__call__(key)


def _month(d):
    return f"{d.month:02d}/{d.year}" if d else "—"


def _period(a):
    if a.start_date and a.end_date:
        return (a.end_date - a.start_date).days + 1
    return None


def action_letter(action: EmployeeAction, lang) -> bytes:
    t = T(lang)
    kind = action.action_type
    doc = PdfDoc(t.pick(LETTER_TITLES, kind), lang, subtitle=action.reference)
    employee_section(doc, action.employee)

    doc.heading(t("action_details"))
    pairs = [
        (t("ref"), action.reference), (t("decision_date"), action.action_date),
        (t("action_type"), t.pick(ACTION_TYPES, kind)), (t("status"), t.pick(ACTION_STATUS, action.status)),
    ]
    if kind == Type.INVESTIGATION:
        pairs += [(t("session"), action.investigation_at), (t("investigator"), action.investigator or "—")]
    if kind in (Type.PRECAUTIONARY_SUSPENSION, Type.SUSPENSION):
        pairs += [(t("from"), action.start_date), (t("to"), action.end_date),
                  (t("period_days"), _period(action)), (t("pay_percent"), f"{action.pay_percent}%")]
    if kind == Type.DEDUCTION:
        pairs += [(t("deduction_days"), days(action.days)), (t("payroll_month"), _month(action.payroll_month))]
    if kind == Type.REWARD:
        pairs += [(t("amount"), action.amount), (t("payroll_month"), _month(action.payroll_month))]
    if kind in (Type.PROMOTION, Type.TRANSFER, Type.DEMOTION):
        old_job = action.previous_designation.display_title if action.previous_designation_id else action.employee.designation_title
        pairs += [(t("effective"), action.start_date), (t("previous_job"), old_job),
                  (t("new_job"), action.new_designation.display_title if action.new_designation_id else "—")]
        if action.new_department_id:
            old_dept = (action.previous_department.display_name if action.previous_department_id
                        else action.employee.department_name)
            pairs += [(t("previous_department"), old_dept), (t("new_department"), action.new_department.display_name)]
        if action.new_salary is not None:
            pairs += [(t("previous_salary"), action.previous_salary), (t("new_salary"), action.new_salary)]
    if kind == Type.TERMINATION:
        pairs += [(t("termination_reason"), t.pick(TERMINATION_REASONS, action.termination_reason)),
                  (t("last_day"), action.end_date)]
    if action.parent_id:
        pairs.append((t("parent"), action.parent.reference))
    doc.fields(pairs)
    doc.fields([(t("subject"), action.subject)], cols=1)

    session = ""
    if action.investigation_at:
        session = (f" ويتحدد لذلك جلسة يوم {fmt(action.investigation_at)}" if lang == "ar"
                   else f" The session is on {fmt(action.investigation_at)}.")
        if lang == "ar":
            session += (f" أمام السيد/ {action.investigator}." if action.investigator else ".")
    body = t.pick(BODY, kind).format(
        subject=action.subject, session=session, start=fmt(action.start_date), end=fmt(action.end_date),
        n=_period(action) or "—", days=days(action.days), month=_month(action.payroll_month),
        pay=action.pay_percent, amount=fmt(action.amount), currency=t("currency"),
        reason=t.pick(TERMINATION_REASONS, action.termination_reason),
        subject_line=f" ({action.subject})" if action.subject else "",
        job=action.new_designation.display_title if action.new_designation_id else "",
        dept=((f" بقسم {action.new_department.display_name}" if lang == "ar" else f" in {action.new_department.display_name}")
              if action.new_department_id else ""),
        salary=((f"، بأجر أساسي {fmt(action.new_salary)} {t('currency')}" if lang == "ar"
                 else f", with a basic salary of {fmt(action.new_salary)} {t('currency')}")
                if action.new_salary is not None else ""),
    )
    doc.spacer(6)
    doc.text(body, size=10.5)
    if action.details:
        doc.fields([(t("details"), action.details)], cols=1)
    if kind == Type.INVESTIGATION and action.outcome:
        doc.heading(t("outcome"))
        doc.fields([(t("outcome"), t.pick(OUTCOMES, action.outcome))], cols=1)
        if action.outcome_notes:
            doc.fields([(t("outcome_notes"), action.outcome_notes)], cols=1)
    if action.status == EmployeeAction.Status.CANCELLED:
        doc.heading(t("cancelled"))
        if action.cancel_reason:
            doc.fields([(t("reason"), action.cancel_reason)], cols=1)

    doc.signatures([t("sig_receipt"), t("sig_hr"), t("sig_gm")])
    return doc.build()


def investigation_minutes(action: EmployeeAction, lang) -> bytes:
    """محضر تحقيق: case data filled in, questions / answers to write during the session."""
    t = T(lang)
    doc = PdfDoc(t("minutes"), lang, subtitle=action.reference)
    doc.text(t("minutes_hint"), size=8.5)
    employee_section(doc, action.employee)
    doc.heading(t("action_details"))
    doc.fields([
        (t("ref"), action.reference), (t("decision_date"), action.action_date),
        (t("session"), action.investigation_at), (t("investigator"), action.investigator or None),
        (t("minutes_place"), None), (t("minutes_attendees"), None),
    ])
    doc.fields([(t("subject"), action.subject)], cols=1)
    doc.heading(t("statements"))
    doc.fields([(t("q") if i % 2 == 0 else t("a"), None) for i in range(16)], cols=1)
    doc.heading(t("investigator_opinion"))
    doc.fields([("", None)] * 4, cols=1)
    doc.signatures([t("sig_investigator"), t("sig_employee"), t("sig_witness")])
    return doc.build()


# ─── Report ───────────────────────────────────────────────────────────────────


def _value(a, t, show_amounts):
    if a.action_type in (Type.PRECAUTIONARY_SUSPENSION, Type.SUSPENSION) and a.start_date:
        return f"{fmt(a.start_date)} - {fmt(a.end_date)} ({_period(a)})"
    if a.action_type == Type.DEDUCTION:
        return f"{days(a.days)} — {_month(a.payroll_month)}"
    if a.action_type == Type.REWARD:
        return f"{fmt(a.amount) if show_amounts else '***'} — {_month(a.payroll_month)}"
    if a.action_type in (Type.PROMOTION, Type.TRANSFER, Type.DEMOTION):
        job = a.new_designation.display_title if a.new_designation_id else ""
        salary = f" — {fmt(a.new_salary) if show_amounts else '***'}" if a.new_salary is not None else ""
        return f"{job} — {fmt(a.start_date)}{salary}"
    if a.action_type == Type.TERMINATION:
        return f"{t.pick(TERMINATION_REASONS, a.termination_reason)} — {fmt(a.end_date)}"
    if a.action_type == Type.INVESTIGATION:
        return t.pick(OUTCOMES, a.outcome) if a.outcome else fmt(a.investigation_at)
    return ""


def actions_report(actions, lang, kind, start=None, end=None, show_amounts=True):
    """Returns (bytes, filename stem)."""
    t = T(lang)
    actions = list(actions.select_related("employee__user", "employee__department", "created_by", "new_designation")
                   .order_by("action_date", "reference"))
    headers = [t("ref"), t("employee_code"), t("employee"), t("department"), t("action_type"), t("decision_date"),
               t("subject"), t("period_or_value"), t("status"), t("entered_by")]
    rows = [
        [a.reference, a.employee.code, a.employee.full_name, a.employee.department_name,
         t.pick(ACTION_TYPES, a.action_type), a.action_date, a.subject, _value(a, t, show_amounts),
         t.pick(ACTION_STATUS, a.status), a.created_by.get_full_name() if a.created_by_id else "—"]
        for a in actions
    ]
    live = [a for a in actions if a.status != EmployeeAction.Status.CANCELLED]
    by_type = Counter(a.action_type for a in live)
    people = {}
    for a in live:
        people.setdefault(a.action_type, set()).add(a.employee_id)
    sum_headers = [t("action_type"), t("count"), t("employees_count")]
    sum_rows = [[t.pick(ACTION_TYPES, k), n, len(people[k])] for k, n in by_type.most_common()]
    totals = [t("total"), f"{len(rows)}", "", "", "", "", "", "", "", ""]
    period = date_range_label(t, start, end)
    stem = report_stem("actions", start, end)

    if kind == "xlsx":
        return xlsx([
            (t("actions_report"), headers, rows, totals),
            (t("by_type"), sum_headers, sum_rows, None),
        ], lang=lang, title=f"{t('actions_report')} — {period}"), stem

    doc = PdfDoc(t("actions_report"), lang, landscape=True, subtitle=f"{t('period')}: {period}")
    doc.table(headers, rows, widths=[1.2, 0.9, 1.7, 1.3, 1.4, 0.9, 2.4, 1.9, 0.8, 1.3], totals=totals)
    if sum_rows:
        doc.heading(f"{t('summary')} — {t('by_type')}")
        doc.table(sum_headers, sum_rows, widths=[2, 1, 1])
    return doc.build(), stem
