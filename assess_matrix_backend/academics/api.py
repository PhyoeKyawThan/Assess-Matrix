import hashlib
import json
from urllib.parse import urlencode

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response

from academics.models import AcademicYear, CurriculumModule, Module, Program, ProgramSemester, Term
from academics.permissions import CatalogPermission
from accounts.models import IdempotencyRecord
from audit.models import AuditEvent
from core.errors import Conflict


class StrictSerializer(serializers.Serializer):
    def to_internal_value(self, data):
        unknown = set(data) - set(self.fields)
        if unknown:
            raise ValidationError({key: "Unknown field." for key in sorted(unknown)})
        return super().to_internal_value(data)


class AcademicYearWrite(StrictSerializer):
    label = serializers.CharField(max_length=32)
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    state = serializers.ChoiceField(choices=("draft", "active", "archived"), required=False)


class TermWrite(StrictSerializer):
    academic_year_id = serializers.CharField()
    term_number = serializers.ChoiceField(choices=(1, 2))
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    state = serializers.ChoiceField(choices=("draft", "active", "archived"), required=False)


class ProgramWrite(StrictSerializer):
    code = serializers.CharField(max_length=32)
    name = serializers.CharField(max_length=120)
    is_active = serializers.BooleanField(required=False)

    def validate_code(self, value):
        return value.strip().upper()


class ProgramSemesterWrite(StrictSerializer):
    program_id = serializers.CharField()
    semester_number = serializers.IntegerField(min_value=1, max_value=65535)
    is_active = serializers.BooleanField(required=False)


class ProgramSemesterBulkWrite(StrictSerializer):
    program_id = serializers.CharField()
    semester_numbers = serializers.ListField(
        child=serializers.IntegerField(min_value=1, max_value=65535),
        min_length=1,
        max_length=20,
    )

    def validate_semester_numbers(self, value):
        if len(value) != len(set(value)):
            raise serializers.ValidationError("Semester numbers must be unique.")
        return sorted(value)


class ModuleWrite(StrictSerializer):
    code = serializers.CharField(max_length=64)
    name = serializers.CharField(max_length=200)
    semester_number = serializers.IntegerField(min_value=1)
    is_active = serializers.BooleanField(required=False)

    def validate_code(self, value):
        return value.strip().upper()


class CurriculumModuleWrite(StrictSerializer):
    module_id = serializers.CharField()
    program_semester_id = serializers.CharField()
    is_active = serializers.BooleanField(required=False)


class ListQuery(StrictSerializer):
    page = serializers.IntegerField(min_value=1, default=1)
    page_size = serializers.IntegerField(min_value=1, max_value=100, default=20)
    search = serializers.CharField(max_length=200, required=False, allow_blank=True)
    academic_year_id = serializers.CharField(required=False)


CONFIG = {
    "academic-years": (AcademicYear, AcademicYearWrite, "AcademicYear", ("label",)),
    "terms": (Term, TermWrite, "Term", ("academic_year__label",)),
    "programs": (Program, ProgramWrite, "Program", ("code", "name")),
    "program-semesters": (ProgramSemester, ProgramSemesterWrite, "ProgramSemester", ("program__code", "program__name")),
    "modules": (Module, ModuleWrite, "Module", ("code", "name")),
    "curriculum-modules": (CurriculumModule, CurriculumModuleWrite, "CurriculumModule", ("module__code", "module__name", "program_semester__program__code")),
}


def catalog_data(kind, obj):
    if kind == "academic-years":
        return {"id": str(obj.pk), "label": obj.label, "start_date": obj.start_date.isoformat(), "end_date": obj.end_date.isoformat(), "state": obj.state, "revision": obj.revision}
    if kind == "terms":
        return {"id": str(obj.pk), "academic_year_id": str(obj.academic_year_id), "term_number": obj.term_number, "start_date": obj.start_date.isoformat(), "end_date": obj.end_date.isoformat(), "setup_revision": obj.setup_revision, "state": obj.state}
    if kind == "programs":
        return {"id": str(obj.pk), "code": obj.code, "name": obj.name, "is_active": obj.is_active, "revision": obj.revision}
    if kind == "program-semesters":
        return {"id": str(obj.pk), "program_id": str(obj.program_id), "semester_number": obj.semester_number, "is_active": obj.is_active, "revision": obj.revision}
    if kind == "modules":
        return {"id": str(obj.pk), "code": obj.code, "name": obj.name, "semester_number": obj.semester_number, "is_active": obj.is_active, "revision": obj.revision}
    return {"id": str(obj.pk), "module_id": str(obj.module_id), "program_semester_id": str(obj.program_semester_id), "is_active": obj.is_active, "revision": obj.revision}


def _model_validation(obj):
    try:
        obj.full_clean()
    except DjangoValidationError as exc:
        if hasattr(exc, "message_dict"):
            raise ValidationError(exc.message_dict) from None
        raise ValidationError({"detail": exc.messages}) from None


