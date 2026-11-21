"""Performance reviews, announcements, assets, documents, holidays, celebrations."""

from datetime import date

import pytest

from apps.assets.models import Asset, AssetCategory
from apps.employees.models import EmployeeDocument
from apps.notifications.models import Notification

from .conftest import client_for

pytestmark = pytest.mark.django_db


def test_performance_review_flow(hr, manager, employee):
    c_hr = client_for(hr)
    cycle = c_hr.post("/api/v1/performance/cycles/", {
        "name": "2026 H2", "start_date": "2026-07-01", "end_date": "2026-12-31",
    }, format="json").data
    goal = client_for(manager).post("/api/v1/performance/goals/", {
        "cycle": cycle["id"], "employee": str(employee.id), "title": "Ship mobile app", "weight": 2,
    }, format="json")
    assert goal.status_code == 201, goal.data
    assert c_hr.post(f"/api/v1/performance/cycles/{cycle['id']}/open/").data["data"]["reviews_created"] == 3  # hr, manager, employee

    c_emp = client_for(employee)
    review = c_emp.get("/api/v1/me/reviews/").data["data"][0]
    assert str(review["reviewer"]) == str(manager.user.id)
    r = c_emp.post(f"/api/v1/performance/reviews/{review['id']}/self-review/", {
        "rating": 4, "comments": "Good half", "goals": [{"id": goal.data["id"], "progress": 80}],
    }, format="json")
    assert r.status_code == 200 and r.data["data"]["status"] == "MANAGER_REVIEW"

    todo = client_for(manager).get("/api/v1/performance/reviews/to-review/").data
    assert todo["count"] == 1
    r = client_for(manager).post(f"/api/v1/performance/reviews/{review['id']}/manager-review/", {
        "rating": 5, "strengths": "Ownership", "goals": [{"id": goal.data["id"], "manager_rating": 4}],
    }, format="json")
    assert r.data["data"]["status"] == "COMPLETED"
    assert r.data["data"]["final_score"] == "4.30"  # 4×0.7 + 5×0.3
    assert c_emp.post(f"/api/v1/performance/reviews/{review['id']}/acknowledge/").status_code == 200

    # employees cannot set goals
    assert c_emp.post("/api/v1/performance/goals/", {
        "cycle": cycle["id"], "employee": str(employee.id), "title": "x",
    }, format="json").status_code == 403


def test_announcements_targeting(hr, employee, outsider, dept):
    c_hr = client_for(hr)
    r = c_hr.post("/api/v1/notifications/announcements/", {
        "title": "Engineering offsite", "body": "Thursday", "audience": "DEPARTMENTS", "departments": [str(dept.id)],
    }, format="json")
    assert r.status_code == 201, r.data
    assert client_for(employee).get("/api/v1/notifications/announcements/").data["count"] == 1
    assert client_for(outsider).get("/api/v1/notifications/announcements/").data["count"] == 0
    assert Notification.objects.filter(user=employee.user, category="ANNOUNCEMENT").exists()
    assert not Notification.objects.filter(user=outsider.user, category="ANNOUNCEMENT").exists()
    ann_id = r.data["id"]
    client_for(employee).post(f"/api/v1/notifications/announcements/{ann_id}/mark-read/")
    assert client_for(employee).get("/api/v1/notifications/announcements/").data["results"][0]["is_read"] is True
    # employees can't post
    assert client_for(employee).post("/api/v1/notifications/announcements/", {"title": "x", "body": "y"},
                                     format="json").status_code == 403


def test_asset_assign_and_return(hr, employee):
    from apps.assets.models import AssetStore

    cat = AssetCategory.objects.create(name="Laptop", code_prefix="LT")
    asset = Asset.objects.create(name="ThinkPad", category=cat, store=AssetStore.objects.create(name="Main"))
    assert asset.asset_tag == "LT-0001"
    c = client_for(hr)
    r = c.post("/api/v1/assets/assignments/", {"asset": str(asset.id), "employee": str(employee.id),
                                               "assigned_date": "2026-10-01"}, format="json")
    assert r.status_code == 201, r.data
    assert c.post("/api/v1/assets/assignments/", {"asset": str(asset.id), "employee": str(employee.id),
                                                  "assigned_date": "2026-10-01"}, format="json").status_code == 400
    assert client_for(employee).get("/api/v1/me/assets/").data["data"][0]["asset_tag"] == "LT-0001"
    assert str(c.get(f"/api/v1/assets/{asset.id}/").data["holder"]["employee"]) == str(employee.id)
    # not before the handover; cash-only settlement refused for an item
    url = f"/api/v1/assets/assignments/{r.data['id']}"
    assert c.post(f"{url}/return/", {"returned_date": "2026-09-30"}, format="json").status_code == 400
    assert c.post(f"{url}/settle/", {"settled_date": "2026-10-05", "spent_amount": 0, "returned_amount": 0},
                  format="json").status_code == 400
    r = c.post(f"{url}/return/", {"returned_date": "2026-10-05", "condition": "DAMAGED", "notes": "Cracked screen"},
               format="json")
    assert r.status_code == 200, r.data
    assert r.data["state"] == "RETURNED" and r.data["returned_date"] == "2026-10-05"
    asset.refresh_from_db()
    assert asset.status == "AVAILABLE" and asset.condition == "DAMAGED"
    # history stays: the custody can't be deleted any more
    assert c.delete(f"/api/v1/assets/{asset.id}/").status_code == 400


