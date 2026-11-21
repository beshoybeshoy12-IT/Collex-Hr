"""
Custody receipt acknowledgment (إقرار استلام عهدة): printed at handover and
signed by the employee, the person handing over and HR.
"""
from apps.core.documents import Labels, PdfDoc, employee_section, fmt

from .models import AssetAssignment, AssetCategory

TEXT = {
    "title": ("إقرار استلام عهدة", "Custody receipt acknowledgment"),
    "custody": ("بيانات العهدة", "Custody details"),
    "handover": ("بيانات التسليم", "Handover details"),
    "pledge": ("الإقرار", "Acknowledgment"),
    "code": ("رمز العهدة", "Custody code"),
    "name": ("العهدة", "Custody"),
    "purpose": ("الغرض", "Purpose"),
    "category": ("الفئة", "Category"),
    "kind": ("النوع", "Kind"),
    "serial": ("الرقم التسلسلي", "Serial number"),
    "condition": ("الحالة عند التسليم", "Condition at handover"),
    "value": ("القيمة", "Value"),
    "amount": ("المبلغ المسلَّم", "Amount handed over"),
    "date": ("تاريخ التسليم", "Handover date"),
    "by": ("سلّمها", "Handed over by"),
    "store": ("من مخزن", "From store"),
    "notes": ("ملاحظات", "Notes"),
    "currency": ("ج.م", "EGP"),
    "sig_employee": ("توقيع المستلم", "Recipient's signature"),
    "sig_hr": ("اعتماد الموارد البشرية", "HR approval"),
}
KINDS = {"ITEM": ("عينية", "Item"), "CASH": ("نقدية", "Cash")}
CONDITIONS = {
    "NEW": ("جديدة", "New"), "USED": ("مستخدمة", "Used"), "GOOD": ("جيدة", "Good"),
    "FAIR": ("مقبولة", "Fair"), "DAMAGED": ("تالفة", "Damaged"), "DISPOSED": ("مُستبعَدة", "Disposed"),
}
PLEDGE = {
    "ITEM": (
        "أقرّ أنا {name}، الرقم الوظيفي {code}، بأنني استلمت العهدة الموضحة أعلاه بتاريخ {date} بحالة «{condition}»، "
        "وأتعهد بالمحافظة عليها واستخدامها في أغراض العمل فقط، وعدم التصرف فيها أو تسليمها إلى الغير، "
        "وبإعادتها إلى الشركة عند طلبها أو عند انتهاء خدمتي بالحالة التي استلمتها بها مع مراعاة الاستهلاك الطبيعي، "
        "وأتحمل قيمة ما يتلف منها أو يُفقد بسبب إهمالي أو تقصيري، وذلك وفقًا لأحكام القانون ولائحة الشركة.",
        "I, {name}, employee code {code}, acknowledge that on {date} I received the custody described above in "
        "“{condition}” condition. I undertake to look after it, use it for work only, not dispose of it or hand it "
        "to others, and return it to the company on request or at the end of my service in the condition I received "
        "it, fair wear and tear excepted. I bear the value of any loss or damage caused by my negligence, in "
        "accordance with the law and company rules.",
    ),
    "CASH": (
        "أقرّ أنا {name}، الرقم الوظيفي {code}، بأنني استلمت مبلغًا قدره {amount} {currency} بتاريخ {date} "
        "عهدةً نقديةً لغرض «{purpose}»، وأتعهد بصرفه في هذا الغرض فقط، وتقديم المستندات المؤيدة للصرف، "
        "وتسوية العهدة وردّ ما يتبقى منها عند انتهاء الغرض أو عند طلبها، وأتحمل أي عجز فيها لا تؤيده مستندات، "
        "وذلك وفقًا لأحكام القانون ولائحة الشركة.",
        "I, {name}, employee code {code}, acknowledge that on {date} I received the sum of {amount} {currency} as "
        "cash custody for “{purpose}”. I undertake to spend it for that purpose only, provide the supporting "
        "documents, and settle the custody and hand back the remainder when the purpose is done or on request. "
        "I bear any shortage not supported by documents, in accordance with the law and company rules.",
    ),
}


