"""
Printable documents and exports: Arabic-capable PDFs (forms, reports) and Excel.

Arabic in ReportLab needs two things the library doesn't do itself: a TTF font
with Arabic glyphs, and shaping + right-to-left reordering (arabic_reshaper +
python-bidi). Text is wrapped in logical order first and each line reordered
afterwards, so multi-line Arabic stays in the right order.

Fonts: set PDF_FONT_REGULAR / PDF_FONT_BOLD (TTF paths) in the environment, or
drop Cairo / Noto Naskh Arabic TTFs in assets/fonts/. Otherwise common system
fonts are tried (Tahoma/Arial on Windows, Noto/DejaVu on Linux).
"""

import contextvars
import io
import logging
import re
from datetime import date, datetime, time
from decimal import Decimal
from pathlib import Path
from xml.sax.saxutils import escape

from django.conf import settings
from django.http import HttpResponse
from django.utils import timezone

from apps.core.utils import format_time, time_format

logger = logging.getLogger(__name__)

NBSP = " "  # keeps a blank cell one line tall
ARABIC = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]")

# ─── Labels (ar, en) ──────────────────────────────────────────────────────────

LABELS = {
    # document chrome
    "printed_on": ("تاريخ الطباعة", "Printed on"),
    "page": ("صفحة", "Page"),
    "ref": ("رقم المرجع", "Reference"),
    "total": ("الإجمالي", "Total"),
    "count": ("العدد", "Count"),
    "yes": ("نعم", "Yes"),
    "no": ("لا", "No"),
    "filters": ("الفلاتر", "Filters"),
    "all": ("الكل", "All"),
    "period": ("الفترة", "Period"),
    "summary": ("ملخص", "Summary"),
    "details": ("التفاصيل", "Details"),
    # people
    "employee_data": ("بيانات الموظف", "Employee details"),
    "employee": ("الموظف", "Employee"),
    "employee_code": ("كود الموظف", "Employee ID"),
    "department": ("القسم", "Department"),
    "designation": ("الوظيفة", "Job"),
    "joined": ("تاريخ التعيين", "Date of joining"),
    "manager": ("المدير المباشر", "Direct manager"),
    # leave form
    "leave_form": ("نموذج طلب إجازة", "Leave request form"),
    "leave_details": ("تفاصيل الإجازة", "Leave details"),
    "leave_type": ("نوع الإجازة", "Leave type"),
    "from": ("من", "From"),
    "to": ("إلى", "To"),
    "days": ("عدد الأيام", "Days"),
    "half_day": ("نصف يوم", "Half day"),
    "reason": ("السبب", "Reason"),
    "attachment": ("مرفق", "Attachment"),
    "submitted_at": ("تاريخ التقديم", "Submitted on"),
    "entered_by": ("سجّله", "Entered by"),
    "balance": ("رصيد الإجازة", "Leave balance"),
    "allocated": ("المستحق", "Entitled"),
    "used": ("المستخدم", "Used"),
    "remaining": ("المتبقي", "Remaining"),
    "approval_flow": ("مسار الموافقة", "Approval"),
    "status": ("الحالة", "Status"),
    "manager_approval": ("موافقة المدير", "Manager approval"),
    "hr_review": ("مراجعة الموارد البشرية", "HR review"),
    "remarks": ("ملاحظات", "Remarks"),
    "signatures": ("التوقيعات", "Signatures"),
    "sig_employee": ("الموظف", "Employee"),
    "sig_manager": ("المدير المباشر", "Direct manager"),
    "sig_hr": ("الموارد البشرية", "Human resources"),
    "substitute": ("القائم بالعمل", "Acting employee"),
    "sub_PENDING": ("في انتظار موافقته", "Waiting for their answer"),
    "sub_ACCEPTED": ("وافق", "Accepted"),
    "sub_DECLINED": ("اعتذر", "Declined"),
    "sig_payroll": ("الحسابات / الرواتب", "Payroll / accounts"),
    "sig_name": ("الاسم", "Name"),
    "sig_signature": ("التوقيع", "Signature"),
    "sig_date": ("التاريخ", "Date"),
    # request form
    "request_form": ("نموذج طلب", "Request form"),
    "request_type": ("نوع الطلب", "Request type"),
    "request_details": ("تفاصيل الطلب", "Request details"),
    "permission_kind": ("نوع الإذن", "Permission type"),
    "date": ("التاريخ", "Date"),
    "from_time": ("من الساعة", "From"),
    "to_time": ("إلى الساعة", "To"),
    "minutes": ("المدة (دقيقة)", "Duration (min)"),
    "destination": ("جهة المأمورية", "Destination"),
    "corrected_in": ("الحضور الصحيح", "Correct check-in"),
    "corrected_out": ("الانصراف الصحيح", "Correct check-out"),
    "amount": ("المبلغ", "Amount"),
    "installments": ("عدد الأقساط", "Installments"),
    "installment": ("القسط الشهري", "Monthly installment"),
    "current_salary": ("المرتب الأساسي الحالي", "Current basic salary"),
    "increase": ("قيمة الزيادة الشهرية", "Monthly increase"),
    "new_salary": ("المرتب بعد الزيادة", "Salary after increase"),
    "effective_from": ("تبدأ من", "Effective from"),
    "addressed_to": ("موجهة إلى", "Addressed to"),
    "blank_hint": ("يملأ بخط واضح ويسلم للموارد البشرية بعد التوقيع.",
                   "Fill in clearly and hand to HR once signed."),
    # reports
    "leaves_report": ("تقرير الإجازات", "Leave report"),
    "requests_report": ("تقرير الطلبات", "Requests report"),
    "payroll_report": ("تقرير مسير الرواتب", "Payroll report"),
    "attendance_report": ("تقرير الحضور الشهري", "Monthly attendance report"),
    "attendance_period_report": ("تقرير الحضور", "Attendance report"),
    "payroll_period_report": ("تقرير الرواتب", "Payroll report"),
    "month": ("الشهر", "Month"),
    "payslips": ("عدد القسائم", "Payslips"),
    "by_month": ("حسب الشهر", "By month"),
    "employees_count": ("عدد الموظفين", "Employees"),
    "late_days": ("أيام التأخير", "Late days"),
    "half_days": ("أنصاف أيام", "Half days"),
    "paid_leave": ("إجازة مدفوعة", "Paid leave"),
    "unpaid_leave": ("إجازة بدون أجر", "Unpaid leave"),
    "mission_days": ("مأموريات", "Missions"),
    "late_minutes": ("دقائق التأخير", "Late minutes"),
    "early_minutes": ("دقائق الانصراف المبكر", "Early-exit minutes"),
    "work_hours": ("ساعات العمل", "Work hours"),
    "by_employee": ("حسب الموظف", "By employee"),
    "by_type": ("حسب النوع", "By type"),
    "reviewed_by": ("تمت المراجعة بواسطة", "Reviewed by"),
    "by_hr": ("سجّلته الإدارة", "Entered by HR"),
    "working_days": ("أيام العمل", "Working days"),
    "present_days": ("الحضور", "Present"),
    "absent_days": ("الغياب", "Absent"),
    "unpaid_days": ("أيام بدون أجر", "Unpaid days"),
    "base_salary": ("الأساسي", "Basic"),
    "allowances": ("البدلات", "Allowances"),
    "overtime": ("الإضافي", "Overtime"),
    "overtime_hours": ("ساعات إضافي", "OT hours"),
    "gross": ("الإجمالي", "Gross"),
    "insurance": ("تأمينات (موظف)", "Insurance (employee)"),
    "insurance_employer": ("تأمينات (شركة)", "Insurance (employer)"),
    "tax": ("ضريبة كسب العمل", "Income tax"),
    "absence_deduction": ("خصم غياب", "Absence deduction"),
    "late_deduction": ("خصم تأخير", "Late deduction"),
    "loan_deduction": ("أقساط سلف", "Loan installments"),
    "other_deductions": ("خصومات أخرى", "Other deductions"),
    "total_deductions": ("إجمالي الخصومات", "Total deductions"),
    "net": ("الصافي", "Net pay"),
    "bank": ("البنك", "Bank"),
    "account": ("رقم الحساب", "Account"),
    "bank_sheet": ("ملف البنك", "Bank transfer"),
    "policy": ("سياسة الرواتب", "Payroll policy"),
}