def test_custody_codes_serials_and_specs(hr):
    c = client_for(hr)
    r = c.post("/api/v1/assets/categories/", {
        "name": "Computers", "kind": "ITEM", "code_prefix": "pc", "requires_serial": True,
        "fields": [{"key": "ram", "label": "RAM", "type": "number", "required": True},
                   {"key": "warranty", "label": "Warranty until", "type": "date"}],
    }, format="json")
    assert r.status_code == 201, r.data
    cat = r.data["id"]
    assert r.data["code_prefix"] == "PC" and r.data["next_code"] == "PC-0001"
    body = {"name": "Dell", "category": cat, "specs": {"ram": "16"}}
    assert "store" in c.post("/api/v1/assets/", {**body, "serial_number": "S0"}, format="json").data["error"]["details"]
    body["store"] = c.post("/api/v1/assets/stores/", {"name": "Main store"}, format="json").data["id"]
    assert "serial_number" in c.post("/api/v1/assets/", body, format="json").data["error"]["details"]
    assert "specs" in c.post("/api/v1/assets/", {**body, "serial_number": "S1", "specs": {"ram": "lots"}},
                             format="json").data["error"]["details"]
    first = c.post("/api/v1/assets/", {**body, "serial_number": "S1", "asset_tag": "HACK"}, format="json")
    assert first.status_code == 201, first.data
    assert first.data["asset_tag"] == "PC-0001" and first.data["specs"] == {"ram": "16"}
    assert c.post("/api/v1/assets/", {**body, "serial_number": "S1"}, format="json").status_code == 400  # serial taken
    second = c.post("/api/v1/assets/", {**body, "serial_number": "S2"}, format="json")
    assert second.data["asset_tag"] == "PC-0002"
    # a deleted custody's code is never handed out again
    c.delete(f"/api/v1/assets/{second.data['id']}/")
    assert c.post("/api/v1/assets/", {**body, "serial_number": "S3"}, format="json").data["asset_tag"] == "PC-0003"
    # prefix is fixed once codes exist
    assert c.patch(f"/api/v1/assets/categories/{cat}/", {"code_prefix": "CMP"}, format="json").status_code == 400


def test_cash_custody_settlement(hr, employee):
    c = client_for(hr)
    cat = c.post("/api/v1/assets/categories/", {"name": "Petty cash", "kind": "CASH", "code_prefix": "CASH"},
                 format="json").data["id"]
    # cash isn't stocked: it is issued to an employee in one step
    assert c.post("/api/v1/assets/", {"name": "x", "category": cat, "purchase_cost": "5"}, format="json").status_code == 400
    r = c.post("/api/v1/assets/issue-cash/", {"category": cat, "name": "Purchasing petty cash", "employee": str(employee.id),
                                              "assigned_date": "2026-10-01", "amount": "5000"}, format="json")
    assert r.status_code == 201, r.data
    fund = r.data
    assert fund["asset_tag"] == "CASH-0001" and fund["status"] == "ASSIGNED" and fund["holder"]["amount"] == "5000.00"
    assert c.get("/api/v1/assets/summary/").data["cash_out"] == 5000
    url = f"/api/v1/assets/assignments/{fund['holder']['id']}"
    assert c.post(f"{url}/return/", {"returned_date": "2026-10-10"}, format="json").status_code == 400
    r = c.post(f"{url}/settle/", {"settled_date": "2026-10-10", "spent_amount": "4200", "returned_amount": "500",
                                  "shortage_resolution": "ACCOUNTS", "notes": "Receipts attached"}, format="json")
    assert r.status_code == 200, r.data
    assert r.data["state"] == "SETTLED" and r.data["balance"] == "300.00"  # shortage on the employee
    # settled = closed for good: kept as the record, never handed over or edited again
    detail = c.get(f"/api/v1/assets/{fund['id']}/").data
    assert detail["status"] == "SETTLED" and detail["locked"] and detail["last"]["spent_amount"] == "4200.00"
    assert c.post("/api/v1/assets/assignments/", {"asset": fund["id"], "employee": str(employee.id),
                                                  "assigned_date": "2026-10-11"}, format="json").status_code == 400
    assert c.patch(f"/api/v1/assets/{fund['id']}/", {"name": "changed"}, format="json").status_code == 400
    assert c.delete(f"/api/v1/assets/{fund['id']}/").status_code == 400
    log = c.get("/api/v1/assets/assignments/", {"asset__category__kind": "CASH"}).data["results"]
    assert len(log) == 1 and log[0]["returned_date"] == "2026-10-10"


