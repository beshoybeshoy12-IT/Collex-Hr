"""The standard job levels come with every new installation."""

from apps.employees.models import JobGrade


def test_new_installation_has_the_standard_levels(db):
    levels = list(JobGrade.objects.order_by("rank").values_list("name_en", "rank", "salary_min"))
    assert [n for n, _, _ in levels] == [
        "Board of directors", "Top management", "Middle management", "Supervisory", "Professional", "Operational",
    ]
    assert [r for _, r, _ in levels] == [1, 2, 3, 4, 5, 6]
    assert all(s is None for _, _, s in levels)  # pay bands are each company's own
