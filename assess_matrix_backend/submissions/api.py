from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import URLValidator
from django.db import transaction
from django.db.models import Max, OuterRef, Q, Subquery
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from academics.models import ModuleEnrollment
from accounts.models import IdempotencyRecord
from assessments.common import (
    STAFF_ROLES,
    check_revision,
    datetime_text,
    decimal_text,
    lecturer_assigned_to_offering,
    page_response,
    record_idempotency,
    replay_idempotency,
    request_digest,
    require_role,
)
from assessments.models import AssessmentItem
from audit.models import AuditEvent
from core.errors import Conflict
from notifications.events import enqueue
from results.evidence import require_open
from submissions.models import AssessmentExtension, Submission, SubmissionVersion


class TaskListQuery(serializers.Serializer):
    page = serializers.IntegerField(min_value=1, default=1)
    page_size = serializers.IntegerField(min_value=1, max_value=100, default=20)
    search = serializers.CharField(max_length=200, required=False, allow_blank=True)

    def to_internal_value(self, data):
        unknown = set(data) - set(self.fields)
        if unknown:
            raise ValidationError({key: "Unknown field." for key in sorted(unknown)})
        return super().to_internal_value(data)


class SubmissionListQuery(TaskListQuery):
    pass


class SubmissionWrite(serializers.Serializer):
    text_payload = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    url_payload = serializers.CharField(
        required=False,
        allow_null=True,
        validators=[URLValidator()],
    )
    attachment_ids = serializers.ListField(
        child=serializers.CharField(max_length=200),
        required=True,
    )

    def to_internal_value(self, data):
        unknown = set(data) - set(self.fields)
        if unknown:
            raise ValidationError({key: "Unknown field." for key in sorted(unknown)})
        return super().to_internal_value(data)

    def validate(self, values):
        text = values.get("text_payload")
        url = values.get("url_payload")
        attachments = values.get("attachment_ids", [])
        if not (text and text.strip()) and not url and not attachments:
            raise ValidationError({"text_payload": "Provide text, a URL, or an attachment."})
        if attachments:
            raise ValidationError({"attachment_ids": "Private attachment uploads are not available yet."})
        return values


class OffsetDateTimeField(serializers.DateTimeField):
    def to_internal_value(self, value):
        parsed = parse_datetime(value) if isinstance(value, str) else value
        if not hasattr(parsed, "utcoffset") or parsed.utcoffset() is None:
            raise serializers.ValidationError("Include an explicit UTC offset.")
        return super().to_internal_value(value)


class ExtensionWrite(serializers.Serializer):
    student_id = serializers.CharField(max_length=200)
    revised_deadline = OffsetDateTimeField()
    reason = serializers.CharField(max_length=1000, allow_blank=False, trim_whitespace=True)

    def to_internal_value(self, data):
        unknown = set(data) - set(self.fields)
        if unknown:
            raise ValidationError({key: "Unknown field." for key in sorted(unknown)})
        values = super().to_internal_value(data)
        values["reason"] = values["reason"].strip()
        if not values["reason"]:
            raise ValidationError({"reason": "Provide a reason for the extension."})
        return values


def _model_validate(instance):
    try:
        instance.full_clean()
    except DjangoValidationError as exc:
        raise ValidationError(exc.message_dict if hasattr(exc, "message_dict") else exc.messages) from None


def _assessment_item_data(item):
    return {
        "id": str(item.pk),
        "assessment_plan_id": str(item.assessment_plan_id),
        "plan_category_id": str(item.plan_category_id),
        "module_offering_id": str(item.module_offering_id),
        "item_code": item.item_code,
        "item_name": item.item_name,
        "distributed_mark": decimal_text(item.distributed_mark),
        "mode_code": item.mode_code,
        "opens_at": datetime_text(item.opens_at),
        "closes_at": datetime_text(getattr(item, "_extension_deadline", None) or item.closes_at),
        "state": item.state,
        "revision": item.revision,
    }


def _version_data(version):
    return {
        "id": str(version.pk),
        "version_number": version.version_number,
        "submitted_at": datetime_text(version.submitted_at),
        "text_payload": version.text_payload,
        "url_payload": version.url_payload,
        "attachment_ids": [],
    }