def _create_object(kind, values):
    model = CONFIG[kind][0]
    if kind == "terms":
        try:
            values["academic_year"] = AcademicYear.objects.get(pk=values.pop("academic_year_id"))
        except (AcademicYear.DoesNotExist, ValueError, TypeError):
            raise NotFound("Academic year not found.") from None
    elif kind == "program-semesters":
        try:
            values["program"] = Program.objects.get(pk=values.pop("program_id"))
        except (Program.DoesNotExist, ValueError, TypeError):
            raise NotFound("Program not found.") from None
    elif kind == "curriculum-modules":
        try:
            values["module"] = Module.objects.get(pk=values.pop("module_id"))
            values["program_semester"] = ProgramSemester.objects.get(pk=values.pop("program_semester_id"))
        except (Module.DoesNotExist, ProgramSemester.DoesNotExist, ValueError, TypeError):
            raise NotFound("Module or program semester not found.") from None
    obj = model(**values)
    if kind == "terms":
        # Parent lock serializes term creation and updates for overlap checking.
        AcademicYear.objects.select_for_update().get(pk=obj.academic_year_id)
    _model_validation(obj)
    obj.save()
    return obj


def _apply_patch(kind, obj, values):
    if kind == "terms" and "academic_year_id" in values:
        try:
            values["academic_year"] = AcademicYear.objects.select_for_update().get(pk=values.pop("academic_year_id"))
        except (AcademicYear.DoesNotExist, ValueError, TypeError):
            raise NotFound("Academic year not found.") from None
    elif kind == "program-semesters" and "program_id" in values:
        try:
            values["program"] = Program.objects.get(pk=values.pop("program_id"))
        except (Program.DoesNotExist, ValueError, TypeError):
            raise NotFound("Program not found.") from None
    elif kind == "curriculum-modules":
        if "module_id" in values:
            try:
                values["module"] = Module.objects.get(pk=values.pop("module_id"))
            except (Module.DoesNotExist, ValueError, TypeError):
                raise NotFound("Module not found.") from None
        if "program_semester_id" in values:
            try:
                values["program_semester"] = ProgramSemester.objects.get(pk=values.pop("program_semester_id"))
            except (ProgramSemester.DoesNotExist, ValueError, TypeError):
                raise NotFound("Program semester not found.") from None
    for key, value in values.items():
        setattr(obj, key, value)
    if kind == "terms":
        obj.setup_revision += 1
    else:
        obj.revision += 1
    if kind == "modules" and "semester_number" in values:
        if obj.curriculum_mappings.filter(is_active=True).exclude(
            program_semester__semester_number=obj.semester_number
        ).exists():
            raise Conflict("catalog_in_use", "Deactivate active curriculum mappings before changing the module semester.")
    _model_validation(obj)
    obj.save()
    return obj


def _replay_or_reserve(request, endpoint, payload):
    key = request.headers.get("Idempotency-Key", "").strip()
    if not 16 <= len(key) <= 128:
        raise Conflict("idempotency_key_required", "A 16–128 character Idempotency-Key is required.")
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()
    record = IdempotencyRecord.objects.select_for_update().filter(actor=request.user, endpoint=endpoint, key=key).first()
    if record:
        if record.request_hash != digest:
            raise Conflict("idempotency_conflict", "The Idempotency-Key was already used for a different request.")
        return Response(record.response_body, status=record.status_code)
    return key, digest


def _record_idempotency(request, endpoint, key, digest, body, status_code):
    try:
        with transaction.atomic():
            IdempotencyRecord.objects.create(actor=request.user, endpoint=endpoint, key=key, request_hash=digest, status_code=status_code, response_body=body)
    except IntegrityError:
        record = IdempotencyRecord.objects.get(actor=request.user, endpoint=endpoint, key=key)
        if record.request_hash != digest:
            raise Conflict("idempotency_conflict", "The Idempotency-Key was already used for a different request.") from None
        return Response(record.response_body, status=record.status_code)
    return None


def _paginate(request, kind, queryset, query):
    model, _, schema_name, search_fields = CONFIG[kind]
    if kind == "terms" and query.validated_data.get("academic_year_id"):
        queryset = queryset.filter(academic_year_id=query.validated_data["academic_year_id"])
    search = query.validated_data.get("search", "").strip()
    if search:
        expression = Q()
        for field in search_fields:
            expression |= Q(**{f"{field}__icontains": search})
        queryset = queryset.filter(expression)
    page, size = query.validated_data["page"], query.validated_data["page_size"]
    total = queryset.count()
    rows = list(queryset[(page - 1) * size:page * size])
    def link(number):
        params = request.query_params.copy()
        params["page"] = number
        return request.build_absolute_uri(f"{request.path}?{urlencode(params, doseq=True)}")
    data = {"results": [catalog_data(kind, row) for row in rows], "page": {"number": page, "size": size, "total": total, "next": link(page + 1) if page * size < total else None, "previous": link(page - 1) if page > 1 else None}}
    return Response({"data": data})


