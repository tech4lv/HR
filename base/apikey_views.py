"""API key management (Part 12) and payroll integration endpoint (Part 13)."""

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from base.models import ApiKey


def _is_admin(user):
    return user.is_superuser or getattr(user, "role", None) == "admin"


def _admin_required(view):
    @login_required
    def wrapper(request, *args, **kwargs):
        if not _is_admin(request.user):
            messages.error(request, "Admin access required.")
            return redirect("dashboard")
        return view(request, *args, **kwargs)

    return wrapper


def authenticate_api_key(request):
    """
    Authenticate a request via X-API-Key header or Authorization: Bearer <key>.
    Returns the ApiKey instance or None. Constant-time comparison, checks
    active / revoked / expired, and records last_used_at.
    """
    raw = request.headers.get("X-API-Key") or ""
    auth = request.headers.get("Authorization") or ""
    if auth.lower().startswith("bearer "):
        raw = auth[7:].strip()
    if not raw:
        return None

    digest = hashlib.sha256(raw.encode()).hexdigest()
    for key in ApiKey.objects.filter(is_active=True, is_revoked=False):
        if not hmac.compare_digest(key.key_hash, digest):
            continue
        if key.expires_at and key.expires_at <= timezone.now():
            return None
        ApiKey.objects.filter(pk=key.pk).update(last_used_at=timezone.now())
        return key
    return None


@_admin_required
def api_key_list(request):
    if request.method == "POST":
        name = (request.POST.get("name") or "").strip()
        expires_at = request.POST.get("expires_at") or None
        if name:
            raw_key = "hrm_" + secrets.token_urlsafe(32)
            prefix = raw_key[:12]
            expires = None
            if expires_at:
                try:
                    expires = datetime.fromisoformat(expires_at)
                    if timezone.is_naive(expires):
                        expires = timezone.make_aware(expires)
                except ValueError:
                    expires = None
            ApiKey.objects.create(
                name=name,
                prefix=prefix,
                key_hash=hashlib.sha256(raw_key.encode()).hexdigest(),
                expires_at=expires,
                created_by=request.user,
            )
            # Shown exactly once: carried across the redirect in the session,
            # popped on the next GET so a refresh never re-displays it.
            request.session["api_key_once"] = raw_key
            request.session["api_key_once_name"] = name
            messages.success(request, "API key created. Copy it now — it will not be shown again.")
        else:
            messages.error(request, "A descriptive name is required.")
        return redirect("api-key-list")

    keys = ApiKey.objects.select_related("created_by").all()
    context = {
        "keys": keys,
        "new_key": request.session.pop("api_key_once", None),
        "new_key_name": request.session.pop("api_key_once_name", None),
        "title": "API Keys",
    }
    return render(request, "api_keys.html", context)


@_admin_required
@require_POST
def api_key_toggle(request, pk):
    key = ApiKey.objects.get(pk=pk)
    key.is_active = not key.is_active
    key.save(update_fields=["is_active"])
    messages.success(request, f"API key '{key.name}' {'enabled' if key.is_active else 'disabled'}.")
    return redirect("api-key-list")


@_admin_required
@require_POST
def api_key_revoke(request, pk):
    key = ApiKey.objects.get(pk=pk)
    key.is_revoked = True
    key.is_active = False
    key.save(update_fields=["is_revoked", "is_active"])
    messages.success(request, f"API key '{key.name}' revoked.")
    return redirect("api-key-list")


_DAY_NAMES = [
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
    "friday",
    "saturday",
    "sunday",
]


def _payroll_employee_row(emp):
    work = getattr(emp, "employee_work_info", None)
    department = getattr(work, "department_id", None)
    position = getattr(work, "job_position_id", None)
    manager = getattr(work, "reporting_manager_id", None)
    return {
        "employee_id": emp.id,
        "employee_number": emp.badge_id or str(emp.id),
        "full_name": emp.get_full_name() if hasattr(emp, "get_full_name") else str(emp),
        "department": getattr(department, "department", None),
        "position": getattr(position, "job_position", None),
        "employment_status": getattr(work, "employment_status", None),
        "hire_date": getattr(work, "date_joining", None).isoformat()
        if getattr(work, "date_joining", None)
        else None,
        "supervisor": str(manager) if manager else None,
        "is_active": emp.is_active,
    }


def _parse_api_date(value, fallback):
    if not value:
        return fallback
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        return None


def _seconds_from_worked_hour(value):
    if not value:
        return 0
    try:
        hours, minutes = value.split(":", 1)
        return int(hours) * 3600 + int(minutes) * 60
    except (TypeError, ValueError):
        return 0


def _default_grace_seconds():
    try:
        from attendance.models import GraceTime

        grace = GraceTime.objects.filter(is_default=True, is_active=True).first()
        return (grace.allowed_time_in_secs or 0) if grace else 0
    except Exception:
        return 0


