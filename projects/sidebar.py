"""
projects/sidebar.py
"""

from django.urls import reverse_lazy
from django.utils.translation import gettext_lazy as _

MENU = _("Projects")
IMG_SRC = "images/ui/project.png"


def _access(request, submenu, user_perms, *args, **kwargs):
    user = request.user
    return (
        user.is_superuser
        or getattr(user, "is_admin_role", False)
        or getattr(user, "is_hr_role", False)
        or user.has_perm("employee.view_employee")
    )


SUBMENUS = [
    {
        "menu": _("Projects"),
        "redirect": reverse_lazy("project-list"),
        "accessibility": "projects.sidebar._access",
    },
]