def _submission_data(submission, *, through_version=None):
    versions = submission.versions.all()
    if through_version is not None:
        versions = versions.filter(version_number__lte=through_version).order_by("version_number", "id")
    return {
        "id": str(submission.pk),
        "module_enrollment_id": str(submission.module_enrollment_id),
        "assessment_item_id": str(submission.assessment_item_id),
        "state": submission.state,
        "versions": [_version_data(version) for version in versions],
    }


def _get_item(item_id):
    try:
        return AssessmentItem.objects.select_related("module_offering").get(pk=int(item_id))
    except (AssessmentItem.DoesNotExist, ValueError, TypeError):
        raise NotFound("Assessment item not found.") from None


def _get_submission(submission_id):
    try:
        return Submission.objects.select_related(
            "assessment_item__module_offering",
            "module_enrollment__term_placement__student__user",
        ).get(pk=int(submission_id))
    except (Submission.DoesNotExist, ValueError, TypeError):
        raise NotFound("Submission not found.") from None


def _get_extension(extension_id):
    try:
        return AssessmentExtension.objects.select_related(
            "assessment_item__module_offering",
            "module_enrollment__term_placement__student",
        ).get(pk=int(extension_id))
    except (AssessmentExtension.DoesNotExist, ValueError, TypeError):
        raise NotFound("Assessment extension not found.") from None


def _extension_data(extension):
    return {
        "id": str(extension.pk),
        "student_id": str(extension.module_enrollment.term_placement.student_id),
        "assessment_item_id": str(extension.assessment_item_id),
        "revised_deadline": datetime_text(extension.revised_deadline),
        "reason": extension.reason,
        "revision": extension.revision,
    }