def test_document_expiry_task(hr, employee, freezer):
    from apps.employees.tasks import notify_expiring_documents

    freezer.move_to("2026-10-05 08:00:00+00:00")
    EmployeeDocument.objects.create(employee=employee, doc_type="PASSPORT", title="Passport",
                                    expiry_date=date(2026, 10, 20))
    assert notify_expiring_documents()["notified"] == 1
    assert notify_expiring_documents()["notified"] == 0  # only once
    assert hr.user.notifications.filter(category="DOCUMENT").exists()
    assert employee.user.notifications.filter(category="DOCUMENT").exists()


def test_holidays_api(hr, employee):
    r = client_for(hr).post("/api/v1/attendance/holidays/", {"name": "Eid", "date": "2027-03-20",
                                                             "end_date": "2027-03-22"}, format="json")
    assert r.status_code == 201
    assert client_for(employee).post("/api/v1/attendance/holidays/", {"name": "x", "date": "2027-01-01"},
                                     format="json").status_code == 403
    assert client_for(employee).get("/api/v1/me/holidays/?year=2027").data["data"][0]["name"] == "Eid"


def test_celebrations(hr, employee, freezer):
    freezer.move_to("2026-10-05 08:00:00+00:00")
    employee.date_of_birth = date(1995, 10, 7)
    employee.save()
    r = client_for(hr).get("/api/v1/employees/celebrations/?days=7")
    assert any(c["type"] == "birthday" and c["employee_name"] == employee.full_name for c in r.data["data"])


def test_seed_demo_command_roundtrip(db, monkeypatch):
    monkeypatch.setattr("apps.core.management.commands.seed_demo.DEMO_PASSWORD", "test-only-demo-pass")
    from django.core.management import call_command

    from apps.accounts.models import User
    from apps.employees.models import Employee

    call_command("seed_demo")
    call_command("seed_demo")  # idempotent
    assert Employee.objects.filter(user__email__endswith="@demo.collex.local").count() == 7
    call_command("seed_demo", "--remove")
    assert not User.objects.filter(email__endswith="@demo.collex.local").exists()


def test_announcement_in_dashboard_bell(hr, employee, outsider, dept):
    from apps.accounts.models import User

    owner = User.objects.create_superuser("owner@x.com", "Owner-pass-123!")  # dashboard only, no employee file
    outsider.user.web_enabled = True  # a dashboard user outside the audience
    outsider.user.save()
    api = client_for(hr)
    body = {"title": "IT only", "body": "x", "audience": "DEPARTMENTS", "departments": [str(dept.id)]}

    api.post("/api/v1/notifications/announcements/", {**body, "notify_web": False}, format="json")
    got = set(Notification.objects.filter(title="IT only").values_list("user__email", flat=True))
    assert employee.user.email in got and owner.email not in got and outsider.user.email not in got

    api.post("/api/v1/notifications/announcements/", {**body, "title": "Everyone on the web"}, format="json")
    sent = Notification.objects.filter(title="Everyone on the web")
    assert {owner.email, outsider.user.email, employee.user.email} <= set(sent.values_list("user__email", flat=True))
    # the bell links to the announcements tab; app-only staff never get a web link
    assert sent.get(user=owner).link == "/dashboard/organization?tab=announcements"
    assert sent.get(user=employee.user).link is None


def _cash_handover(c, employee, amount="1000"):
    cat = c.post("/api/v1/assets/categories/", {"name": "Petty", "kind": "CASH", "code_prefix": "PT"}, format="json").data["id"]
    fund = c.post("/api/v1/assets/issue-cash/", {"category": cat, "name": "Petty", "employee": str(employee.id),
                                                 "assigned_date": "2026-10-01", "amount": amount}, format="json").data
    return f"/api/v1/assets/assignments/{fund['holder']['id']}"