STATUS = {
    "PENDING": ("قيد الانتظار", "Pending"),
    "MANAGER_APPROVED": ("موافقة المدير", "Manager approved"),
    "APPROVED": ("معتمد", "Approved"),
    "REJECTED": ("مرفوض", "Rejected"),
    "CANCELLED": ("ملغي", "Cancelled"),
    "DRAFT": ("مسودة", "Draft"),
    "PROCESSING": ("جاري الحساب", "Processing"),
    "COMPLETED": ("مكتمل", "Completed"),
    "PAID": ("مدفوع", "Paid"),
}

REQUEST_TYPES = {
    "PERMISSION": ("إذن", "Permission"),
    "MISSION": ("مأمورية", "Business mission"),
    "WORK_FROM_HOME": ("عمل من المنزل", "Work from home"),
    "ATTENDANCE_CORRECTION": ("تصحيح بصمة", "Attendance correction"),
    "SALARY_ADVANCE": ("سلفة", "Salary advance"),
    "SALARY_INCREASE": ("زيادة مرتب", "Salary increase"),
    "SALARY_CERTIFICATE": ("شهادة مفردات مرتب", "Salary certificate"),
    "EXPERIENCE_LETTER": ("شهادة خبرة", "Experience letter"),
    "OTHER": ("أخرى", "Other"),
}