def _require_submission_reader(request, submission):
    role = require_role(request, {"administrator", "student_affairs", "lecturer", "student"})
    if role == "student" and submission.module_enrollment.term_placement.student.user_id != request.user.pk:
        raise NotFound("Submission not found.")
    if role == "lecturer" and not lecturer_assigned_to_offering(
        request.user,
        submission.assessment_item.module_offering_id,
    ):
        raise NotFound("Submission not found.")
    return role


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def my_tasks(request):
    require_role(request, {"student"})
    query = TaskListQuery(data=request.query_params)
    query.is_valid(raise_exception=True)
    values = query.validated_data

    items = AssessmentItem.objects.filter(
        state="published",
        module_offering__state="active",
        module_offering__enrollments__membership_state="active",
        module_offering__enrollments__term_placement__state="active",
        module_offering__enrollments__term_placement__student__user_id=request.user.pk,
    ).annotate(
        _extension_deadline=Subquery(
            AssessmentExtension.objects.filter(
                assessment_item_id=OuterRef("pk"),
                module_enrollment__term_placement__student__user_id=request.user.pk,
                module_enrollment__membership_state="active",
                module_enrollment__term_placement__state="active",
            ).values("revised_deadline")[:1]
        )
    )
    search = values.get("search", "").strip()
    if search:
        items = items.filter(Q(item_code__icontains=search) | Q(item_name__icontains=search))
    items = (
        items.select_related("assessment_plan", "plan_category", "module_offering")
        .distinct()
        .order_by("item_code", "pk")
    )
    return page_response(request, items, _assessment_item_data, values["page"], values["page_size"])


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def my_submissions(request):
    require_role(request, {"student"})
    query = SubmissionListQuery(data=request.query_params)
    query.is_valid(raise_exception=True)
    values = query.validated_data
    rows = Submission.objects.filter(module_enrollment__term_placement__student__user_id=request.user.pk
                                     ).prefetch_related("versions").order_by("-updated_at", "pk")
    search = values.get("search", "").strip()
    if search:
        rows = rows.filter(Q(assessment_item__item_name__icontains=search) |
                           Q(assessment_item__item_code__icontains=search))
    return page_response(request, rows, _submission_data, values["page"], values["page_size"])


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def item_submissions(request, item_id):
    item = _get_item(item_id)
    role = require_role(
        request,
        {"administrator", "student_affairs", "lecturer"} if request.method == "GET" else {"student"},
    )

    if request.method == "GET":
        if role == "lecturer" and not lecturer_assigned_to_offering(request.user, item.module_offering_id):
            raise NotFound("Assessment item submissions not found.")
        query = SubmissionListQuery(data=request.query_params)
        query.is_valid(raise_exception=True)
        values = query.validated_data
        submissions = Submission.objects.filter(assessment_item=item).select_related(
            "module_enrollment__term_placement__student__user"
        ).prefetch_related("versions")
        search = values.get("search", "").strip()
        if search:
            submissions = submissions.filter(
                Q(module_enrollment__term_placement__student__user__display_name__icontains=search)
                | Q(module_enrollment__term_placement__student__user__email__icontains=search)
                | Q(module_enrollment__term_placement__roll_number__icontains=search)
            )
        submissions = submissions.order_by("module_enrollment__term_placement__roll_number", "pk")
        return page_response(
            request,
            submissions,
            _submission_data,
            values["page"],
            values["page_size"],
        )

    payload = SubmissionWrite(data=request.data)
    payload.is_valid(raise_exception=True)
    values = payload.validated_data
    idempotency_key = request.headers.get("Idempotency-Key", "").strip()
    if not 16 <= len(idempotency_key) <= 128:
        raise Conflict("idempotency_key_required", "A 16–128 character Idempotency-Key is required.")
    digest_payload = {
        "item_id": str(item.pk),
        "text_payload": values.get("text_payload"),
        "url_payload": values.get("url_payload"),
        "attachment_ids": values["attachment_ids"],
    }
    digest = request_digest(digest_payload)
    endpoint = "submission-create"

    with transaction.atomic():
        request.user.__class__.objects.select_for_update().get(pk=request.user.pk)
        existing = IdempotencyRecord.objects.select_for_update().filter(
            actor=request.user,
            endpoint=endpoint,
            key=idempotency_key,
        ).first()
        if existing:
            if existing.request_hash != digest:
                raise Conflict("idempotency_conflict", "The Idempotency-Key was already used for a different request.")
            submission = _get_submission(existing.response_body["submission_id"])
            target_version = int(existing.response_body["version_number"])
            return Response({"data": _submission_data(submission, through_version=target_version)}, status=existing.status_code)

        try:
            item = AssessmentItem.objects.select_for_update().select_related("module_offering").get(pk=item.pk)
        except AssessmentItem.DoesNotExist:
            raise NotFound("Assessment item not found.") from None
        enrollment = item.module_offering.enrollments.select_for_update().filter(
            term_placement__student__user_id=request.user.pk,
            term_placement__state="active",
            membership_state="active",
        ).first()
        if enrollment is None:
            raise NotFound("Assessment item not found.")
        require_open(item.module_offering_id)
        if item.state != "published" or item.module_offering.state != "active" or item.mode_code == "in_person" or item.module_offering.term.state == "archived":
            raise Conflict("submission_unavailable", "This assessment item is not accepting submissions.")
        now = timezone.now()
        if item.opens_at and now < item.opens_at:
            raise Conflict("submission_not_open", "This assessment item is not open yet.")
        extension = AssessmentExtension.objects.select_for_update().filter(
            module_enrollment=enrollment,
            assessment_item=item,
        ).first()
        effective_deadline = extension.revised_deadline if extension else item.closes_at
        if effective_deadline and now > effective_deadline:
            raise Conflict("submission_deadline_closed", "The submission deadline has passed.")

        submission = Submission.objects.select_for_update().filter(
            module_enrollment=enrollment,
            assessment_item=item,
        ).first()
        if submission is None:
            submission = Submission(
                module_enrollment=enrollment,
                assessment_item=item,
            )
            _model_validate(submission)
            submission.save()
        latest_version = submission.versions.aggregate(number=Max("version_number"))["number"] or 0
        version = SubmissionVersion(
            submission=submission,
            version_number=latest_version + 1,
            text_payload=values.get("text_payload"),
            url_payload=values.get("url_payload"),
        )
        _model_validate(version)
        version.save()
        enqueue('submission_received', version.pk, [request.user.pk])
        submission.updated_at = version.submitted_at
        submission.save(update_fields=["updated_at"])
        response_body = {"data": _submission_data(submission, through_version=version.version_number)}
        IdempotencyRecord.objects.create(
            actor=request.user,
            endpoint=endpoint,
            key=idempotency_key,
            request_hash=digest,
            status_code=201,
            response_body={
                "submission_id": str(submission.pk),
                "version_number": version.version_number,
            },
        )
        AuditEvent.objects.create(
            actor=request.user,
            action_code="submission_version_created",
            target_type="submission_version",
            target_id=str(version.pk),
            metadata={
                "submission_id": str(submission.pk),
                "assessment_item_id": str(item.pk),
                "version_number": version.version_number,
            },
        )

    return Response(response_body, status=201)


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def create_extension(request, item_id):
    role = require_role(request, {"administrator", "student_affairs", "lecturer"})
    item = _get_item(item_id)
    if role == "lecturer" and not lecturer_assigned_to_offering(request.user, item.module_offering_id):
        raise NotFound("Assessment item not found.")
    if request.method == "GET":
        query = SubmissionListQuery(data=request.query_params)
        query.is_valid(raise_exception=True)
        values = query.validated_data
        rows = AssessmentExtension.objects.filter(assessment_item=item).select_related(
            "module_enrollment__term_placement__student__user").order_by("pk")
        search = values.get("search", "").strip()
        if search:
            rows = rows.filter(Q(module_enrollment__term_placement__roll_number__icontains=search) |
                               Q(module_enrollment__term_placement__student__user__display_name__icontains=search))
        return page_response(request, rows, _extension_data, values["page"], values["page_size"])
    payload = ExtensionWrite(data=request.data)
    payload.is_valid(raise_exception=True)
    values = payload.validated_data
    student_id = _parse_student_id(values["student_id"])

    with transaction.atomic():
        request.user.__class__.objects.select_for_update().get(pk=request.user.pk)
        item = AssessmentItem.objects.select_for_update().select_related("module_offering").get(pk=item.pk)
        if role == "lecturer" and not lecturer_assigned_to_offering(request.user, item.module_offering_id):
            raise NotFound("Assessment item not found.")
        digest_payload = {
            "item_id": str(item.pk),
            "student_id": str(student_id),
            "revised_deadline": datetime_text(values["revised_deadline"]),
            "reason": values["reason"],
        }
        replay = replay_idempotency(request, "assessment-extension-create", digest_payload)
        if isinstance(replay, Response):
            return replay
        key, digest = replay

        require_open(item.module_offering_id)
        if item.state != "published" or item.module_offering.state != "active" or item.mode_code == "in_person" or item.module_offering.term.state == "archived":
            raise Conflict("extension_unavailable", "This assessment item cannot receive deadline extensions.")
        if item.closes_at is None:
            raise Conflict("extension_not_applicable", "This assessment item has no configured close time.")
        enrollment = ModuleEnrollment.objects.select_for_update().filter(
            module_offering_id=item.module_offering_id,
            term_placement__student_id=student_id,
            term_placement__state="active",
            membership_state="active",
        ).first()
        if enrollment is None:
            raise NotFound("Active student enrollment not found for this assessment item.")
        if values["revised_deadline"] <= timezone.now():
            raise ValidationError({"revised_deadline": "The revised deadline must be in the future."})
        if values["revised_deadline"] <= item.closes_at:
            raise ValidationError({"revised_deadline": "The revised deadline must be after the item's original close time."})

        if AssessmentExtension.objects.select_for_update().filter(
            module_enrollment=enrollment,
            assessment_item=item,
        ).exists():
            raise Conflict("extension_exists", "An extension already exists for this student and assessment item.")
        extension = AssessmentExtension(
            module_enrollment=enrollment,
            assessment_item=item,
            revised_deadline=values["revised_deadline"],
            reason=values["reason"],
            granted_by=request.user,
        )
        _model_validate(extension)
        extension.save()
        body = {
            "data": {
                "id": str(extension.pk),
                "state": "granted",
                "created_at": datetime_text(extension.created_at),
            }
        }
        replayed = record_idempotency(
            request,
            "assessment-extension-create",
            key,
            digest,
            body,
            200,
        )
        if replayed is not None:
            return replayed
        AuditEvent.objects.create(
            actor=request.user,
            action_code="submission.extension_granted",
            target_type="assessment_extension",
            target_id=str(extension.pk),
            metadata={
                "assessment_item_id": str(item.pk),
                "student_id": str(student_id),
                "revised_deadline": datetime_text(extension.revised_deadline),
                "revision": extension.revision,
            },
        )
    return Response(body, status=200)


