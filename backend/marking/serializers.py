from typing import Any

from rest_framework import serializers

from assessments.serializers import MarkAllocation
from common.api import StrictRequestSerializer

from .calculation import contribution
from .models import Mark


class MarkPatchSerializer(StrictRequestSerializer):
    status = serializers.ChoiceField(choices=Mark.Status.choices)
    raw_mark = MarkAllocation(allow_zero=True, allow_null=True)
    reason = serializers.CharField(max_length=500, required=False, default="")

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if "raw_mark" not in attrs:
            raise serializers.ValidationError(
                {"raw_mark": "Include the raw mark or explicit null."}
            )
        if (attrs["status"] == Mark.Status.GRADED) != (attrs["raw_mark"] is not None):
            raise serializers.ValidationError(
                {"raw_mark": "Graded status requires a raw mark. Other statuses require null."}
            )
        return attrs


class MarkInputSerializer(MarkPatchSerializer):
    module_enrollment_id = serializers.UUIDField()


class BulkMarksSerializer(StrictRequestSerializer):
    marks: serializers.ListSerializer[Any] = serializers.ListSerializer(
        child=MarkInputSerializer(), min_length=1, max_length=100
    )


class FeedbackInputSerializer(StrictRequestSerializer):
    comment = serializers.CharField(max_length=10000, allow_blank=True)
    reason = serializers.CharField(max_length=500, required=False, default="")


class MarkRecordSerializer(serializers.ModelSerializer[Mark]):
    module_enrollment_id = serializers.UUIDField()
    contribution = serializers.SerializerMethodField()

    class Meta:
        model = Mark
        fields = (
            "id",
            "module_enrollment_id",
            "raw_mark",
            "status",
            "contribution",
            "awaiting_release",
        )

    def get_contribution(self, mark: Mark) -> str | None:
        return contribution(
            mark.raw_mark, mark.assessment_item.raw_max_mark, mark.assessment_item.allocated_mark
        )


class ReleasedMarkSerializer(serializers.ModelSerializer[Mark]):
    raw_mark = serializers.DecimalField(
        source="released_raw_mark",
        max_digits=12,
        decimal_places=4,
        allow_null=True,
    )
    status = serializers.CharField(source="released_status")
    comment = serializers.CharField(source="released_comment")
    contribution = serializers.SerializerMethodField()

    class Meta:
        model = Mark
        fields = ("id", "raw_mark", "status", "comment", "contribution")

    def get_contribution(self, mark: Mark) -> str | None:
        return contribution(
            mark.released_raw_mark,
            mark.assessment_item.raw_max_mark,
            mark.assessment_item.allocated_mark,
        )