def _png(size=(2400, 1200)):
    from io import BytesIO

    from django.core.files.uploadedfile import SimpleUploadedFile
    from PIL import Image

    out = BytesIO()
    Image.new("RGB", size, (200, 30, 30)).save(out, "PNG")
    return SimpleUploadedFile("invoice 1.png", out.getvalue(), content_type="image/png")


def test_cash_shortage_needs_a_resolution_and_salary_deduction_schedules_it(hr, employee):
    from apps.payroll.models import Loan

    c = client_for(hr)
    url = _cash_handover(c, employee)
    body = {"settled_date": "2026-10-10", "spent_amount": "700", "returned_amount": "100"}
    assert "shortage_resolution" in c.post(f"{url}/settle/", body, format="json").data["error"]["details"]
    assert "shortage_reason" in c.post(f"{url}/settle/", {**body, "shortage_resolution": "OTHER"},
                                       format="json").data["error"]["details"]
    r = c.post(f"{url}/settle/", {**body, "shortage_resolution": "SALARY_DEDUCTION", "deduction_installments": 2},
               format="json")
    assert r.status_code == 200, r.data
    assert r.data["balance"] == "200.00" and r.data["shortage_installments"] == 2
    loan = Loan.objects.get(employee=employee)
    assert loan.amount == 200 and loan.installment_set.count() == 2


def test_settlement_receipts_are_limited_and_shrunk(hr, employee):
    from django.core.files.uploadedfile import SimpleUploadedFile

    c = client_for(hr)
    url = _cash_handover(c, employee)
    body = {"settled_date": "2026-10-10", "spent_amount": "1000", "returned_amount": "0"}
    fake = SimpleUploadedFile("virus.pdf", b"MZ\x90\x00 not a pdf", content_type="application/pdf")
    assert c.post(f"{url}/settle/", {**body, "files": [fake]}, format="multipart").status_code == 400
    six = [SimpleUploadedFile(f"r{i}.pdf", b"%PDF-1.4 x", content_type="application/pdf") for i in range(6)]
    assert c.post(f"{url}/settle/", {**body, "files": six}, format="multipart").status_code == 400
    pdf = SimpleUploadedFile("receipt.pdf", b"%PDF-1.4 receipt", content_type="application/pdf")
    r = c.post(f"{url}/settle/", {**body, "files": [_png(), pdf]}, format="multipart")
    assert r.status_code == 200, r.data
    files = r.data["attachments"]
    assert [f["name"] for f in files] == ["invoice 1.jpg", "receipt.pdf"]
    got = c.get(f"{url}/files/{files[0]['id']}/")
    assert got.status_code == 200 and got["Content-Type"] == "image/jpeg"
    from io import BytesIO

    from PIL import Image

    assert max(Image.open(BytesIO(b"".join(got.streaming_content))).size) == 1600
    assert client_for(employee).get(f"{url}/files/{files[0]['id']}/").status_code == 403


