import uuid

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.db import models


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, login_id, password, **extra_fields):
        email = self.normalize_login_id(extra_fields.pop("email", None) or login_id)
        user = self.model(login_id=email, email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    @staticmethod
    def normalize_login_id(login_id):
        return (login_id or "").strip().casefold()

    def create_user(self, login_id, password=None, **extra_fields):
        if not password:
            raise ValueError("A password is required.")
        return self._create_user(login_id, password, **extra_fields)

    def create_superuser(self, login_id, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("display_name", login_id)
        user = self._create_user(login_id, password, **extra_fields)
        RoleAssignment.objects.get_or_create(user=user, role="administrator", defaults={"active": True})
        return user


class UserAccount(AbstractBaseUser, PermissionsMixin):
    login_id = models.EmailField(max_length=254, unique=True)
    display_name = models.CharField(max_length=200)
    email = models.EmailField(max_length=254, unique=True)
    password_change_required = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    revision = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()
    USERNAME_FIELD = "login_id"
    REQUIRED_FIELDS = ["display_name"]

    class Meta:
        db_table = "am_user_account"

    def save(self, *args, **kwargs):
        email = UserManager.normalize_login_id(self.email or self.login_id)
        self.email = email
        self.login_id = email
        super().save(*args, **kwargs)


class RoleAssignment(models.Model):
    ROLES = [(r, r.replace("_", " ").title()) for r in ("administrator", "student_affairs", "lecturer", "student")]
    user = models.ForeignKey(UserAccount, related_name="role_assignments", on_delete=models.CASCADE)
    role = models.CharField(max_length=32, choices=ROLES)
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "am_role_assignment"
        constraints = [models.UniqueConstraint(fields=["user", "role"], name="am_unique_user_role")]


class AccountPreference(models.Model):
    user = models.OneToOneField(UserAccount, related_name="preferences", on_delete=models.CASCADE)
    locale = models.CharField(max_length=8, default="en")
    timezone = models.CharField(max_length=64, default="Asia/Yangon")

    class Meta:
        db_table = "am_account_preference"


class StudentProfile(models.Model):
    user = models.OneToOneField(UserAccount, related_name="student_profile", on_delete=models.PROTECT)
    profile_state = models.CharField(max_length=24, default="active")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "am_student_profile"


class LecturerProfile(models.Model):
    user = models.OneToOneField(UserAccount, related_name="lecturer_profile", on_delete=models.PROTECT)
    profile_state = models.CharField(max_length=24, default="active")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "am_lecturer_profile"


class AuthSession(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(UserAccount, related_name="auth_sessions", on_delete=models.CASCADE)
    active_role = models.CharField(max_length=32, choices=RoleAssignment.ROLES)
    refresh_jti = models.CharField(max_length=64, blank=True)
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "am_auth_session"


class IdempotencyRecord(models.Model):
    actor = models.ForeignKey(UserAccount, on_delete=models.CASCADE)
    endpoint = models.CharField(max_length=160)
    key = models.CharField(max_length=128)
    request_hash = models.CharField(max_length=64)
    status_code = models.PositiveSmallIntegerField()
    response_body = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "am_idempotency_record"
        constraints = [models.UniqueConstraint(fields=["actor", "endpoint", "key"], name="am_unique_idempotency_key")]

