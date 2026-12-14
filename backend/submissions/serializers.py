from datetime import datetime
from typing import TYPE_CHECKING, Any, TypedDict, cast

from django.http import QueryDict
from django.utils import timezone
from rest_framework import serializers
from rest_framework.request import Request

from assessments.models import AssessmentItem
from assessments.serializers import AssessmentDateTime, AssignedRelation, ItemSerializer
from common.api import StrictCatalogSerializer
from marking.models import Mark
from marking.serializers import ReleasedMarkSerializer
from teaching.models import ModuleEnrollment

from .media import check_upload
from .models import Extension, PrivateFile, Submission, SubmissionVersion
from .services import Payload, save_extension

if TYPE_CHECKING:
    from django_stubs_ext import WithAnnotations


class ExtensionSerializer(StrictCatalogSerializer[Extension]):
    immutable = ("assessment_item_id", "module_enrollment_id")
    assessment_item_id = AssignedRelation(
        AssessmentItem.objects.all(),
        "category__assessment_plan__module_offering__teaching_assignment__lecturer",
        "assessment_item",
    )
    module_enrollment_id = AssignedRelation(
        ModuleEnrollment.objects.all(),
        "module_offering__teaching_assignment__lecturer",
        "module_enrollment",
    )
    ends_at = AssessmentDateTime()
    reason = serializers.CharField(max_length=500)

    class Meta:
        model = Extension
        fields = ("id", "assessment_item_id", "module_enrollment_id", "ends_at", "reason")

    def create(self, validated_data: dict[str, Any]) -> Extension:
        return save_extension(
            validated_data["assessment_item"],
            self.context["request"].user,
            validated_data["module_enrollment"],
            validated_data["ends_at"],
            validated_data["reason"],
        )

    def update(self, instance: Extension, validated_data: dict[str, Any]) -> Extension:
        return save_extension(
            instance.assessment_item,
            self.context["request"].user,
            instance.module_enrollment,
            validated_data.get("ends_at"),
            validated_data.get("reason"),
            instance,
        )


class FileSerializer(serializers.ModelSerializer[PrivateFile]):
    class Meta:
        model = PrivateFile
        fields = ("id", "name", "size", "content_type")


class SubmissionSerializer(serializers.ModelSerializer[Submission]):
    assessment_item_id = serializers.UUIDField()
    module_enrollment_id = serializers.UUIDField()
    status = serializers.SerializerMethodField()

    class Meta:
        model = Submission
        fields = ("id", "assessment_item_id", "module_enrollment_id", "submitted_at", "status")

    def get_status(self, instance: Submission) -> str:
        return "SUBMITTED"


class VersionSerializer(serializers.ModelSerializer[SubmissionVersion]):
    files = FileSerializer(many=True)
    links = serializers.ListField(child=serializers.URLField())

    class Meta:
        model = SubmissionVersion
        fields = ("id", "sequence", "submitted_at", "files", "text", "links")


class EffectiveDeadline(TypedDict):
    effective_ends_at: datetime


class StudentItemSerializer(ItemSerializer):
    effective_ends_at = serializers.DateTimeField(read_only=True)
    released_mark = serializers.SerializerMethodField()

    class Meta(ItemSerializer.Meta):
        fields = (*ItemSerializer.Meta.fields, "effective_ends_at", "released_mark")

    def get_released_mark(self, instance: AssessmentItem) -> dict[str, Any] | None:
        marks = cast(list[Mark], vars(instance)["own_released_marks"])
        return ReleasedMarkSerializer(marks[0]).data if marks else None

    def get_state(self, instance: AssessmentItem) -> AssessmentItem.State:
        now = timezone.now()
        state = instance.state_at(now)
        if (
            state == AssessmentItem.State.CLOSED
            and not instance.closed_at
            and now
            < cast("WithAnnotations[AssessmentItem, EffectiveDeadline]", instance).effective_ends_at
        ):
            return AssessmentItem.State.OPEN
        return state


def validate_multipart(request: Request, keys: set[str], repeated: set[str]) -> QueryDict:
    data = request.data
    if not isinstance(data, QueryDict) or set(data) - keys:
        raise serializers.ValidationError("Provide only supported multipart fields.")
    if any(len(data.getlist(key)) > 1 for key in keys - repeated):
        raise serializers.ValidationError("A single-value multipart field was repeated.")
    return data


def submission_payload(request: Request) -> Payload:
    data = validate_multipart(request, {"text", "files", "links"}, {"files", "links"})
    incoming_files = request.FILES.getlist("files")
    if len(incoming_files) != len(data.getlist("files")) or set(request.FILES) - {"files"}:
        raise serializers.ValidationError(
            {"files": "Use upload parts for files and text parts for other fields."}
        )
    if len(incoming_files) > 3:
        raise serializers.ValidationError({"files": "Provide at most three files."})
    text = serializers.CharField(allow_blank=True, max_length=10000).run_validation(
        data.get("text", "")
    )
    urls = serializers.ListField(child=serializers.URLField(max_length=2048), max_length=5)
    links = cast(list[str], urls.run_validation(data.getlist("links")))
    if any(not link.lower().startswith(("https://", "http://")) for link in links):
        raise serializers.ValidationError({"links": "Use HTTP or HTTPS links."})
    if not (text or links or incoming_files):
        raise serializers.ValidationError("Provide text, a link or a file.")
    return Payload(text, links, [check_upload(file) for file in incoming_files])