PERMISSION_KINDS = {
    "LATE_ARRIVAL": ("تأخير صباحي", "Late arrival"),
    "EARLY_LEAVE": ("انصراف مبكر", "Early leave"),
    "MID_DAY": ("خروج أثناء اليوم", "Short exit during the day"),
}


def lang_of(request) -> str:
    """?lang=ar|en, else the user's preferred language, else Arabic."""
    lang = (request.query_params.get("lang") if hasattr(request, "query_params") else None) or ""
    if lang not in ("ar", "en"):
        lang = getattr(request.user, "preferred_language", "") or "ar"
    return "en" if lang == "en" else "ar"


class Labels:
    def __init__(self, lang):
        self.lang = lang
        self.i = 1 if lang == "en" else 0

    def __call__(self, key):
        return LABELS[key][self.i]

    def pick(self, table, key, default=""):
        pair = table.get(key)
        return pair[self.i] if pair else (default or key)

    def status(self, code):
        return self.pick(STATUS, code)

    def yes_no(self, value):
        return self("yes") if value else self("no")


# Language of the document being built: fmt() writes "م"/"PM" to match it.
_doc_lang = contextvars.ContextVar("doc_lang", default="ar")


# ─── Formatting ───────────────────────────────────────────────────────────────


def fmt(value) -> str:
    if value is None or value == "":
        return "—"
    if isinstance(value, bool):
        return "+" if value else "—"
    if isinstance(value, Decimal):
        return f"{value:,.2f}"
    if isinstance(value, datetime):
        local = timezone.localtime(value) if timezone.is_aware(value) else value
        return f"{local:%d/%m/%Y} {format_time(local, _doc_lang.get())}"
    if isinstance(value, time):
        return format_time(value, _doc_lang.get())
    if isinstance(value, date):
        return value.strftime("%d/%m/%Y")
    return str(value)


def export_kind(request, default="pdf") -> str:
    """?output=pdf|xlsx (not ?format=, which DRF reserves for renderers)."""
    kind = request.query_params.get("output", default)
    if kind not in ("pdf", "xlsx"):
        from rest_framework.exceptions import ValidationError

        raise ValidationError({"output": "Use pdf or xlsx."})
    return kind


def days(value):
    """Leave days: 3 rather than 3.00, 0.5 stays."""
    value = Decimal(value or 0)
    return int(value) if value == value.to_integral_value() else value.normalize()


