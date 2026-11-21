"""Per-request context (current user, IP) available to signals and services."""

from contextvars import ContextVar

_current_user = ContextVar("audit_current_user", default=None)
_current_ip = ContextVar("audit_current_ip", default=None)
_current_agent = ContextVar("audit_current_agent", default="")


def set_request_meta(ip, agent):
    _current_ip.set(ip)
    _current_agent.set(agent or "")


def set_current_user(user):
    _current_user.set(user)


def get_current_user():
    user = _current_user.get()
    if user is not None and getattr(user, "is_authenticated", False):
        return user
    return None


def get_current_ip():
    return _current_ip.get()


def get_current_agent():
    return _current_agent.get()


def clear():
    _current_user.set(None)
    _current_ip.set(None)
    _current_agent.set("")
