from typing import Any
from uuid import UUID

from django.db import transaction
from django.db.models import Q, QuerySet
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, serializers
from rest_framework.request import Request
from rest_framework.response import Response

from accounts.models import User
from assessments.models import AssessmentItem, AssessmentPlan
from assessments.serializers import EmptyActionSerializer
from common.api import StrictRequestSerializer
from results.models import ResultSheet
from submissions.models import Submission
from submissions.services import visible_items
from submissions.views import SubmissionScope
from teaching.models import ModuleOffering

from .inbox import register_device
from .models import Device, Notification, Preferences

ROLES = tuple(User.Role)


class NotificationSerializer(serializers.ModelSerializer[Notification]):
    read = serializers.SerializerMethodField()

    class Meta:
        model = Notification
        fields = ("id", "title", "body", "created_at", "read")

    def get_read(self, instance: Notification) -> bool:
        return instance.read_at is not None


class PreferencePatch(StrictRequestSerializer):
    push = serializers.BooleanField(required=False)
    email = serializers.BooleanField(required=False)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if not attrs or any(type(self.initial_data[key]) is not bool for key in attrs):
            raise serializers.ValidationError("Provide at least one boolean preference.")
        return attrs


class DeviceInput(StrictRequestSerializer):
    token = serializers.RegexField(r"^[^\s]+$", max_length=512, trim_whitespace=False)
    platform = serializers.ChoiceField(choices=("ANDROID",))


class InboxScope(SubmissionScope[Notification]):
    read_roles = write_roles = ROLES
    serializer_class = NotificationSerializer

    def get_queryset(self) -> QuerySet[Notification]:
        return Notification.objects.filter(user=self.actor).order_by("-created_at", "pk")


class InboxList(InboxScope, generics.ListAPIView[Notification]):
    pass


class ReadOne(InboxScope):
    def post(self, request: Request, id: UUID) -> Response:
        notice = self.get_object()
        EmptyActionSerializer(data=request.data).is_valid(raise_exception=True)
        self.get_queryset().filter(pk=notice.pk, read_at__isnull=True).update(
            read_at=timezone.now()
        )
        return Response(status=204)


class ReadAll(InboxScope):
    def post(self, request: Request) -> Response:
        EmptyActionSerializer(data=request.data).is_valid(raise_exception=True)
        self.get_queryset().filter(read_at__isnull=True).update(read_at=timezone.now())
        return Response(status=204)


class NotificationPreferences(SubmissionScope[Preferences]):
    read_roles = write_roles = ROLES

    def get(self, request: Request) -> Response:
        preferences = Preferences.objects.filter(user=self.actor).first()
        return Response(
            {
                "email": bool(preferences and preferences.email),
                "push": bool(preferences and preferences.push),
            }
        )

    @transaction.atomic
    def patch(self, request: Request) -> Response:
        serializer = PreferencePatch(data=request.data)
        serializer.is_valid(raise_exception=True)
        preferences, _ = Preferences.objects.select_for_update().get_or_create(user=self.actor)
        for field, value in serializer.validated_data.items():
            setattr(preferences, field, value)
        preferences.save(update_fields=list(serializer.validated_data))
        return Response({"email": preferences.email, "push": preferences.push})


class RegisterDevice(SubmissionScope[Device]):
    write_roles = ROLES
    throttle_scope = "register-device"

    def post(self, request: Request) -> Response:
        body = DeviceInput(data=request.data)
        body.is_valid(raise_exception=True)
        device, created = register_device(self.actor, body.validated_data["token"])
        return Response(
            {"id": str(device.pk), "status": "REGISTERED"}, status=201 if created else 200
        )


class RemoveDevice(SubmissionScope[Device]):
    write_roles = ROLES

    def delete(self, request: Request, id: UUID) -> Response:
        get_object_or_404(Device, pk=id, user=self.actor).delete()
        return Response(status=204)


def pending_actions(actor: User) -> int:
    if actor.role == User.Role.ADMIN:
        return ModuleOffering.objects.filter(teaching_assignment__isnull=True).count()
    if actor.role == User.Role.LECTURER:
        return ResultSheet.objects.filter(
            module_offering__teaching_assignment__lecturer=actor,
            status__in=(ResultSheet.State.DRAFT, ResultSheet.State.RETURNED),
        ).count()
    if actor.role == User.Role.STUDENT_AFFAIRS:
        return ResultSheet.objects.filter(
            status__in=(ResultSheet.State.SUBMITTED, ResultSheet.State.VERIFIED)
        ).count()
    now = timezone.now()
    submitted = Submission.objects.filter(module_enrollment__semester_enrollment__student=actor)
    return (
        visible_items(actor)
        .filter(
            category__assessment_plan__state=AssessmentPlan.State.PUBLISHED,
            starts_at__lte=now,
            closed_at__isnull=True,
            completed_at__isnull=True,
        )
        .exclude(delivery_mode=AssessmentItem.Mode.IN_PERSON)
        .exclude(pk__in=submitted.values("assessment_item_id"))
        .filter(
            Q(ends_at__gt=now)
            | Q(
                extensions__module_enrollment__semester_enrollment__student=actor,
                extensions__ends_at__gt=now,
            )
        )
        .distinct()
        .count()
    )


class Dashboard(InboxScope):
    def get(self, request: Request) -> Response:
        return Response(
            {
                "role": self.actor.role,
                "unread_notifications": self.get_queryset().filter(read_at__isnull=True).count(),
                "pending_actions": pending_actions(self.actor),
            }
        )
