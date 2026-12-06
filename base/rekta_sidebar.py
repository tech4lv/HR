"""
base/rekta_sidebar.py

Rekta-parity sidebar builder. Produces the exact grouped navigation
from the Rekta-HRM spec (Part 16) instead of the per-app Horilla menus.
Enabled via settings.USE_REKTA_SIDEBAR.
"""

from django.conf import settings
from django.urls import NoReverseMatch, reverse
from django.utils.translation import gettext_lazy as _


def _url(name):
    try:
        return reverse(name)
    except NoReverseMatch:
        return None


def _item(label, url_name, **extra):
    url = _url(url_name)
    if not url:
        return None
    item = {"menu": _(label), "redirect": url}
    item.update(extra)
    return item


def _group(label, img_src, items):
    items = [i for i in items if i]
    if not items:
        return None
    return {
        "menu": _(label),
        "app": "rekta",
        "img_src": img_src,
        "submenu": items,
    }


def _role(user):
    return getattr(user, "role", None) or (
        "admin" if user.is_superuser else "employee"
    )


def _is_admin(user):
    return _role(user) == "admin" or user.is_superuser


def _is_hr(user):
    return _role(user) in ("admin", "hr_staff") or user.is_superuser


def build_rekta_menus(request):
    user = request.user
    if user.is_anonymous:
        return []

    hr = _is_hr(user)
    admin = _is_admin(user)
    menus = []

    # /Overview — employees get the ESS dashboard, HR/admin the full one
    g = _group(
        "Overview",
        "images/ui/dashboard.svg",
        [_item("Dashboard", "employee-dashboard" if hr else "ess-dashboard")],
    )
    if g:
        menus.append(g)

    # /People Management — HR/admin get the full management items;
    # employees only get their own profile (RektaHRM ESS parity).
    if hr:
        g = _group(
            "People Management",
            "images/ui/employees.svg",
            [
                _item("Employees", "employee-view"),
                _item("Departments", "department-view"),
                _item("Job Positions", "job-position-view"),
                _item("Project Assignments", "project-list"),
                _item("Work Schedules", "work-schedules-view"),
            ],
        )
    else:
        g = _group(
            "People Management",
            "images/ui/employees.svg",
            [_item("My Profile", "employee-profile")],
        )
    if g:
        menus.append(g)

    # /Time & Leave
    g = _group(
        "Time & Leave",
        "images/ui/attendance.svg",
        [
            _item("Attendance", "attendance-view") if hr else None,
            _item("Attendance Calendar", "attendance-monthly-summary")
            if hr
            else _item("My Attendance", "view-my-attendance"),
            _item("Leave Requests", "request-view" if hr else "user-request-view"),
            _item("Leave Balances", "assign-view" if hr else "available-leaves"),
            _item("Leave Types", "leave-settings-view") if hr else None,
        ],
    )
    if g:
        menus.append(g)

    # /Employee Movement
    if hr:
        g = _group(
            "Employee Movement",
            "images/ui/offboarding.svg",
            [_item("Resignations", "resignation-request-view")],
        )
        if g:
            menus.append(g)

    # /Reports & Analytics
    if hr:
        g = _group(
            "Reports & Analytics",
            "images/ui/reports.svg",
            [
                _item("Reports", "standard-report-catalog"),
                _item("Attendance Reports", "attendance-report"),
                _item("Leave Reports", "leave-report"),
                _item("Employee Reports", "employee-report"),
            ],
        )
        if g:
            menus.append(g)

    # /System Administration (admin only)
    if admin:
        g = _group(
            "System Administration",
            "images/ui/settings.svg",
            [
                _item("User Accounts", "user-accounts"),
                _item("API Keys & Integrations", "api-key-list"),
            ],
        )
        if g:
            menus.append(g)

    return menus


def sidebar(request):
    if getattr(settings, "USE_REKTA_SIDEBAR", False):
        request.MENUS = build_rekta_menus(request)
        request.session["_rekta_menus"] = True
        # Employees get a flat sidebar (no collapsible group dropdowns)
        user = getattr(request, "user", None)
        request.rekta_flat_menus = bool(
            user
            and user.is_authenticated
            and not _is_hr(user)
        )
