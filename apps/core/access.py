"""
Permission catalog and resolution.

Two things decide what a user can do:

  * the access level (User.role) - how much data they reach:
      SUPER_ADMIN   everything, always
      HR_MANAGER    back office: company-wide, limited to the permissions below
      DEPT_MANAGER  their team (department / direct reports)
      EMPLOYEE      self-service only
  * the permission role (accounts.AccessRole) - which screens and actions they may use.
    Users without one use the system role of their level.

The catalog mirrors the dashboard: module (a sidebar entry) -> feature (a page
or tab inside it) -> action (view, create, edit, delete, approve...). Every code
is `module.feature.action`. Following ISO/IEC 27001 access control (least
privilege, need to know, segregation of duties):

  * nothing is granted beyond the level's system role or the user's own role;
  * any action on a feature implies viewing it (no blind writes);
  * each permission carries a risk class (privileged ones are flagged);
  * conflicting duties (e.g. preparing and approving payroll) are reported;
  * role changes are audit-logged and roles carry a periodic review date.

Use `can(user, "payroll.runs.prepare")` in code and `require(...)` /
`require_actions(...)` as DRF permission classes.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Perm:
    code: str
    risk: str = "low"  # low | medium | high | critical

    @property
    def module(self) -> str:
        return self.code.split(".")[0]

    @property
    def feature(self) -> str:
        return ".".join(self.code.split(".")[:2])

    @property
    def action(self) -> str:
        return self.code.split(".")[2]


# Display order = the dashboard's. Each feature lists its actions, "view" first.
CATALOG: list[Perm] = [
    # Users & permissions
    Perm("users.accounts.view", "medium"),
    Perm("users.accounts.manage", "critical"),
    Perm("users.roles.view", "medium"),
    Perm("users.devices.view"),
    Perm("users.devices.manage", "high"),
    # Employees
    Perm("employees.files.view", "medium"),
    Perm("employees.files.create", "medium"),
    Perm("employees.files.edit", "medium"),
    Perm("employees.files.archive", "high"),
    Perm("employees.sensitive.view", "high"),
    Perm("employees.sensitive.edit", "critical"),
    Perm("employees.shifts.view"),
    Perm("employees.shifts.edit", "medium"),
    Perm("employees.actions.view", "medium"),
    Perm("employees.actions.manage", "high"),
    # Organization structure
    Perm("structure.units.view"),
    Perm("structure.units.edit", "medium"),
    # Attendance
    Perm("attendance.records.view"),
    Perm("attendance.records.edit", "high"),
    Perm("attendance.punches.view", "medium"),
    # Leaves
    Perm("leaves.requests.view"),
    Perm("leaves.requests.create", "medium"),
    Perm("leaves.requests.approve", "high"),
    Perm("leaves.types.edit", "medium"),
    Perm("leaves.balances.edit", "high"),
    # Requests
    Perm("requests.all.view"),
    Perm("requests.all.approve", "high"),
    # Payroll
    Perm("payroll.runs.view", "high"),
    Perm("payroll.runs.prepare", "high"),
    Perm("payroll.runs.approve", "critical"),
    Perm("payroll.payslips.view", "high"),
    Perm("payroll.elements.manage", "critical"),
    Perm("payroll.policies.manage", "high"),
    Perm("payroll.loans.manage", "high"),
    Perm("payroll.statutory.manage", "high"),
    # Performance
    Perm("performance.reviews.manage", "medium"),
    # Custody
    Perm("assets.items.view"),
    Perm("assets.items.create"),
    Perm("assets.items.edit"),
    Perm("assets.items.delete", "medium"),
    Perm("assets.custody.view"),
    Perm("assets.custody.handover", "medium"),
    Perm("assets.custody.return", "medium"),
    Perm("assets.cash.view", "medium"),
    Perm("assets.cash.issue", "high"),
    Perm("assets.cash.settle", "high"),
    Perm("assets.movements.view"),
    Perm("assets.categories.manage", "medium"),
    Perm("assets.stores.manage", "medium"),
    # Organization settings
    Perm("organization.general.view"),
    Perm("organization.general.edit", "high"),
    Perm("organization.locations.view"),
    Perm("organization.locations.edit", "medium"),
    Perm("organization.shifts.view"),
    Perm("organization.shifts.edit", "medium"),
    Perm("organization.holidays.view"),
    Perm("organization.holidays.edit", "medium"),
    Perm("organization.announcements.publish", "medium"),
    # Fingerprint devices
    Perm("biometrics.devices.view"),
    Perm("biometrics.devices.manage", "high"),
    # Reports
    Perm("reports.analytics.view", "medium"),
    Perm("reports.audit.view", "high"),
    # Team (managers)
    Perm("team.members.view"),
    Perm("team.members.approve", "medium"),
]
BY_CODE: dict[str, Perm] = {p.code: p for p in CATALOG}
# code -> module (kept for callers that group by module)
PERMISSIONS: dict[str, str] = {p.code: p.module for p in CATALOG}
ALL = frozenset(PERMISSIONS)
TEAM = frozenset({"team.members.view", "team.members.approve"})


def implied(codes) -> set:
    """`codes` plus what they imply: any action on a feature implies viewing it."""
    out = set(codes)
    for code in list(out):
        p = BY_CODE.get(code)
        if p and p.action != "view" and f"{p.feature}.view" in BY_CODE:
            out.add(f"{p.feature}.view")
    return out


# Duties one person should not hold together (ISO/IEC 27001 A.5.3 segregation of duties)
CONFLICTS: list[tuple[str, str, str]] = [
    ("payroll.runs.prepare", "payroll.runs.approve", "payroll"),
    ("payroll.elements.manage", "payroll.runs.approve", "salary"),
    ("assets.cash.issue", "assets.cash.settle", "cash"),
]


def conflicts_in(codes) -> list[dict]:
    have = set(codes)
    return [{"a": a, "b": b, "key": key} for a, b, key in CONFLICTS if a in have and b in have]


# The permissions before the catalog was split per screen and action -> their equivalents
LEGACY: dict[str, tuple[str, ...]] = {
    "employees.view": ("employees.files.view", "employees.actions.view"),
    "employees.manage": ("employees.files.create", "employees.files.edit", "employees.files.archive",
                         "employees.actions.manage"),
    "employees.sensitive": ("employees.sensitive.view", "employees.sensitive.edit"),
    "attendance.view": ("attendance.records.view", "attendance.punches.view"),
    "attendance.manage": ("attendance.records.edit", "employees.shifts.edit"),
    "leaves.view": ("leaves.requests.view",),
    "leaves.approve": ("leaves.requests.approve",),
    "leaves.manage": ("leaves.requests.create", "leaves.types.edit", "leaves.balances.edit"),
    "requests.view": ("requests.all.view",),
    "requests.approve": ("requests.all.approve",),
    "payroll.view": ("payroll.runs.view", "payroll.payslips.view"),
    "payroll.manage": ("payroll.runs.prepare", "payroll.payslips.view", "payroll.elements.manage",
                       "payroll.policies.manage", "payroll.loans.manage", "payroll.statutory.manage"),
    "payroll.approve": ("payroll.runs.approve",),
    "performance.manage": ("performance.reviews.manage",),
    "assets.manage": tuple(c for c in PERMISSIONS if c.startswith("assets.")),
    "organization.manage": ("organization.general.edit", "organization.locations.edit", "organization.shifts.edit",
                            "organization.holidays.edit", "structure.units.edit", "employees.shifts.edit",
                            "users.devices.manage"),
    "announcements.manage": ("organization.announcements.publish",),
    "biometrics.manage": ("biometrics.devices.manage",),
    "reports.view": ("reports.analytics.view",),
    "audit.view": ("reports.audit.view",),
    "users.manage": ("users.accounts.manage", "users.roles.view", "users.devices.manage"),
    "team.view": ("team.members.view",),
    "team.approve": ("team.members.approve",),
}


def normalize(codes) -> list:
    """Old codes -> their equivalents, implied views added, unknown codes dropped, sorted."""
    out = set()
    for code in codes or ():
        out.update(LEGACY.get(code, (code,)))
    return sorted(c for c in implied(out) if c in BY_CODE)


# Installed mobile apps read these older names from /me/ (until every phone runs the new build)
APP_ALIASES = {
    "team.members.view": "team.view",
    "team.members.approve": "team.approve",
    "leaves.requests.approve": "leaves.approve",
    "requests.all.approve": "requests.approve",
}


def with_app_aliases(codes) -> list:
    return sorted(set(codes) | {APP_ALIASES[c] for c in codes if c in APP_ALIASES})


# Company-wide permissions whose screens pick employees: holders may read the
# employee directory (names, codes, departments - salary/bank/ID stay hidden
# without employees.sensitive.view).
DIRECTORY = (
    "employees.files.view", "employees.actions.view", "employees.shifts.view", "attendance.records.view",
    "attendance.punches.view", "leaves.requests.view", "requests.all.view", "payroll.runs.view",
    "payroll.payslips.view", "payroll.elements.manage", "payroll.loans.manage", "assets.custody.view",
    "assets.cash.view", "assets.movements.view", "performance.reviews.manage", "users.accounts.view",
)

# What each level may be granted at most
ALLOWED: dict[str, frozenset] = {
    "SUPER_ADMIN": ALL,
    "HR_MANAGER": ALL,
    "DEPT_MANAGER": TEAM,
    "EMPLOYEE": frozenset(),
}

# System defaults (= the behaviour before configurable permissions)
DEFAULTS: dict[str, frozenset] = {
    "SUPER_ADMIN": ALL,
    "HR_MANAGER": ALL - {"payroll.runs.approve"} - TEAM,
    "DEPT_MANAGER": TEAM,
    "EMPLOYEE": frozenset(),
}


# ─── Web dashboard vs mobile app ─────────────────────────────────────────────
# Where an account signs in is set per account by HR (User.web_enabled /
# User.app_enabled), apart from its access level: an HR clerk can be web only,
# a manager app only, an HR manager both. Super Admins always reach the web.
# What a web user then sees still follows their level and permission role.
WEB_LEVELS = frozenset({"SUPER_ADMIN", "HR_MANAGER"})


def default_web_access(role, department=None) -> bool:
    """The suggested web switch for a new account: back-office levels (HR changes it per account)."""
    return role in WEB_LEVELS


def web_users_q(prefix=""):
    """Q over User (or over a relation to it via `prefix`, e.g. "user__")."""
    from django.db.models import Q

    return Q(**{f"{prefix}role": "SUPER_ADMIN"}) | Q(**{f"{prefix}web_enabled": True})


def has_web_access(user) -> bool:
    if user is None or not getattr(user, "pk", None):
        return False
    return getattr(user, "role", None) == "SUPER_ADMIN" or bool(getattr(user, "web_enabled", False))


def has_app_access(user) -> bool:
    return bool(user is not None and getattr(user, "pk", None) and getattr(user, "app_enabled", False))


# Bumped whenever an AccessRole changes so cached sets on user objects refresh
_version = [0]


def bump_version():
    _version[0] += 1


def _role_permissions(user) -> set:
    from apps.accounts.models import AccessRole

    role = None
    if getattr(user, "access_role_id", None):
        role = user.access_role
    if role is None:
        role = AccessRole.objects.filter(is_system=True, base_role=user.role).first()
    if role is None:
        return set(DEFAULTS.get(user.role, ()))
    return set(normalize(role.permissions))


def permissions_of(user) -> frozenset:
    """Effective permission codes of a user."""
    if not user or not getattr(user, "is_authenticated", False) or not getattr(user, "is_active", True):
        return frozenset()
    from apps.core.utils import local_today

    key = (user.role, getattr(user, "access_role_id", None), _version[0], local_today())
    cached = getattr(user, "_access_cache", None)
    if cached and cached[0] == key:
        return cached[1]
    if user.role == "SUPER_ADMIN":
        perms = ALL
    else:
        perms = frozenset(_role_permissions(user) & ALLOWED.get(user.role, frozenset()))
        # an acting employee (القائم بالعمل) holds the absent manager's team powers for the leave
        from apps.leaves.acting import absent_for

        if not TEAM <= perms and absent_for(user):
            perms = perms | TEAM
    user._access_cache = (key, perms)
    return perms


def can(user, code: str) -> bool:
    return code in permissions_of(user)


def can_any(user, *codes: str) -> bool:
    perms = permissions_of(user)
    return any(c in perms for c in codes)