def _shift_start_map(employee_ids):
    """{emp_pk: {weekday_name: start_time}} from each employee's shift schedule."""
    from base.models import EmployeeShiftSchedule
    from employee.models import EmployeeWorkInformation

    emp_shift = {
        wi["employee_id_id"]: wi["shift_id_id"]
        for wi in EmployeeWorkInformation.objects.filter(
            employee_id__in=employee_ids
        ).values("employee_id_id", "shift_id_id")
    }
    shift_ids = {s for s in emp_shift.values() if s}
    if not shift_ids:
        return {}
    sched = EmployeeShiftSchedule.objects.filter(shift_id__in=shift_ids).values(
        "shift_id_id", "day__day", "start_time"
    )
    by_shift = {}
    for row in sched:
        by_shift.setdefault(row["shift_id_id"], {})[row["day__day"]] = row["start_time"]
    return {
        emp_pk: by_shift.get(shift_pk, {})
        for emp_pk, shift_pk in emp_shift.items()
        if shift_pk
    }


def _late_minutes_by_employee(attendance_ids, start_map, grace_seconds):
    """Sum late minutes per employee from late_come records vs shift start."""
    from attendance.models import AttendanceLateComeEarlyOut

    records = (
        AttendanceLateComeEarlyOut.objects.filter(
            attendance_id__in=attendance_ids, type="late_come"
        )
        .select_related("attendance_id")
        .only("employee_id_id", "attendance_id__attendance_date",
              "attendance_id__attendance_clock_in")
    )
    totals = {}
    for rec in records:
        att = rec.attendance_id
        clock_in = att.attendance_clock_in
        if not clock_in:
            continue
        emp_pk = rec.employee_id_id
        day_name = _DAY_NAMES[att.attendance_date.weekday()]
        start_time = start_map.get(emp_pk, {}).get(day_name)
        if not start_time:
            continue
        delta = (
            datetime.combine(att.attendance_date, clock_in)
            - datetime.combine(att.attendance_date, start_time)
        ).total_seconds() - grace_seconds
        # Night-shift edge: clock-in recorded on the previous evening.
        if delta < -12 * 3600:
            delta += 24 * 3600
        if delta > 0:
            totals[emp_pk] = totals.get(emp_pk, 0) + int(delta // 60)
    return totals


def payroll_summary(request):
    """Payroll integration endpoint. Auth: X-API-Key or Bearer; optional start_date/end_date."""
    if authenticate_api_key(request) is None:
        return JsonResponse({"error": "Invalid or missing API key"}, status=401)

    from attendance.models import Attendance, AttendanceLateComeEarlyOut
    from attendance.methods.utils import strtime_seconds as _strtime_secs
    from attendance.views.summary import build_monthly_summary
    from employee.models import Employee
    from leave.models import AvailableLeave, LEAVE_IN_EFFECT_STATUSES, LeaveRequest
    from offboarding.models import ResignationLetter
    from projects.models import ProjectAssignment

    today = timezone.localdate()
    default_end = today.replace(day=1) - timedelta(days=1)
    default_start = default_end.replace(day=1)
    start_date = _parse_api_date(request.GET.get("start_date"), default_start)
    end_date = _parse_api_date(request.GET.get("end_date"), default_end)
    if start_date is None or end_date is None:
        return JsonResponse({"error": "start_date and end_date must use YYYY-MM-DD"}, status=400)
    if start_date > end_date:
        return JsonResponse({"error": "start_date must be before or equal to end_date"}, status=400)

    employees = Employee.objects.filter(is_active=True).select_related(
        "employee_work_info",
        "employee_work_info__department_id",
        "employee_work_info__job_position_id",
        "employee_work_info__shift_id",
    )

    # Authoritative per-employee totals from the same engine that powers the
    # attendance monthly summary (leave/holiday/week-off/conflict aware).
    summary_rows, _total_working, _totals = build_monthly_summary(
        start_date, end_date, employees
    )
    summary_map = {row["employee"].pk: row for row in summary_rows}

    grace_seconds = _default_grace_seconds()
    start_map = _shift_start_map([e.pk for e in employees])
    period_attendance_ids = Attendance.objects.filter(
        employee_id__in=[e.pk for e in employees],
        attendance_date__range=(start_date, end_date),
    ).values_list("id", flat=True)
    late_minutes_map = _late_minutes_by_employee(
        period_attendance_ids, start_map, grace_seconds
    )

    rows = []
    for emp in employees:
        row = _payroll_employee_row(emp)
        work = getattr(emp, "employee_work_info", None)
        srow = summary_map.get(emp.pk, {})

        attendance_qs = Attendance.objects.filter(
            employee_id=emp,
            attendance_date__range=(start_date, end_date),
        )

        # Half days: attendance records whose worked seconds land in the
        # [eff_min/2, eff_min) band — same rule as build_monthly_summary.
        half_days = 0
        for rec in attendance_qs.only(
            "at_work_second", "minimum_hour", "attendance_worked_hour"
        ):
            worked = rec.at_work_second or _seconds_from_worked_hour(
                rec.attendance_worked_hour
            )
            min_secs = (
                _strtime_secs(rec.minimum_hour) if rec.minimum_hour else 0
            )
            if min_secs <= 0:
                continue
            eff_min = max(0, min_secs - grace_seconds)
            if eff_min / 2 <= worked < eff_min:
                half_days += 1

        late_days = AttendanceLateComeEarlyOut.objects.filter(
            employee_id=emp,
            attendance_id__attendance_date__range=(start_date, end_date),
            type="late_come",
        ).count()
        late_minutes = late_minutes_map.get(emp.pk, 0)

        leave_qs = LeaveRequest.objects.filter(
            employee_id=emp,
            start_date__lte=end_date,
            end_date__gte=start_date,
            status__in=LEAVE_IN_EFFECT_STATUSES,
        )
        approved_leave = []
        for leave in leave_qs.select_related("leave_type_id"):
            approved_leave.append({
                "leave_type": getattr(leave.leave_type_id, "name", None),
                "leave_type_payment": getattr(leave.leave_type_id, "payment", None),
                "start_date": leave.start_date.isoformat(),
                "end_date": leave.end_date.isoformat() if leave.end_date else None,
                "requested_days": leave.requested_days,
            })

        balances = AvailableLeave.objects.filter(employee_id=emp).select_related("leave_type_id")
        leave_balances = [
            {
                "leave_type": getattr(balance.leave_type_id, "name", None),
                "available_days": balance.available_days,
                "carryforward_days": balance.carryforward_days,
                "total_leave_days": balance.total_leave_days,
            }
            for balance in balances
        ]

        resignations = list(
            ResignationLetter.objects.filter(employee_id=emp).values(
                "status", "planned_to_leave_on", "description", "reject_reason"
            )
        )
        for resignation in resignations:
            resignation["planned_to_leave_on"] = (
                resignation["planned_to_leave_on"].isoformat()
                if resignation["planned_to_leave_on"] else None
            )

        assignments = []
        assignment_qs = ProjectAssignment.objects.filter(employee=emp).filter(
            Q(start_date__lte=end_date, end_date__isnull=True)
            | Q(start_date__lte=end_date, end_date__gte=start_date)
        ).select_related("project")
        for assignment in assignment_qs:
            assignments.append({
                "project_name": assignment.project.name,
                "project_code": assignment.project.code,
                "role": assignment.role,
                "start_date": assignment.start_date.isoformat() if assignment.start_date else None,
                "end_date": assignment.end_date.isoformat() if assignment.end_date else None,
                "status": assignment.status,
            })

        present = float(srow.get("present") or 0)
        paid_leave = float(srow.get("paid_leave") or 0)
        unpaid_leave = float(srow.get("unpaid_leave") or 0)
        absent = float(srow.get("absent") or 0)
        schedule = getattr(work, "shift_id", None)
        row.update({
            "scheduled_workdays": srow.get("working_days"),
            "week_off_days": srow.get("week_off"),
            "holiday_days": srow.get("holiday"),
            "work_schedule": {
                "shift": getattr(schedule, "employee_shift", None),
                "shift_id": schedule.id if schedule else None,
            },
            "attendance_summary": {
                "present_days": present,
                "late_days": late_days,
                "half_days": half_days,
                "worked_day_equivalents": round(present, 2),
                "absent_days": absent,
                "paid_leave_days": paid_leave,
                "unpaid_leave_days": unpaid_leave,
                "late_minutes": late_minutes,
                "hours_worked": round(
                    (srow.get("worked_seconds") or 0) / 3600, 2
                ),
                "overtime_hours": round(
                    (srow.get("overtime_seconds") or 0) / 3600, 2
                ),
            },
            "approved_leave": approved_leave,
            "paid_leave_days": paid_leave,
            "unpaid_leave_days": unpaid_leave,
            "leave_balances": leave_balances,
            "resignation_records": resignations,
            "project_assignments": assignments,
        })
        rows.append(row)

    from base.models import Department, JobPosition

    departments = [
        {"id": d.id, "name": d.department, "is_active": d.is_active}
        for d in Department.objects.all()
    ]
    positions = [
        {"id": p.id, "name": p.job_position,
         "department_id": getattr(p.department_id, "id", None)}
        for p in JobPosition.objects.select_related("department_id").all()
    ]

    return JsonResponse({
        "generated_at": timezone.now().isoformat(),
        "period": {"start_date": start_date.isoformat(), "end_date": end_date.isoformat()},
        "summary": {
            "employee_count": len(rows),
            "total_present": _totals.get("total_present"),
            "total_absent": _totals.get("total_absent"),
            "total_paid_leave": _totals.get("total_paid_leave"),
            "total_unpaid_leave": _totals.get("total_unpaid_leave"),
        },
        "departments": departments,
        "positions": positions,
        "employees": rows,
    })