def _parse_student_id(value):
    try:
        student_id = int(value)
    except (TypeError, ValueError):
        raise ValidationError({"student_id": "Enter a positive numeric student profile ID."}) from None
    if student_id < 1:
        raise ValidationError({"student_id": "Enter a positive numeric student profile ID."})
    return student_id


@api_view(["PATCH"])
@permission_classes([IsAuthenticated])
def update_extension(request, extension_id):
    role = require_role(request, {"administrator", "student_affairs", "lecturer"})
    extension = _get_extension(extension_id)
    if role == "lecturer" and not lecturer_assigned_to_offering(request.user, extension.assessment_item.module_offering_id):
        raise NotFound("Assessment extension not found.")
    payload = ExtensionWrite(data=request.data)
    payload.is_valid(raise_exception=True)
    values = payload.validated_data
    student_id = _parse_student_id(values["student_id"])

    with transaction.atomic():
        request.user.__class__.objects.select_for_update().get(pk=request.user.pk)
        item = AssessmentItem.objects.select_for_update().select_related("module_offering").get(
            pk=extension.assessment_item_id
        )
        if role == "lecturer" and not lecturer_assigned_to_offering(request.user, item.module_offering_id):
            raise NotFound("Assessment extension not found.")
        enrollment = ModuleEnrollment.objects.select_for_update().select_related(
            "term_placement__student"
        ).get(pk=extension.module_enrollment_id)
        extension = AssessmentExtension.objects.select_for_update().get(pk=extension.pk)
        require_open(item.module_offering_id)
        check_revision(request, extension)
        if student_id != enrollment.term_placement.student_id:
            raise ValidationError({"student_id": "The student scope of an extension cannot be changed."})
        if (
            item.state != "published"
            or item.module_offering.state != "active"
            or item.module_offering.term.state == "archived"
            or enrollment.membership_state != "active"
            or enrollment.term_placement.state != "active"
        ):
            raise Conflict("extension_unavailable", "The student or assessment item is no longer active.")
        if values["revised_deadline"] <= timezone.now():
            raise ValidationError({"revised_deadline": "The revised deadline must be in the future."})
        extension.revised_deadline = values["revised_deadline"]
        extension.reason = values["reason"]
        extension.revision += 1
        _model_validate(extension)
        extension.save(update_fields=["revised_deadline", "reason", "revision", "updated_at"])
        AuditEvent.objects.create(
            actor=request.user,
            action_code="submission.extension_updated",
            target_type="assessment_extension",
            target_id=str(extension.pk),
            metadata={
                "assessment_item_id": str(item.pk),
                "student_id": str(student_id),
                "revised_deadline": datetime_text(extension.revised_deadline),
                "revision": extension.revision,
            },
        )
        body = {"data": _extension_data(extension)}
    return Response(body)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def submission_versions(request, submission_id):
    submission = _get_submission(submission_id)
    _require_submission_reader(request, submission)
    query = SubmissionListQuery(data=request.query_params)
    query.is_valid(raise_exception=True)
    values = query.validated_data
    versions = submission.versions.all()
    search = values.get("search", "").strip()
    if search:
        versions = versions.filter(
            Q(text_payload__icontains=search)
            | Q(url_payload__icontains=search)
        )
    versions = versions.order_by("version_number", "pk")
    return page_response(request, versions, _version_data, values["page"], values["page_size"])


@api_view(["POST"])
def attachment_upload(request, version_id):
    from core.errors import ServiceUnavailable

    require_role(request, {"student"})
    raise ServiceUnavailable("policy_gate_pending", "Attachment scanning and retention await approval.")


@api_view(["GET"])
def attachment_download(request, attachment_id):
    from core.errors import ServiceUnavailable

    require_role(request, STAFF_ROLES | {"student", "lecturer"})
    raise ServiceUnavailable("policy_gate_pending", "Private downloads await approval.")
