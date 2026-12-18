import uuid
from typing import Any

from django.contrib.auth.models import AbstractUser
from django.db import models, router, transaction


class PasswordRecovery(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE)
    token_version = models.PositiveIntegerField()
    requested_at = models.DateTimeField()
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True)

    def __str__(self) -> str:
        return str(self.pk)


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "ADMIN", "Administrator"
        LECTURER = "LECTURER", "Lecturer"
        STUDENT_AFFAIRS = "STUDENT_AFFAIRS", "Student Affairs"
        STUDENT = "STUDENT", "Student"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    role = models.CharField(max_length=24, choices=Role.choices)
    email = models.EmailField(blank=True)
    token_version = models.PositiveIntegerField(default=0, editable=False)
    REQUIRED_FIELDS = ["email", "role"]

    def save(self, *args: Any, **kwargs: Any) -> None:
        if self._state.adding:
            super().save(*args, **kwargs)
            return
        using = kwargs.get("using") or router.db_for_write(type(self), instance=self)
        fields = kwargs.get("update_fields")
        if fields is not None and not {"role", "is_active"}.intersection(fields):
            super().save(*args, **kwargs)
            return
        with transaction.atomic(using=using):
            previous = (
                type(self)
                .objects.using(using)
                .select_for_update()
                .filter(pk=self.pk)
                .values("role", "is_active", "token_version")
                .first()
            )
            if previous is not None:
                role_changed = (fields is None or "role" in fields) and previous[
                    "role"
                ] != self.role
                active_changed = (fields is None or "is_active" in fields) and previous[
                    "is_active"
                ] != self.is_active
                changed = role_changed or active_changed
                self.token_version = previous["token_version"] + int(changed)
                if changed and fields is not None:
                    kwargs["update_fields"] = {*fields, "token_version"}
            super().save(*args, **kwargs)
