"""Custom pagination classes for the HRMS API."""

from rest_framework.pagination import PageNumberPagination


class StandardResultsPagination(PageNumberPagination):
    """Default pagination: 25 per page, max 100."""

    page_size = 25
    page_size_query_param = "page_size"
    max_page_size = 100


class LargeResultsPagination(PageNumberPagination):
    """Large result sets: 50 per page, max 500."""

    page_size = 50
    page_size_query_param = "page_size"
    max_page_size = 500
