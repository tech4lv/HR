"""
projects/views.py

Lightweight project + assignment management (Rekta/custom spec Part 7).
Access: admin / hr_staff roles, superusers, or users with employee.view_employee.
"""

from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_http_methods

from employee.models import Employee
from projects.models import Project, ProjectAssignment


def _can_manage_projects(request):
    user = request.user
    return (
        user.is_superuser
        or getattr(user, "is_admin_role", False)
        or getattr(user, "is_hr_role", False)
        or user.has_perm("employee.view_employee")
    )


def projects_required(view_func):
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not _can_manage_projects(request):
            return HttpResponseForbidden(_("You don't have access to projects."))
        return view_func(request, *args, **kwargs)

    return _wrapped


@login_required
@projects_required
def project_list(request):
    """Project directory: search + filters + table."""
    qs = Project.objects.select_related("project_manager").prefetch_related(
        "assignments__employee"
    )
    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(
            Q(name__icontains=q)
            | Q(code__icontains=q)
            | Q(client_name__icontains=q)
            | Q(construction_site__icontains=q)
        )
    status = request.GET.get("status", "")
    if status:
        qs = qs.filter(status=status)
    site = request.GET.get("site", "").strip()
    if site:
        qs = qs.filter(construction_site__icontains=site)

    projects = []
    for p in qs:
        projects.append(
            {
                "project": p,
                "worker_count": p.assignments.filter(
                    status=ProjectAssignment.Status.ACTIVE
                ).count(),
            }
        )
    return render(
        request,
        "projects/list.html",
        {
            "rows": projects,
            "q": q,
            "status": status,
            "site": site,
            "status_choices": Project.Status.choices,
        },
    )


@login_required
@projects_required
def project_form(request, pk=None):
    """Create or edit a project."""
    project = get_object_or_404(Project, pk=pk) if pk else None
    employees = Employee.objects.filter(is_active=True).order_by(
        "employee_first_name"
    )
    companies = project.company_id.all() if project else []

    if request.method == "POST":
        data = request.POST
        if project is None:
            project = Project()
        project.name = data.get("name", "").strip()
        project.code = data.get("code", "").strip()
        project.description = data.get("description", "")
        project.client_name = data.get("client_name", "").strip()
        project.location = data.get("location", "").strip()
        project.construction_site = data.get("construction_site", "").strip()
        for f in ("start_date", "expected_completion", "actual_completion"):
            setattr(project, f, data.get(f) or None)
        project.status = data.get("status") or Project.Status.PLANNING
        pm_id = data.get("project_manager")
        project.project_manager = (
            Employee.objects.filter(pk=pm_id).first() if pm_id else None
        )
        if not project.name or not project.code:
            messages.error(request, _("Project name and code are required."))
        elif Project.objects.filter(code=project.code).exclude(pk=project.pk).exists():
            messages.error(request, _("A project with this code already exists."))
        else:
            project.save()
            company_ids = data.getlist("company_id")
            if company_ids:
                project.company_id.set(company_ids)
            messages.success(
                request,
                _("Project saved.") if pk else _("Project created."),
            )
            return redirect("project-detail", pk=project.pk)

    return render(
        request,
        "projects/form.html",
        {
            "project": project,
            "employees": employees,
            "companies": companies,
            "status_choices": Project.Status.choices,
        },
    )


@login_required
@projects_required
def project_detail(request, pk):
    """Project detail + assignments."""
    project = get_object_or_404(
        Project.objects.select_related("project_manager"), pk=pk
    )
    assignments = project.assignments.select_related("employee").order_by(
        "-created_at"
    )
    active_employees = (
        Employee.objects.filter(is_active=True)
        .exclude(
            pk__in=assignments.filter(
                status=ProjectAssignment.Status.ACTIVE
            ).values_list("employee_id", flat=True)
        )
        .order_by("employee_first_name")
    )
    return render(
        request,
        "projects/detail.html",
        {
            "project": project,
            "assignments": assignments,
            "active_employees": active_employees,
            "status_choices": Project.Status.choices,
        },
    )


@login_required
@projects_required
@require_http_methods(["POST"])
def assign_employee(request, pk):
    """Assign an employee to a project."""
    project = get_object_or_404(Project, pk=pk)
    employee = get_object_or_404(Employee, pk=request.POST.get("employee_id"))
    role = request.POST.get("role", "").strip()
    start_date = request.POST.get("start_date") or None
    end_date = request.POST.get("end_date") or None
    remarks = request.POST.get("remarks", "")

    assignment, created = ProjectAssignment.objects.get_or_create(
        project=project,
        employee=employee,
        status=ProjectAssignment.Status.ACTIVE,
        defaults={
            "role": role,
            "start_date": start_date,
            "end_date": end_date,
            "remarks": remarks,
        },
    )
    if not created:
        assignment.role = role or assignment.role
        assignment.start_date = start_date or assignment.start_date
        assignment.end_date = end_date or assignment.end_date
        assignment.remarks = remarks or assignment.remarks
        assignment.save()
        messages.info(request, _("Employee already assigned; updated."))
    else:
        messages.success(request, _("Employee assigned to project."))
    return redirect("project-detail", pk=project.pk)


@login_required
@projects_required
@require_http_methods(["POST"])
def end_assignment(request, pk):
    """End/remove an assignment (keeps history)."""
    assignment = get_object_or_404(ProjectAssignment, pk=pk)
    new_status = request.POST.get("status")
    if new_status in (
        ProjectAssignment.Status.COMPLETED,
        ProjectAssignment.Status.REMOVED,
    ):
        assignment.status = new_status
        assignment.save()
        messages.success(request, _("Assignment updated."))
    return redirect("project-detail", pk=assignment.project_id)
