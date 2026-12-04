"""
projects/models.py

Lightweight construction project + employee assignment module
(Rekta/custom HR spec Part 7).
"""

from django.db import models
from django.utils.translation import gettext_lazy as _

from base.horilla_company_manager import HorillaCompanyManager
from base.models import Company
from employee.models import Employee
from horilla.models import HorillaModel


class Project(HorillaModel):
    """
    Construction project / work site.
    """

    class Status(models.TextChoices):
        PLANNING = "planning", _("Planning")
        ACTIVE = "active", _("Active")
        ON_HOLD = "on_hold", _("On Hold")
        COMPLETED = "completed", _("Completed")
        ARCHIVED = "archived", _("Archived")

    name = models.CharField(max_length=150, verbose_name=_("Project Name"))
    code = models.CharField(
        max_length=30, unique=True, verbose_name=_("Project Code")
    )
    description = models.TextField(blank=True, verbose_name=_("Description"))
    client_name = models.CharField(
        max_length=150, blank=True, verbose_name=_("Client")
    )
    project_manager = models.ForeignKey(
        Employee,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="managed_projects",
        verbose_name=_("Project Manager"),
    )
    location = models.CharField(
        max_length=200, blank=True, verbose_name=_("Location")
    )
    construction_site = models.CharField(
        max_length=200, blank=True, verbose_name=_("Construction Site")
    )
    start_date = models.DateField(null=True, blank=True, verbose_name=_("Start Date"))
    expected_completion = models.DateField(
        null=True, blank=True, verbose_name=_("Expected Completion")
    )
    actual_completion = models.DateField(
        null=True, blank=True, verbose_name=_("Actual Completion")
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PLANNING,
        verbose_name=_("Status"),
    )
    company_id = models.ManyToManyField(
        Company, blank=True, verbose_name=_("Company")
    )

    objects = HorillaCompanyManager()

    class Meta:
        verbose_name = _("Project")
        verbose_name_plural = _("Projects")
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} ({self.code})"

    def active_assignments(self):
        return self.assignments.filter(status=ProjectAssignment.Status.ACTIVE)


class ProjectAssignment(HorillaModel):
    """
    Employee assignment to a project.
    """

    class Status(models.TextChoices):
        ACTIVE = "active", _("Active")
        COMPLETED = "completed", _("Completed")
        REMOVED = "removed", _("Removed")

    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name="assignments",
        verbose_name=_("Project"),
    )
    employee = models.ForeignKey(
        Employee,
        on_delete=models.CASCADE,
        related_name="project_assignments",
        verbose_name=_("Employee"),
    )
    role = models.CharField(
        max_length=100, blank=True, verbose_name=_("Role on Project")
    )
    start_date = models.DateField(
        null=True, blank=True, verbose_name=_("Assignment Start")
    )
    end_date = models.DateField(
        null=True, blank=True, verbose_name=_("Assignment End")
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
        verbose_name=_("Status"),
    )
    remarks = models.TextField(blank=True, verbose_name=_("Remarks"))

    objects = HorillaCompanyManager()

    class Meta:
        verbose_name = _("Project Assignment")
        verbose_name_plural = _("Project Assignments")
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["project", "employee"],
                condition=models.Q(status="active"),
                name="unique_active_project_assignment",
            )
        ]

    def __str__(self):
        return f"{self.employee} → {self.project}"
