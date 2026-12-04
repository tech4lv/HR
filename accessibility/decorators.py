"""
employee/decorators.py
"""

from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import redirect
from django.utils.translation import gettext_lazy as _

from accessibility.methods import check_is_accessible
from base.decorators import decorator_with_arguments
from horilla.http.response import HorillaRedirect


@decorator_with_arguments
def enter_if_accessible(function, feature, perm=None, method=None):
    """
    accessiblie check decorator
    """

    def check_accessible(request, *args, **kwargs):
        """
        Check accessible
        """
        accessible = False
        cache_key = request.session.session_key + "accessibility_filter"
        employee = getattr(request.user, "employee_get", None)
        if employee:
            accessible = check_is_accessible(feature, cache_key, employee)
        has_perm = True
        if perm:
            has_perm = request.user.has_perm(perm)

        # Rekta-style HR roles may manage employee features without a
        # linked employee record or granular Django permissions.
        hr_role_user = (
            getattr(request.user, "is_superuser", False)
            or getattr(request.user, "is_admin_role", False)
            or getattr(request.user, "is_hr_role", False)
        )
        hr_feature = hr_role_user and str(feature or "").startswith(
            ("employee", "leave", "attendance")
        )
        try:
            method_ok = bool(method and method(request, *args, **kwargs))
        except Exception:
            method_ok = False

        if accessible or has_perm or hr_feature or method_ok:
            return function(request, *args, **kwargs)
        messages.info(request, _("You don't have access to the feature"))

        return HorillaRedirect(request)

    return check_accessible
