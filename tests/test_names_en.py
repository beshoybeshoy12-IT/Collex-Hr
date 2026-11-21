"""Units, job titles and job levels may carry an English name, shown when the dashboard is in English."""

from apps.employees.models import Designation, JobGrade

from .conftest import client_for


def test_english_names_follow_the_dashboard_language(hr, employee, dept, designation):
    dept.name_en = "Software"
    dept.save()
    designation.title_en = "Developer"
    designation.save()
    c = client_for(hr)

    en = c.get(f"/api/v1/employees/{employee.id}/", HTTP_ACCEPT_LANGUAGE="en").json()
    en = en.get("data", en)
    assert en["department_name"] == "Software" and en["designation_title"] == "Developer"

    ar = c.get(f"/api/v1/employees/{employee.id}/", HTTP_ACCEPT_LANGUAGE="ar").json()
    ar = ar.get("data", ar)
    assert ar["department_name"] == dept.name and ar["designation_title"] == designation.title

    # no header (the mobile app): the main name
    plain = c.get(f"/api/v1/employees/{employee.id}/").json()
    assert plain.get("data", plain)["department_name"] == dept.name


def test_unit_keeps_typed_name_for_editing(hr, dept):
    dept.name_en = "Software"
    dept.save()
    r = client_for(hr).get(f"/api/v1/employees/departments/{dept.id}/", HTTP_ACCEPT_LANGUAGE="en").json()
    r = r.get("data", r)
    assert r["name"] == "Software" and r["name_base"] == dept.name and r["name_en"] == "Software"


def test_without_english_name_falls_back(hr, designation):
    r = client_for(hr).get(f"/api/v1/employees/designations/{designation.id}/", HTTP_ACCEPT_LANGUAGE="en").json()
    r = r.get("data", r)
    assert r["title"] == designation.title and r["title_en"] == ""


def test_grade_english_name_saved(hr, db):
    JobGrade.objects.all().delete()  # start from none, not the standard levels
    c = client_for(hr)
    r = c.post("/api/v1/employees/grades/", {"name": "الإدارة العليا", "name_en": "Top management"}, format="json")
    assert r.status_code in (200, 201), r.content
    g = JobGrade.objects.get(name="الإدارة العليا")
    assert g.name_en == "Top management"


def test_unit_with_units_under_it_cannot_be_deleted(hr, dept):
    from apps.employees.models import Department

    sector = Department.objects.create(name="قطاع", code="SEC", kind="SECTOR")
    dept.parent = sector
    dept.save()
    r = client_for(hr).delete(f"/api/v1/employees/departments/{sector.id}/")
    assert r.status_code == 400
    assert Department.objects.filter(pk=sector.pk).exists()


def test_grade_pay_band_and_job_description(hr, designation):
    JobGrade.objects.all().delete()  # start from none, not the standard levels
    c = client_for(hr)
    bad = c.post("/api/v1/employees/grades/", {"name": "تخصصي", "salary_min": "9000", "salary_max": "5000"}, format="json")
    assert bad.status_code == 400 and "salary_max" in str(bad.json())
    ok = c.post("/api/v1/employees/grades/", {"name": "تخصصي", "salary_min": "5000", "salary_max": "9000"}, format="json")
    assert ok.status_code in (200, 201)
    grade = JobGrade.objects.get(name="تخصصي")
    r = c.patch(f"/api/v1/employees/designations/{designation.id}/",
                {"grade": str(grade.id), "responsibilities": "إعداد القيود", "qualifications": "بكالوريوس تجارة"}, format="json")
    assert r.status_code == 200
    data = r.json().get("data", r.json())
    assert data["grade_salary_min"] == "5000.00" and data["responsibilities"] == "إعداد القيود"