def file_response(content: bytes, filename: str, kind: str) -> HttpResponse:
    types = {
        "pdf": "application/pdf",
        "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    }
    response = HttpResponse(content, content_type=types[kind])
    response["Content-Disposition"] = f'attachment; filename="{filename}.{kind}"'
    return response


# ─── PDF ──────────────────────────────────────────────────────────────────────

_fonts = None


def _font_candidates():
    env_regular = getattr(settings, "PDF_FONT_REGULAR", "") or ""
    env_bold = getattr(settings, "PDF_FONT_BOLD", "") or ""
    if env_regular:
        yield env_regular, env_bold or env_regular
    assets = Path(settings.BASE_DIR) / "assets" / "fonts"
    for regular, bold in (("Cairo-Regular.ttf", "Cairo-Bold.ttf"),
                          ("NotoNaskhArabic-Regular.ttf", "NotoNaskhArabic-Bold.ttf"),
                          ("NotoSansArabic-Regular.ttf", "NotoSansArabic-Bold.ttf")):
        yield str(assets / regular), str(assets / bold)
    win = Path("C:/Windows/Fonts")
    yield str(win / "tahoma.ttf"), str(win / "tahomabd.ttf")
    yield str(win / "arial.ttf"), str(win / "arialbd.ttf")
    for base in ("/usr/share/fonts/truetype", "/usr/share/fonts"):
        yield f"{base}/noto/NotoNaskhArabic-Regular.ttf", f"{base}/noto/NotoNaskhArabic-Bold.ttf"
        yield f"{base}/noto/NotoSansArabic-Regular.ttf", f"{base}/noto/NotoSansArabic-Bold.ttf"
        yield f"{base}/dejavu/DejaVuSans.ttf", f"{base}/dejavu/DejaVuSans-Bold.ttf"


def fonts():
    """(regular, bold) font names registered with ReportLab."""
    global _fonts
    if _fonts is not None:
        return _fonts
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    for regular, bold in _font_candidates():
        if not Path(regular).is_file():
            continue
        try:
            pdfmetrics.registerFont(TTFont("DocFont", regular))
            pdfmetrics.registerFont(TTFont("DocFont-Bold", bold if Path(bold).is_file() else regular))
            _fonts = ("DocFont", "DocFont-Bold")
            return _fonts
        except Exception:  # unreadable / unsupported font file
            logger.exception("Could not load PDF font %s", regular)
    logger.warning("No Arabic-capable font found for PDFs; Arabic text will not render. See apps/core/documents.py.")
    _fonts = ("Helvetica", "Helvetica-Bold")
    return _fonts


def _visual(line: str) -> str:
    from bidi.algorithm import get_display

    return get_display(line) if ARABIC.search(line) else line


def shaped_lines(text, font, size, width):
    """Wrap `text` to `width` points and return each line shaped for display."""
    import arabic_reshaper
    from reportlab.lib.utils import simpleSplit

    lines = []
    for raw in str(text).splitlines() or [""]:
        logical = arabic_reshaper.reshape(raw) if ARABIC.search(raw) else raw
        for line in simpleSplit(logical, font, size, width) or [""]:
            lines.append(_visual(line))
    return lines


class PdfDoc:
    """Small layout helper over platypus: headings, key/value grids, tables, signature boxes."""

    def __init__(self, title, lang="ar", landscape=False, subtitle=""):
        from reportlab.lib.pagesizes import A4, landscape as to_landscape

        self.lang = lang
        _doc_lang.set(lang)
        self.rtl = lang == "ar"
        self.t = Labels(lang)
        self.title = title
        self.subtitle = subtitle
        self.pagesize = to_landscape(A4) if landscape else A4
        self.margin = 36
        self.width = self.pagesize[0] - 2 * self.margin
        self.font, self.bold = fonts()
        self.story = []

    # ── text helpers ──
    def _style(self, size=9, bold=False, align=None, color=None, leading=None):
        from reportlab.lib import colors
        from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
        from reportlab.lib.styles import ParagraphStyle

        alignment = {"center": TA_CENTER, "left": TA_LEFT, "right": TA_RIGHT}.get(
            align or ("right" if self.rtl else "left")
        )
        return ParagraphStyle(
            "s", fontName=self.bold if bold else self.font, fontSize=size,
            leading=leading or size * 1.45, alignment=alignment,
            textColor=color or colors.HexColor("#1e293b"),
        )

    def para(self, text, width, size=9, bold=False, align=None, color=None):
        from reportlab.platypus import Paragraph

        font = self.bold if bold else self.font
        # wrap inside the cell's padding (6pt each side): if ReportLab had to re-wrap
        # an already reordered line, Arabic words would come out in reverse
        lines = shaped_lines(fmt(text) if not isinstance(text, str) else (text or "—"), font, size, max(width - 14, 10))
        markup = "<br/>".join(escape(x) for x in lines) if any(x.strip() for x in lines) else "&nbsp;"
        return Paragraph(markup, self._style(size, bold, align, color))

    def _row(self, cells):
        return list(reversed(cells)) if self.rtl else cells

    # ── blocks ──
    def heading(self, text):
        from reportlab.lib import colors
        from reportlab.platypus import Spacer, Table, TableStyle

        cell = self.para(text, self.width, size=11, bold=True, color=colors.HexColor("#4c1d95"))
        table = Table([[cell]], colWidths=[self.width])
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f1f0fb")),
            ("LINEBELOW", (0, 0), (-1, -1), 1.2, colors.HexColor("#7c3aed")),
            ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        self.story += [Spacer(1, 10), table, Spacer(1, 6)]

    def fields(self, pairs, cols=2):
        """Label/value grid; `pairs` = [(label, value)], value None → a blank line to fill by hand."""
        from reportlab.lib import colors
        from reportlab.platypus import Table, TableStyle

        label_w = self.width / cols * 0.38
        value_w = self.width / cols - label_w
        rows, row = [], []
        for label, value in pairs:
            row.append(self.para(label or NBSP, label_w, size=9, bold=True, color=colors.HexColor("#475569")))
            row.append(self.para(NBSP if value is None else value, value_w, size=9.5))
            if len(row) == cols * 2:
                rows.append(self._row(row))
                row = []
        if row:
            row += [""] * (cols * 2 - len(row))
            rows.append(self._row(row))
        widths = self._row([label_w, value_w] * cols)
        table = Table(rows, colWidths=widths)
        style = [
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]
        value_cols = [i for i, w in enumerate(widths) if w == value_w]
        for c in value_cols:
            style.append(("LINEBELOW", (c, 0), (c, -1), 0.5, colors.HexColor("#cbd5e1")))
        table.setStyle(TableStyle(style))
        self.story.append(table)

    def checklist(self, label, options, cols=3):
        """A label followed by tick boxes, e.g. the leave types on a paper form."""
        from reportlab.lib import colors
        from reportlab.platypus import Flowable, Table, TableStyle

        class Box(Flowable):
            def wrap(self, *_):
                return 9, 9

            def draw(self):
                self.canv.setStrokeColor(colors.HexColor("#475569"))
                self.canv.rect(0, 0, 9, 9)

        if not options:  # nothing to tick: a line to write on instead
            self.fields([(label, None)], cols=1)
            return
        label_w = self.width / 2 * 0.38
        box_w = 14
        opt_w = (self.width - label_w) / cols - box_w
        rows = []
        for i in range(0, len(options), cols):
            chunk = options[i:i + cols]
            cells = []
            for opt in chunk:
                cells += [Box(), self.para(opt, opt_w, size=9)]
            cells += ["", ""] * (cols - len(chunk))
            head = self.para(label if i == 0 else NBSP, label_w, size=9, bold=True, color=colors.HexColor("#475569"))
            rows.append(self._row([head, *cells]))
        table = Table(rows, colWidths=self._row([label_w, *([box_w, opt_w] * cols)]))
        table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                                   ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
        self.story.append(table)

    def text(self, text, size=9.5, color=None):
        from reportlab.platypus import Spacer

        self.story += [self.para(text, self.width, size=size, color=color), Spacer(1, 4)]

    def table(self, headers, rows, widths=None, totals=None, size=8):
        """Data table; `widths` are relative weights. Numbers are right/left aligned per direction."""
        from reportlab.lib import colors
        from reportlab.platypus import Table, TableStyle

        n = len(headers)
        weights = widths or [1] * n
        unit = self.width / sum(weights)
        col_w = [w * unit for w in weights]

        def cell(v, w, bold=False):
            if v == "":
                v = NBSP
            num = isinstance(v, (int, float, Decimal)) and not isinstance(v, bool)
            return self.para(v, w, size=size, bold=bold, align=("left" if self.rtl else "right") if num else None)

        data = [self._row([self.para(h, w, size=size, bold=True, color=colors.white) for h, w in zip(headers, col_w)])]
        data += [self._row([cell(v, w) for v, w in zip(r, col_w)]) for r in rows]
        if totals:
            data.append(self._row([cell(v, w, bold=True) for v, w in zip(totals, col_w)]))
        table = Table(data, colWidths=self._row(col_w), repeatRows=1)
        style = [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#5b21b6")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#d4d4d8")),
            ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1 if not totals else -2), [colors.white, colors.HexColor("#f8fafc")]),
        ]
        if totals:
            style.append(("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#ede9fe")))
        table.setStyle(TableStyle(style))
        self.story.append(table)

    def signatures(self, roles):
        """Boxes with name / signature / date lines for each signing role."""
        from reportlab.lib import colors
        from reportlab.platypus import Spacer, Table, TableStyle

        t = self.t
        w = self.width / len(roles)
        cells = []
        for role in roles:
            lines = [[self.para(role, w - 12, size=9.5, bold=True, align="center")]]
            for key in ("sig_name", "sig_signature", "sig_date"):
                lines.append([self.para(f"{t(key)}: ..............................", w - 12, size=8.5)])
            inner = Table(lines, colWidths=[w - 12])
            inner.setStyle(TableStyle([("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
            cells.append(inner)
        table = Table([self._row(cells)], colWidths=[w] * len(roles))
        table.setStyle(TableStyle([
            ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#a1a1aa")),
            ("INNERGRID", (0, 0), (-1, -1), 0.6, colors.HexColor("#a1a1aa")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        self.story += [Spacer(1, 14), table]

    def spacer(self, h=8):
        from reportlab.platypus import Spacer

        self.story.append(Spacer(1, h))

    # ── page chrome ──
    def _decorate(self, canvas, doc):
        from reportlab.lib import colors

        import arabic_reshaper

        def draw(text, x, y, font, size, align):
            text = _visual(arabic_reshaper.reshape(text)) if ARABIC.search(text) else text
            canvas.setFont(font, size)
            {"right": canvas.drawRightString, "left": canvas.drawString, "center": canvas.drawCentredString}[align](x, y, text)

        w, h = self.pagesize
        m = self.margin
        start, end = ("right", "left") if self.rtl else ("left", "right")
        x_start, x_end = (w - m, m) if self.rtl else (m, w - m)
        canvas.saveState()
        canvas.setFillColor(colors.HexColor("#5b21b6"))
        canvas.rect(0, h - 6, w, 6, fill=1, stroke=0)
        canvas.setFillColor(colors.HexColor("#1e293b"))
        from .utils import company_logo_path, company_name

        logo, logo_w = company_logo_path(), 0
        if logo:
            from reportlab.lib.utils import ImageReader

            try:
                image = ImageReader(logo)
                iw, ih = image.getSize()
                logo_h = 30
                logo_w = min(logo_h * iw / ih, 120)
                x = x_start - logo_w if self.rtl else x_start
                canvas.drawImage(image, x, h - 48, width=logo_w, height=logo_h, mask="auto", preserveAspectRatio=True)
                logo_w += 8
            except Exception:  # a broken file must not stop the document
                logo_w = 0
        name_x = x_start - logo_w if self.rtl else x_start + logo_w
        draw(company_name(self.lang), name_x, h - 30, self.bold, 13, start)
        draw(self.title, x_end, h - 30, self.bold, 13, end)
        canvas.setFillColor(colors.HexColor("#64748b"))
        if self.subtitle:
            draw(self.subtitle, x_end, h - 45, self.font, 8.5, end)
        draw(f"{self.t('printed_on')}: {fmt(timezone.now())}", name_x, h - 45, self.font, 8.5, start)
        canvas.setStrokeColor(colors.HexColor("#e2e8f0"))
        canvas.line(m, h - 52, w - m, h - 52)
        canvas.line(m, 30, w - m, 30)
        draw(f"{self.t('page')} {doc.page}", w / 2, 18, self.font, 8, "center")
        canvas.restoreState()

    def _company(self):
        from .utils import company_name

        return company_name(self.lang)

    def build(self) -> bytes:
        from reportlab.platypus import SimpleDocTemplate

        buf = io.BytesIO()
        doc = SimpleDocTemplate(
            buf, pagesize=self.pagesize, title=self.title, author=self._company(),
            leftMargin=self.margin, rightMargin=self.margin, topMargin=62, bottomMargin=42,
        )
        doc.build(self.story or [self.para("—", self.width)], onFirstPage=self._decorate, onLaterPages=self._decorate)
        return buf.getvalue()


def employee_section(doc: PdfDoc, employee=None):
    """Standard "employee details" block; blank lines when `employee` is None (paper form)."""
    t = doc.t
    doc.heading(t("employee_data"))
    if employee is None:
        doc.fields([(t(k), None) for k in ("employee", "employee_code", "department", "designation")])
        return
    manager = employee.reports_to.full_name if employee.reports_to_id else (
        employee.department.head.get_full_name() if employee.department_id and employee.department.head_id else ""
    )
    doc.fields([
        (t("employee"), employee.full_name), (t("employee_code"), employee.code),
        (t("department"), employee.department_name), (t("designation"), employee.designation_title),
        (t("joined"), employee.date_of_joining), (t("manager"), manager or "—"),
    ])


def approval_section(doc: PdfDoc, obj):
    """Status + who approved when, for leave and HR requests."""
    t = doc.t
    doc.heading(t("approval_flow"))
    manager = obj.manager_approved_by.get_full_name() if obj.manager_approved_by_id else None
    reviewer = obj.reviewed_by.get_full_name() if obj.reviewed_by_id else None
    doc.fields([
        (t("status"), t.status(obj.status)),
        (t("submitted_at"), obj.created_at),
        (t("manager_approval"), f"{manager} — {fmt(obj.manager_approved_at)}" if manager else "—"),
        (t("hr_review"), f"{reviewer} — {fmt(obj.review_date)}" if reviewer else "—"),
    ])
    if obj.review_remarks:
        doc.fields([(t("remarks"), obj.review_remarks)], cols=1)
    if obj.created_by_id and obj.created_by_id != obj.employee.user_id:
        doc.fields([(t("entered_by"), obj.created_by.get_full_name())], cols=1)


def report_stem(prefix, start=None, end=None):
    """File name for a report: the filtered period, or today's date."""
    if start or end:
        return f"{prefix}_{start or 'start'}_{end or timezone.localdate()}"
    return f"{prefix}_{timezone.localdate()}"


def range_text(t: Labels, start, end):
    """"from A to B" in words: an arrow would point the wrong way in Arabic."""
    return f"{t('from')} {start} {t('to')} {end}"


def date_range_label(t: Labels, start, end):
    if not start and not end:
        return t("all")
    return range_text(t, fmt(start) if start else "…", fmt(end) if end else "…")


# ─── Excel ────────────────────────────────────────────────────────────────────


def xlsx(sheets, lang="ar", title="") -> bytes:
    from .utils import company_name

    """
    `sheets` = [(name, headers, rows, totals_or_None)]. Numbers stay numeric
    (summable in Excel); dates become real dates.
    """
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    _doc_lang.set(lang)
    clock = "h:mm AM/PM" if time_format() == "12h" else "hh:mm"
    wb = Workbook()
    wb.remove(wb.active)
    header_fill = PatternFill("solid", fgColor="5B21B6")
    total_fill = PatternFill("solid", fgColor="EDE9FE")
    for name, headers, rows, totals in sheets:
        ws = wb.create_sheet(name[:31])
        ws.sheet_view.rightToLeft = lang == "ar"
        start = 1
        if title:
            ws.cell(row=1, column=1, value=f"{company_name(lang)} — {title}").font = Font(bold=True, size=13)
            start = 3
        for c, h in enumerate(headers, 1):
            cell = ws.cell(row=start, column=c, value=h)
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        widths = [len(str(h)) for h in headers]
        for r, row in enumerate(rows, start + 1):
            for c, value in enumerate(row, 1):
                cell = ws.cell(row=r, column=c, value=_xl(value))
                if isinstance(value, Decimal):
                    cell.number_format = "#,##0.00"
                elif isinstance(value, datetime):
                    cell.number_format = f"dd/mm/yyyy {clock}"
                elif isinstance(value, time):
                    cell.number_format = clock
                elif isinstance(value, date):
                    cell.number_format = "dd/mm/yyyy"
                widths[c - 1] = max(widths[c - 1], min(len(fmt(value)), 60))
        if totals:
            r = start + len(rows) + 1
            for c, value in enumerate(totals, 1):
                cell = ws.cell(row=r, column=c, value=_xl(value))
                cell.font = Font(bold=True)
                cell.fill = total_fill
                if isinstance(value, Decimal):
                    cell.number_format = "#,##0.00"
        for c, w in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(c)].width = max(10, w + 3)
        ws.freeze_panes = ws.cell(row=start + 1, column=1)
        if rows:
            ws.auto_filter.ref = f"A{start}:{get_column_letter(len(headers))}{start + len(rows)}"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _xl(value):
    if isinstance(value, datetime) and timezone.is_aware(value):
        return timezone.localtime(value).replace(tzinfo=None)
    if value is None:
        return ""
    return value
