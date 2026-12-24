from typing import Any

from rest_framework import serializers

from common.api import StateConflict, StrictCatalogSerializer

from .models import MAX_STUDY_SEMESTERS, Module, ModuleProgram

CODE = r"^[A-Z0-9][A-Z0-9_-]*$"


class ModuleSerializer(StrictCatalogSerializer[Module]):
    immutable = ("code",)
    code = serializers.RegexField(CODE, max_length=32)
    semester = serializers.IntegerField(min_value=1, max_value=MAX_STUDY_SEMESTERS)
    program_codes = serializers.ListField(
        child=serializers.ChoiceField(choices=ModuleProgram.choices),
        min_length=1,
        allow_empty=False,
    )

    class Meta:
        model = Module
        fields = ["id", "code", "title", "semester", "program_codes"]

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        module = self.instance
        semester = attrs.get("semester", getattr(module, "semester", None))
        codes = attrs.get("program_codes", getattr(module, "program_codes", []))
        if "program_codes" in attrs:
            attrs["program_codes"] = sorted(set(codes))
        valid_codes = {"CST"} if semester <= 2 else {"CS", "CT"}
        if not codes or not set(codes).issubset(valid_codes):
            raise serializers.ValidationError(
                {"program_codes": "Use CST for semesters 1–2, or CS/CT for semesters 3–10."}
            )
        if isinstance(module, Module) and semester != module.semester:
            if module.moduleoffering_set.exists():
                raise StateConflict(
                    "A module's semester cannot change after assignment."
                )
        return attrs
