import uuid

from django.conf import settings
from django.db import models


class PerformanceTarget(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    module_offering = models.ForeignKey("teaching.ModuleOffering", on_delete=models.PROTECT)
    target_percentage = models.DecimalField(max_digits=5, decimal_places=2)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["student", "module_offering"], name="one_target_per_module"
            ),
            models.CheckConstraint(
                condition=models.Q(target_percentage__gte=0, target_percentage__lte=100),
                name="target_percentage_bounds",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.student_id} · {self.module_offering_id}"
