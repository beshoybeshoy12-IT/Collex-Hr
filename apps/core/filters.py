from rest_framework.filters import SearchFilter


class CodeSearchFilter(SearchFilter):
    """DRF search, but an employee code typed with its unit prefix (ITD-00042) is searched by its number."""

    def get_search_terms(self, request):
        from apps.employees.models import parse_employee_number

        terms = super().get_search_terms(request)
        return [parse_employee_number(t) if "-" in t and parse_employee_number(t) else t for t in terms]
