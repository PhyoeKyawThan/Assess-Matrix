from typing import Any

from rest_framework import serializers

from common.api import StrictRequestSerializer
from curriculum.models import ModuleProgram

from .models import Announcement, PublishedResult


class AnnouncementInput(StrictRequestSerializer):
    academic_period_id = serializers.UUIDField()
    semester = serializers.IntegerField(min_value=1, max_value=10)
    program_code = serializers.ChoiceField(choices=ModuleProgram.choices, allow_null=True)
    result_sheet_ids = serializers.ListField(
        child=serializers.UUIDField(), min_length=1, max_length=100
    )

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        ids = attrs["result_sheet_ids"]
        if len(set(ids)) != len(ids):
            raise serializers.ValidationError(
                {"result_sheet_ids": "Select each result sheet once."}
            )
        program = attrs["program_code"]
        if program and ((attrs["semester"] <= 2) != (program == ModuleProgram.CST)):
            raise serializers.ValidationError(
                {"program_code": "Select a program valid for the semester."}
            )
        return attrs


def announcement_record(row: Announcement) -> dict[str, Any]:
    modules = [
        {
            **{key: module[key] for key in ("code", "title", "allocation")},
            "result_sheet_ids": module.get("result_sheet_ids") or [module["result_sheet_id"]],
        }
        for module in row.report["modules"]
    ]
    return {
        "id": str(row.pk),
        "academic_period_id": str(row.academic_period_id),
        "period_label": row.report["period_label"],
        "semester": row.semester,
        "program_code": row.program_code or None,
        "result_sheet_ids": [pk for module in modules for pk in module["result_sheet_ids"]],
        "modules": modules,
        "student_count": row.report["student_count"],
        "status": "PUBLISHED" if row.published_at else "DRAFT",
        "created_at": serializers.DateTimeField().to_representation(row.created_at),
        "published_at": serializers.DateTimeField().to_representation(row.published_at)
        if row.published_at
        else None,
    }


def student_result(row: PublishedResult) -> dict[str, Any]:
    announcement = row.announcement
    if announcement.published_at is None:
        raise RuntimeError("Official results must belong to a published announcement.")
    return {
        "section": "",
        **row.record,
        "announcement_id": str(announcement.pk),
        "period_label": announcement.report["period_label"],
        "semester": announcement.semester,
        "published_at": serializers.DateTimeField().to_representation(announcement.published_at),
    }
