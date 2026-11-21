"""
The language a request is answered in, for names the company keeps in two
languages (units, job titles, job levels).

The dashboard sends `Accept-Language: ar|en` (its UI language). Only an explicit
English request gets the English name; everyone else (the mobile app, scripts,
background jobs) gets the main name the company typed.
"""
from contextvars import ContextVar

_language: ContextVar[str] = ContextVar("request_language", default="ar")


def current_language() -> str:
    return _language.get()


def localized(main: str, english: str = "") -> str:
    """The English name when the request is in English and one was given; the main name otherwise."""
    return english if english and current_language() == "en" else main


class RequestLanguageMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        header = (request.META.get("HTTP_ACCEPT_LANGUAGE") or "").strip().lower()
        token = _language.set("en" if header.startswith("en") else "ar")
        try:
            return self.get_response(request)
        finally:
            _language.reset(token)