@api_view(["GET", "POST"])
@permission_classes([CatalogPermission])
def catalog_collection(request, kind):
    if kind not in CONFIG:
        raise NotFound("Catalog not found.")
    model, input_class, _, _ = CONFIG[kind]
    if request.method == "GET":
        if kind != "terms" and "academic_year_id" in request.query_params:
            raise ValidationError({"academic_year_id": "This filter is only available for terms."})
        query = ListQuery(data=request.query_params)
        query.is_valid(raise_exception=True)
        return _paginate(request, kind, model.objects.all(), query)
    serializer = input_class(data=request.data)
    serializer.is_valid(raise_exception=True)
    values = dict(serializer.validated_data)
    with transaction.atomic():
        reserved = _replay_or_reserve(request, request.path, values)
        if isinstance(reserved, Response):
            return reserved
        key, digest = reserved
        try:
            obj = _create_object(kind, dict(values))
        except IntegrityError:
            raise Conflict("catalog_conflict", "A catalog row with the same unique key already exists.") from None
        body = {"data": catalog_data(kind, obj)}
        AuditEvent.objects.create(actor=request.user, action_code=f"{kind.replace('-', '_')}_created", target_type=kind.replace("-", "_"), target_id=str(obj.pk))
        replay = _record_idempotency(request, request.path, key, digest, body, 201)
        return replay or Response(body, status=201)


@api_view(["POST"])
@permission_classes([CatalogPermission])
def bulk_program_semesters(request):
    serializer = ProgramSemesterBulkWrite(data=request.data)
    serializer.is_valid(raise_exception=True)
    values = serializer.validated_data
    payload = {"program_id": values["program_id"], "semester_numbers": values["semester_numbers"]}
    with transaction.atomic():
        reserved = _replay_or_reserve(request, request.path, payload)
        if isinstance(reserved, Response):
            return reserved
        key, digest = reserved
        try:
            program = Program.objects.select_for_update().get(pk=values["program_id"])
        except (Program.DoesNotExist, ValueError, TypeError):
            raise NotFound("Program not found.") from None
        existing = set(ProgramSemester.objects.filter(
            program=program,
            semester_number__in=values["semester_numbers"],
        ).values_list("semester_number", flat=True))
        to_create = [
            ProgramSemester(program=program, semester_number=number, is_active=True)
            for number in values["semester_numbers"] if number not in existing
        ]
        try:
            created = ProgramSemester.objects.bulk_create(to_create)
        except IntegrityError:
            raise Conflict("catalog_conflict", "Program semester rows changed during bulk creation. Retry with a new Idempotency-Key.") from None
        body = {
            "data": {
                "created": [catalog_data("program-semesters", row) for row in created],
                "skipped_existing": sorted(existing),
            }
        }
        for row in created:
            AuditEvent.objects.create(actor=request.user, action_code="program_semester_created", target_type="program_semesters", target_id=str(row.pk))
        replay = _record_idempotency(request, request.path, key, digest, body, 201)
        return replay or Response(body, status=201)


@api_view(["GET", "PATCH"])
@permission_classes([CatalogPermission])
def catalog_detail(request, kind, resource_id=None, term_id=None):
    resource_id = term_id if term_id is not None else resource_id
    if kind not in CONFIG:
        raise NotFound("Catalog not found.")
    model, input_class, _, _ = CONFIG[kind]
    queryset = model.objects.all()
    if kind == "terms":
        queryset = queryset.select_related("academic_year")
    try:
        obj = queryset.get(pk=resource_id)
    except (model.DoesNotExist, ValueError, TypeError):
        raise NotFound("Catalog record not found.") from None
    if request.method == "GET":
        return Response({"data": catalog_data(kind, obj)})
    revision_field = "setup_revision" if kind == "terms" else "revision"
    raw = request.headers.get("If-Match", "").strip()
    if not raw.startswith('"') or not raw.endswith('"') or not raw[1:-1].isdigit() or int(raw[1:-1]) < 1:
        raise Conflict("if_match_required", "A quoted numeric If-Match revision is required.")
    if int(raw[1:-1]) != getattr(obj, revision_field):
        raise Conflict("revision_conflict", "The resource changed after it was read.")
    serializer = input_class(data=request.data, partial=True)
    serializer.is_valid(raise_exception=True)
    if not serializer.validated_data:
        raise ValidationError({"detail": "Provide at least one field to update."})
    with transaction.atomic():
        locked = model.objects.select_for_update().get(pk=obj.pk)
        if int(raw[1:-1]) != getattr(locked, revision_field):
            raise Conflict("revision_conflict", "The resource changed after it was read.")
        updated = _apply_patch(kind, locked, dict(serializer.validated_data))
        AuditEvent.objects.create(actor=request.user, action_code=f"{kind.replace('-', '_')}_updated", target_type=kind.replace("-", "_"), target_id=str(updated.pk))
        return Response({"data": catalog_data(kind, updated)})
