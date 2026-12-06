"""
Seed the Rekta-HRM demo dataset (departments, positions, employees, leave
types, leave requests) into Horilla. Mirrors Rekta-HRM's seed-hrm.js.

Usage: python manage.py seed_rekta_hrm
Idempotent: skips if Rekta departments already exist.
"""

import datetime

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from base.models import Company, Department, JobPosition
from employee.models import Employee, EmployeeWorkInformation
from leave.models import LeaveRequest, LeaveType

TODAY = timezone.localdate()


def add_days(days):
    return TODAY + datetime.timedelta(days=days)


class Command(BaseCommand):
    help = "Seed Rekta-HRM demo data"

    def handle(self, *args, **options):
        company = Company.objects.first()
        if not company:
            self.stderr.write("No company found — run base seed first.")
            return

        # Enable employee self-service clock in/out for this company
        # (runs even when Rekta data already exists, so re-running the seed
        # can repair a disabled setting)
        from attendance.models import AttendanceGeneralSetting

        att_setting, _ = AttendanceGeneralSetting.objects.get_or_create(
            company_id=company, defaults={"enable_check_in": True}
        )
        if not att_setting.enable_check_in:
            att_setting.enable_check_in = True
            att_setting.save(update_fields=["enable_check_in"])

        if Employee.objects.filter(email__endswith="@rektabuild.local").exists():
            self.stdout.write("Rekta data already present; skipping.")
            return

        dep = {}
        for name, code in [
            ("Engineering", "ENG"),
            ("Construction Operations", "OPS"),
            ("Safety & Compliance", "HSE"),
            ("Administration", "ADM"),
            ("Procurement Liaison", "PRC"),
        ]:
            d, _ = Department.objects.get_or_create(department=name)
            d.company_id.add(company)
            dep[code] = d

        pos = {}
        for title, code in [
            ("Project Engineer", "ENG"),
            ("Civil Engineer", "ENG"),
            ("Site Foreman", "OPS"),
            ("Mason", "OPS"),
            ("Carpenter", "OPS"),
            ("Heavy Equipment Operator", "OPS"),
            ("Safety Officer", "HSE"),
            ("HR Officer", "ADM"),
            ("Admin Assistant", "ADM"),
            ("Liaison Officer", "PRC"),
        ]:
            p, _ = JobPosition.objects.get_or_create(
                job_position=title, department_id=dep[code]
            )
            p.company_id.add(company)
            pos[title] = p

        people = [
            ("Maria", "Santos", "Mindoro Cruz", "female", "HR Officer", "ADM", "regular"),
            ("Juan", "Dela Cruz", None, "male", "Project Engineer", "ENG", "regular"),
            ("Ana", "Reyes", None, "female", "Civil Engineer", "ENG", "regular"),
            ("Pedro", "Ramos", None, "male", "Site Foreman", "OPS", "regular"),
            ("Jose", "Bautista", None, "male", "Mason", "OPS", "project-based"),
            ("Mario", "Garcia", None, "male", "Carpenter", "OPS", "project-based"),
            ("Luis", "Mendoza", None, "male", "Heavy Equipment Operator", "OPS", "contractual"),
            ("Rosa", "Villanueva", None, "female", "Safety Officer", "HSE", "regular"),
            ("Carla", "Flores", None, "female", "Admin Assistant", "ADM", "probationary"),
            ("Noel", "Aquino", None, "male", "Mason", "OPS", "project-based"),
            ("Elena", "Torres", None, "female", "Liaison Officer", "PRC", "regular"),
            ("Ramon", "Castillo", None, "male", "Carpenter", "OPS", "probationary"),
        ]

        emps = []
        for i, (first, last, middle, sex, position, dcode, estatus) in enumerate(people):
            email = f"{first}.{last}@rektabuild.local".lower()
            emp = Employee.objects.create(
                badge_id=f"RKT{i + 1:03d}",
                employee_first_name=first,
                employee_middle_name=middle or "",
                employee_last_name=last,
                email=email,
                phone=f"0917{str(1000000 + i * 1111)[:7]}",
                address="Cabuyao, Laguna",
                gender=sex,
                is_active=True,
            )
            wi, _ = EmployeeWorkInformation.objects.get_or_create(employee_id=emp)
            wi.department_id = dep[dcode]
            wi.job_position_id = pos[position]
            wi.date_joining = add_days(-400 + i * 20)
            wi.employment_status = estatus
            wi.company_id = company
            wi.save()
            emps.append(emp)

        # Supervisors: Jose, Mario, Noel, Ramon report to Pedro Ramos
        supervisor = emps[3]
        for idx in (4, 5, 9, 11):
            emps[idx].employee_work_info.reporting_manager_id = supervisor
            emps[idx].employee_work_info.save()

        # Link demo hr_staff login to Maria Santos
        U = get_user_model()
        hr_user, _ = U.objects.get_or_create(
            username="hr@rektabuild.local",
            defaults={"email": "hr@rektabuild.local", "role": "hr_staff"},
        )
        hr_user.role = "hr_staff"
        hr_user.set_password("password123")
        hr_user.save()
        emps[0].employee_user_id = hr_user
        emps[0].save()

        # Leave types (Rekta defaults)
        types = {}
        for name, days, paid in [
            ("Vacation", 15, "paid"),
            ("Sick", 15, "paid"),
            ("Maternity", 105, "paid"),
            ("Paternity", 7, "paid"),
            ("Emergency", 5, "paid"),
            ("Unpaid", 0, "unpaid"),
        ]:
            lt, _ = LeaveType.objects.get_or_create(
                name=name, defaults={"payment": paid, "total_days": days}
            )
            types[name] = lt

        # Leave requests: two pending, one approved
        LeaveRequest.objects.create(
            employee_id=emps[2], leave_type_id=types["Vacation"],
            start_date=add_days(7), end_date=add_days(9), requested_days=3,
            description="Family trip", status="requested",
        )
        LeaveRequest.objects.create(
            employee_id=emps[6], leave_type_id=types["Sick"],
            start_date=add_days(3), end_date=add_days(3), requested_days=1,
            description="Medical check-up", status="requested",
        )
        LeaveRequest.objects.create(
            employee_id=emps[8], leave_type_id=types["Vacation"],
            start_date=add_days(14), end_date=add_days(15), requested_days=2,
            description="Personal matters", status="approved",
        )

        # Projects + assignments (Rekta seed: 3 projects, emps[1:] cycle,
        # regular -> Supervision, others -> Crew, start = today - 60d)
        try:
            from projects.models import Project, ProjectAssignment

            project_defs = [
                ("Riverside Condominium Tower", "Block A, Cabuyao"),
                ("Laguna Bypass Road Phase 2", "Km 12 Station"),
                ("Cabuyao Public Market Rehab", "Poblacion Site"),
            ]
            project_objs = []
            for pname, site in project_defs:
                code = "PRJ-" + pname.split()[0].upper()[:3]
                proj, _ = Project.objects.get_or_create(
                    code=code,
                    defaults={
                        "name": pname,
                        "construction_site": site,
                        "location": site,
                        "status": "active",
                        "start_date": add_days(-60),
                    },
                )
                proj.company_id.set([company])
                project_objs.append(proj)

            status_by_emp = {
                "regular": "Supervision",
                "probationary": "Crew",
                "contractual": "Crew",
                "project-based": "Crew",
            }
            for i, emp in enumerate(emps[1:]):
                proj = project_objs[i % 3]
                wi = emp.employee_work_info
                role = status_by_emp.get(wi.employment_status, "Crew")
                ProjectAssignment.objects.get_or_create(
                    project=proj,
                    employee=emp,
                    status="active",
                    defaults={
                        "role": role,
                        "start_date": add_days(-60),
                    },
                )
        except Exception as exc:  # projects app optional
            self.stdout.write(self.style.WARNING(f"Projects skipped: {exc}"))

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {len(emps)} employees, {len(dep)} departments, "
                f"{len(pos)} positions, {len(types)} leave types, 3 leave requests."
            )
        )
