import re
from typing import Literal
from uuid import UUID

from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.parsers import JSONParser
from rest_framework.request import Request
from rest_framework.response import Response

from accounts.models import User
from assessments.models import AssessmentItem
from assessments.serializers import EmptyActionSerializer
from submissions.services import visible_items
from submissions.views import SubmissionScope
from teaching.models import ModuleEnrollment

from .models import Mark
from .serializers import (
    BulkMarksSerializer,
    FeedbackInputSerializer,
    MarkPatchSerializer,
    MarkRecordSerializer,
)
from .services import Entry, complete_item, record_feedback, record_marks, release_item


def expected_revision(request: Request) -> int:
    value = request.headers.get("If-Match", "")
    if not re.fullmatch(r'"[1-9][0-9]{0,9}"', value):
        raise serializers.ValidationError({"If-Match": "Include the current markbook ETag."})
    return int(value[1:-1])


def with_revision(response: Response, item: AssessmentItem) -> Response:
    response["ETag"] = f'"{item.mark_revision}"'
    return response


class ItemMarking(SubmissionScope[AssessmentItem]):
    read_roles = write_roles = (User.Role.LECTURER,)
    parser_classes = [JSONParser]

    def item(self, id: UUID) -> AssessmentItem:
        return get_object_or_404(visible_items(self.actor), pk=id)


class Markbook(ItemMarking):
    def get(self, request: Request, id: UUID) -> Response:
        item = self.item(id)
        roster = item.category.assessment_plan.module_offering.roster.select_related(
            "semester_enrollment__student"
        ).order_by("semester_enrollment__roll_number", "pk")
        if self.paginator is None:
            raise RuntimeError("The markbook requires pagination.")
        page: list[ModuleEnrollment] | None = self.paginator.paginate_queryset(
            roster,
            request,
            view=self,
        )
        if page is None:
            raise RuntimeError("The markbook requires a paginated roster.")
        marks = {
            mark.module_enrollment_id: mark
            for mark in item.marks.filter(module_enrollment__in=page).select_related(
                "assessment_item"
            )
        }
        rows = []
        for enrollment in page:
            student = enrollment.semester_enrollment.student
            mark = marks.get(enrollment.pk)
            rows.append(
                {
                    "module_enrollment_id": str(enrollment.pk),
                    "student_name": student.get_full_name() or student.username,
                    "roll_number": enrollment.semester_enrollment.roll_number,
                    "mark": MarkRecordSerializer(mark).data if mark is not None else None,
                }
            )
        response = self.get_paginated_response(rows)
        response.data["graded_count"] = item.marks.filter(
            module_enrollment__in=roster, status=Mark.Status.GRADED, raw_mark__isnull=False
        ).count()
        return with_revision(response, item)


class BulkMarks(ItemMarking):
    def post(self, request: Request, id: UUID) -> Response:
        item = self.item(id)
        revision = expected_revision(request)
        data = BulkMarksSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        entries = [
            Entry(row["module_enrollment_id"], row["status"], row["raw_mark"], row["reason"])
            for row in data.validated_data["marks"]
        ]
        item, saved = record_marks(item, self.actor, revision, entries)
        return with_revision(
            Response(
                {
                    "count": len(saved),
                    "next": None,
                    "previous": None,
                    "results": MarkRecordSerializer(saved, many=True).data,
                }
            ),
            item,
        )


class MarkAction(ItemMarking):
    action: Literal["complete", "release"] = "complete"

    def post(self, request: Request, id: UUID) -> Response:
        item = self.item(id)
        revision = expected_revision(request)
        EmptyActionSerializer(data=request.data).is_valid(raise_exception=True)
        if self.action == "complete":
            item = complete_item(item, self.actor, revision)
            status = "COMPLETED"
        else:
            item = release_item(item, self.actor, revision)
            status = "RELEASED"
        return with_revision(
            Response(
                {
                    "id": str(item.pk),
                    "status": status,
                    "revision": item.mark_revision,
                }
            ),
            item,
        )


class MarkScope(SubmissionScope[Mark]):
    write_roles = (User.Role.LECTURER,)
    parser_classes = [JSONParser]

    def mark(self, id: UUID) -> Mark:
        queryset = Mark.objects.select_related("assessment_item").filter(
            assessment_item__in=visible_items(self.actor)
        )
        if self.actor.role == User.Role.STUDENT:
            queryset = queryset.filter(
                module_enrollment__semester_enrollment__student=self.actor,
                released_at__isnull=False,
            )
        return get_object_or_404(queryset, pk=id)


class MarkDetail(MarkScope):
    def patch(self, request: Request, id: UUID) -> Response:
        mark = self.mark(id)
        revision = expected_revision(request)
        data = MarkPatchSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        values = data.validated_data
        item, saved = record_marks(
            mark.assessment_item,
            self.actor,
            revision,
            [
                Entry(
                    mark.module_enrollment_id,
                    values["status"],
                    values["raw_mark"],
                    values["reason"],
                )
            ],
        )
        return with_revision(Response(MarkRecordSerializer(saved[0]).data), item)


class MarkFeedback(MarkScope):
    def get(self, request: Request, id: UUID) -> Response:
        mark = self.mark(id)
        comment = mark.released_comment if self.actor.role == User.Role.STUDENT else mark.comment
        return Response({"comment": comment})

    def post(self, request: Request, id: UUID) -> Response:
        mark = self.mark(id)
        revision = expected_revision(request)
        data = FeedbackInputSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        values = data.validated_data
        item, mark = record_feedback(
            mark, self.actor, revision, values["comment"], values["reason"]
        )
        return with_revision(Response({"comment": mark.comment}, status=201), item)