class T(Labels):
    def __call__(self, key):
        pair = TEXT.get(key)
        return pair[self.i] if pair else super().__call__(key)


def acknowledgment(a: AssetAssignment, lang) -> bytes:
    t = T(lang)
    asset, employee = a.asset, a.employee
    kind = asset.category.kind
    cash = kind == AssetCategory.Kind.CASH
    doc = PdfDoc(t("title"), lang, subtitle=asset.asset_tag)
    employee_section(doc, employee)

    doc.heading(t("custody"))
    pairs = [
        (t("code"), asset.asset_tag), (t("purpose") if cash else t("name"), asset.name),
        (t("category"), asset.category.name), (t("kind"), t.pick(KINDS, kind)),
    ]
    if not cash:
        pairs += [(t("serial"), asset.serial_number or "—"), (t("value"), f"{fmt(asset.purchase_cost)} {t('currency')}")]
    pairs += [(f["label"], asset.specs[f["key"]]) for f in asset.category.fields if asset.specs.get(f["key"])]
    doc.fields(pairs)

    doc.heading(t("handover"))
    handover = [(t("date"), a.assigned_date)]
    if cash:
        handover.append((t("amount"), f"{fmt(a.amount)} {t('currency')}"))
    else:
        handover.append((t("condition"), t.pick(CONDITIONS, a.handover_condition or asset.condition)))
        if asset.store_id:
            handover.append((t("store"), asset.store.name))
    handover.append((t("by"), (a.assigned_by.get_full_name() or a.assigned_by.email) if a.assigned_by_id else "—"))
    doc.fields(handover)
    if a.notes:
        doc.fields([(t("notes"), a.notes)], cols=1)

    doc.heading(t("pledge"))
    doc.text(t.pick(PLEDGE, kind).format(
        name=employee.full_name, code=employee.code, date=fmt(a.assigned_date),
        condition=t.pick(CONDITIONS, a.handover_condition or asset.condition),
        amount=fmt(a.amount), currency=t("currency"), purpose=asset.name,
    ), size=10.5)

    _signatures(doc, t, [(t("sig_employee"), employee.full_name), (t("sig_hr"), "")])
    return doc.build()


def _signatures(doc, t, blocks):
    """Signature blocks side by side: a title over an accent rule, then name / signature / date lines."""
    from reportlab.lib import colors
    from reportlab.platypus import Spacer, Table, TableStyle

    gap = 36
    col = (doc.width - gap) / len(blocks)
    cells = []
    for title, name in blocks:
        line = "_" * 34
        rows = [
            [doc.para(title, col, size=11, bold=True, align="center", color=colors.HexColor("#3b0764"))],
            [doc.para(f"{t('sig_name')}:  {name or line}", col, size=10)],
            [doc.para(f"{t('sig_signature')}:  {line}", col, size=10)],
            [doc.para(f"{t('sig_date')}:  {line}", col, size=10)],
        ]
        inner = Table(rows, colWidths=[col])
        inner.setStyle(TableStyle([
            ("LINEBELOW", (0, 0), (0, 0), 1.2, colors.HexColor("#7c3aed")),
            ("BOTTOMPADDING", (0, 0), (0, 0), 8),
            ("TOPPADDING", (0, 1), (-1, -1), 14),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ]))
        cells.append(inner)
    row = doc._row(cells)
    widths = [col] * len(blocks)
    # a spacer column between the blocks
    spaced, spaced_w = [], []
    for i, (cell, w) in enumerate(zip(row, widths)):
        if i:
            spaced.append("")
            spaced_w.append(gap)
        spaced.append(cell)
        spaced_w.append(w)
    table = Table([spaced], colWidths=spaced_w)
    table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                               ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    doc.story += [Spacer(1, 28), table]
