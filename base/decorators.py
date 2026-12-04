"""
decorator functions for base
"""

from functools import wraps

from django.contrib import messages
from django.utils.translation import gettext as _

from employee.models import EmployeeWorkInformation
from horilla.horilla_middlewares import _thread_locals
from horilla.http.response import HorillaRedirect
from horilla.methods import handle_no_permission

from .models import MultipleApprovalManagers, ShiftRequest, WorkTypeRequest

decorator_with_arguments = (
    lambda decorator: lambda *args, **kwargs: lambda func: decorator(
        func, *args, **kwargs
    )
)


@decorator_with_arguments
def shift_request_change_permission(function=None, *args, **kwargs):
    def check_permission(
        request,
        shift_request_id=None,
        *args,
        **kwargs,
    ):
        """
        This method is used to check the employee can change a shift request or not
        """
        shift_request = ShiftRequest.objects.get(id=shift_request_id)
        if (
            request.user.has_perm("base.change_shiftrequest")
            or request.user.employee_get
            == shift_request.employee_id.employee_work_info.reporting_manager_id
            or request.user.employee_get == shift_request.employee_id
        ):
            return function(request, *args, shift_request_id=shift_request_id, **kwargs)
        messages.info(request, _("You don't have permission."))
        return HorillaRedirect(request)
        # return function(request, *args, **kwargs)

    return check_permission


@decorator_with_arguments
def work_type_request_change_permission(function=None, *args, **kwargs):
    def check_permission(
        request,
        work_type_request_id=None,
        *args,
        **kwargs,
    ):
        """
        This method is used to check the employee can change a shift request or not
        """
        work_type_request = WorkTypeRequest.objects.get(id=work_type_request_id)
        if (
            request.user.has_perm("base.change_worktyperequest")
            or request.user.employee_get
            == work_type_request.employee_id.employee_work_info.reporting_manager_id
            or request.user.employee_get == work_type_request.employee_id
        ):
            return function(
                request, *args, work_type_request_id=work_type_request_id, **kwargs
            )
        messages.info(request, _("You don't have permission."))
        return HorillaRedirect(request)
        # return function(request, *args, **kwargs)

    return check_permission


@decorator_with_arguments
def manager_can_enter(function, perm):
    """
    This method is used to check permission to employee for enter to the function if the employee
    do not have permission also checks, has reporting manager.
    """

    def _function(self, *args, **kwargs):
        leave_perm = [
            "leave.view_leaverequest",
            "leave.change_leaverequest",
            "leave.delete_leaverequest",
        ]
        request = getattr(_thread_locals, "request")
        if not getattr(self, "request", None):
            self.request = request
        user = request.user
        employee = getattr(user, "employee_get", None)
        hr_role_user = (
            user.is_superuser
            or getattr(user, "is_admin_role", False)
            or getattr(user, "is_hr_role", False)
        )
        if perm in leave_perm and employee is not None:
            is_approval_manager = MultipleApprovalManagers.objects.filter(
                employee_id=employee.id
            ).exists()
            if is_approval_manager:
                return function(self, *args, **kwargs)
        is_manager = bool(employee) and EmployeeWorkInformation.objects.filter(
            reporting_manager_id=employee
        ).exists()
        hr_bypass = hr_role_user and str(perm).partition(".")[0] in (
            "employee",
            "leave",
            "attendance",
        )
        if user.has_perm(perm) or is_manager or hr_bypass:
            return function(self, *args, **kwargs)

        return handle_no_permission(request)

    return _function


def hr_role_required(view_func):
    """
    Restrict a view to admin / hr_staff roles (Rekta scope: reports and
    other HR-only pages are not accessible to plain employees).
    """

    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        user = getattr(request, "user", None)
        if user and user.is_authenticated and (
            user.is_superuser
            or getattr(user, "is_admin_role", False)
            or getattr(user, "is_hr_role", False)
        ):
            return view_func(request, *args, **kwargs)
        return handle_no_permission(request)

    return _wrapped
