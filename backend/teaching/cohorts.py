"""Shared placement and teaching scope. A blank is a value, never a wildcard."""

import re
from typing import Any

from django.db.models import Model, QuerySet
from rest_framework import serializers

from common.api import StateConflict
from curriculum.models import ModuleProgram

MIXED = "Use either named sections or one unsplit cohort for this program, semester and term."
RECONCILE = "This module has a legacy offering. Reconcile its original roster before changing it."
PROTECTED = "An assessment plan or result sheet protects this offering."


def normalize_section(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(
        r"(?:[A-Za-z0-9][A-Za-z0-9_-]{0,11})?", value.strip()
    ):
        raise serializers.ValidationError(
            "Use a letter or digit first, then letters, digits, - or _ (12 characters maximum)."
        )
    return value.strip().upper()


class SectionField(serializers.CharField):
    def __init__(self, **kwargs: Any) -> None:
        super().__init__(allow_blank=True, **kwargs)

    def to_internal_value(self, data: Any) -> str:
        return normalize_section(data)


class CohortFilters(serializers.Serializer[Any]):
    program_code = serializers.ChoiceField(choices=ModuleProgram.choices, required=False)
    section = SectionField(required=False)


def filter_cohort[M: Model](rows: QuerySet[M], params: Any, prefix: str = "") -> QuerySet[M]:
    filters = CohortFilters(data=params)
    filters.is_valid(raise_exception=True)
    return rows.filter(**{prefix + key: value for key, value in filters.validated_data.items()})


def offering_program(semester: int, code: str | None) -> str:
    if semester <= 2 and (code is None or code == ModuleProgram.CST):
        return ModuleProgram.CST
    if semester > 2 and code in (ModuleProgram.CS, ModuleProgram.CT):
        return code
    raise serializers.ValidationError(
        {"program_code": "Choose CST for semesters 1–2 or CS or CT for semesters 3–10."}
    )


def require_same_mode(section: str, existing: set[str]) -> None:
    if any(bool(section) != bool(other) for other in existing):
        raise StateConflict(MIXED)