def test_items_live_in_stores_and_dates_are_not_in_the_future(hr, employee):
    from apps.assets.models import AssetStore

    c = client_for(hr)
    main, it_room = AssetStore.objects.create(name="Main"), AssetStore.objects.create(name="IT room")
    cat = AssetCategory.objects.create(name="Laptops", code_prefix="LT")
    laptop = Asset.objects.create(name="ThinkPad", category=cat, store=main)
    in_store = c.get("/api/v1/assets/", {"where": "store"}).data["results"]
    assert [a["asset_tag"] for a in in_store] == ["LT-0001"] and in_store[0]["store_name"] == "Main"
    from datetime import timedelta

    from apps.core.utils import local_today

    tomorrow = str(local_today() + timedelta(days=1))
    body = {"asset": str(laptop.id), "employee": str(employee.id)}
    assert c.post("/api/v1/assets/assignments/", {**body, "assigned_date": tomorrow}, format="json").status_code == 400
    r = c.post("/api/v1/assets/assignments/", {**body, "assigned_date": "2026-10-20"}, format="json")
    assert r.status_code == 201, r.data
    assert c.get("/api/v1/assets/", {"where": "store"}).data["count"] == 0
    assert c.get("/api/v1/assets/", {"where": "employees"}).data["count"] == 1
    laptop.refresh_from_db()
    assert laptop.store is None  # left the store with the employee
    holder = c.get("/api/v1/assets/", {"where": "employees"}).data["results"][0]["holder"]
    assert holder["assigned_by_name"] == (hr.user.get_full_name() or hr.user.email)  # the dashboard user who handed it over
    assert "ASSIGNED" not in c.get("/api/v1/assets/summary/").data["item_statuses"]  # the store filter: stored items only
    url = f"/api/v1/assets/assignments/{r.data['id']}/return/"
    assert c.post(url, {"returned_date": tomorrow}, format="json").status_code == 400
    # two stores: HR must say which one it goes back into
    assert "store" in c.post(url, {"returned_date": "2026-10-22"}, format="json").data["error"]["details"]
    # back into another store
    r = c.post(url, {"returned_date": "2026-10-22", "store": str(it_room.id)}, format="json")
    assert r.status_code == 200 and r.data["return_store_name"] == "IT room"
    laptop.refresh_from_db()
    assert laptop.store == it_room and laptop.status == "AVAILABLE"
    # inside the stores: send to maintenance, move back to the main store
    r = c.post(f"/api/v1/assets/{laptop.id}/stock/", {"status": "IN_MAINTENANCE", "store": str(main.id)}, format="json")
    assert r.status_code == 200 and r.data["status"] == "IN_MAINTENANCE" and r.data["store_name"] == "Main"
    assert c.delete(f"/api/v1/assets/stores/{main.id}/").status_code == 400  # still holds the laptop
    assert c.get("/api/v1/assets/summary/").data["item_statuses"] == {"IN_MAINTENANCE": 1}


def test_custody_acknowledgment_pdf(hr, employee):
    from apps.assets.models import AssetStore

    c = client_for(hr)
    cat = AssetCategory.objects.create(name="Laptops", code_prefix="LT", fields=[
        {"key": "ram", "label": "RAM", "type": "text", "required": False}])
    laptop = Asset.objects.create(name="ThinkPad", category=cat, serial_number="SN-1", specs={"ram": "16 GB"},
                                  store=AssetStore.objects.create(name="Main"))
    r = c.post("/api/v1/assets/assignments/", {"asset": str(laptop.id), "employee": str(employee.id),
                                               "assigned_date": "2026-10-20"}, format="json")
    for lang in ("ar", "en"):
        pdf = c.get(f"/api/v1/assets/assignments/{r.data['id']}/acknowledgment/", {"lang": lang})
        assert pdf.status_code == 200 and pdf["Content-Type"] == "application/pdf" and pdf.content[:4] == b"%PDF"
    cash_cat = AssetCategory.objects.create(name="Petty", kind="CASH", code_prefix="PT")
    fund = c.post("/api/v1/assets/issue-cash/", {"category": str(cash_cat.id), "name": "Supplies", "employee": str(employee.id),
                                                 "assigned_date": "2026-10-20", "amount": "750"}, format="json").data
    assert c.get(f"/api/v1/assets/assignments/{fund['holder']['id']}/acknowledgment/").status_code == 200
    assert client_for(employee).get(f"/api/v1/assets/assignments/{r.data['id']}/acknowledgment/").status_code == 403


def test_signed_acknowledgment_upload_replaces_the_previous(hr, employee):
    from django.core.files.uploadedfile import SimpleUploadedFile

    from apps.assets.models import AssetStore

    c = client_for(hr)
    laptop = Asset.objects.create(name="ThinkPad", category=AssetCategory.objects.create(name="L", code_prefix="LT"),
                                  store=AssetStore.objects.create(name="Main"))
    r = c.post("/api/v1/assets/assignments/", {"asset": str(laptop.id), "employee": str(employee.id),
                                               "assigned_date": "2026-10-20"}, format="json")
    url = f"/api/v1/assets/assignments/{r.data['id']}/signed-acknowledgment/"
    assert c.post(url, {}, format="multipart").status_code == 400
    bad = SimpleUploadedFile("ack.pdf", b"not a pdf", content_type="application/pdf")
    assert c.post(url, {"file": bad}, format="multipart").status_code == 400
    first = c.post(url, {"file": SimpleUploadedFile("ack.pdf", b"%PDF-1.4 a", content_type="application/pdf")}, format="multipart")
    assert first.status_code == 200, first.data
    second = c.post(url, {"file": _png((800, 1100))}, format="multipart")
    signed = [f for f in second.data["attachments"] if f["kind"] == "SIGNED_ACK"]
    assert len(signed) == 1 and signed[0]["content_type"] == "image/jpeg"
    assert c.get(f"/api/v1/assets/{laptop.id}/").data["holder"]["signed"] is True
