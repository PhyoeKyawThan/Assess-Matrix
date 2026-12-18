from typing import Any

from rest_framework import serializers

from common.api import StateConflict, StrictCatalogSerializer

from .models import MAX_STUDY_SEMESTERS, Module

CODE = r"^[A-Z0-9][A-Z0-9_-]*$"


class ModuleSerializer(StrictCatalogSerializer[Module]):
    immutable = ("code",)
    code = serializers.RegexField(CODE, max_length=32)
    semester = serializers.IntegerField(min_value=1, max_value=MAX_STUDY_SEMESTERS)

    class Meta:
        model = Module
        fields = ["id", "code", "title", "semester"]

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        module = self.instance
        semester = attrs.get("semester", getattr(module, "semester", None))
        if isinstance(module, Module) and semester != module.semester:
            if module.moduleoffering_set.exists():
                raise StateConflict(
                    "A module's semester cannot change after assignment."
                )
        return attrs
