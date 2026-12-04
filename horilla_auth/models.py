from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils.translation import gettext_lazy as _


class HorillaUser(AbstractUser):
    ROLE_ADMIN = "admin"
    ROLE_HR_STAFF = "hr_staff"
    ROLE_EMPLOYEE = "employee"
    ROLE_CHOICES = (
        (ROLE_ADMIN, "Admin"),
        (ROLE_HR_STAFF, "HR Staff"),
        (ROLE_EMPLOYEE, "Employee"),
    )

    is_new_employee = models.BooleanField(default=False)
    # Rekta-HRM style three-tier role: admin manages everything, hr_staff
    # manages employee records, employee is the regular ESS user.
    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default=ROLE_EMPLOYEE,
        verbose_name="Role",
    )

    class Meta:
        swappable = "AUTH_USER_MODEL"
        verbose_name = _("User")
        verbose_name_plural = _("Users")

    @property
    def is_admin_role(self):
        return self.is_superuser or self.role == self.ROLE_ADMIN

    @property
    def is_hr_role(self):
        return self.is_admin_role or self.role == self.ROLE_HR_STAFF

    def can_manage_employees(self):
        return self.is_hr_role


class LegacyUser(models.Model):
    id = models.BigAutoField(primary_key=True)
    username = models.CharField(max_length=150)
    password = models.CharField(max_length=128)
    first_name = models.CharField(max_length=150, blank=True)
    last_name = models.CharField(max_length=150, blank=True)
    email = models.EmailField(blank=True)
    is_staff = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    is_superuser = models.BooleanField(default=False)
    last_login = models.DateTimeField(blank=True, null=True)
    date_joined = models.DateTimeField(blank=True, null=True)

    class Meta:
        db_table = "auth_user"
        managed = False


class AuthUserGroups(models.Model):
    user = models.ForeignKey(LegacyUser, db_column="user_id", on_delete=models.CASCADE)
    group_id = models.IntegerField(db_column="group_id")

    class Meta:
        db_table = "auth_user_groups"
        managed = False


class AuthUserUserPermissions(models.Model):
    user = models.ForeignKey(LegacyUser, db_column="user_id", on_delete=models.CASCADE)
    permission_id = models.IntegerField(db_column="permission_id")

    class Meta:
        db_table = "auth_user_user_permissions"
        managed = False
