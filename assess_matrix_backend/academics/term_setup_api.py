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

from academics.models import (
    CurriculumModule,
    Program,
    ProgramSemester,
    Term,
    TermCurriculumModule,
    TermProgram,
    TermProgramSemester,
)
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


class TermProgramWrite(StrictSerializer):
    term_id = serializers.CharField()
    program_id = serializers.CharField()


class TermProgramSemesterWrite(StrictSerializer):
    term_program_id = serializers.CharField()
    program_semester_id = serializers.CharField()


class TermCurriculumModuleWrite(StrictSerializer):
    term_program_semester_id = serializers.CharField()
    curriculum_module_id = serializers.CharField()


class TermCurriculumModuleBulkWrite(StrictSerializer):
    term_program_semester_id = serializers.CharField()
    curriculum_module_ids = serializers.ListField(child=serializers.CharField(), min_length=1, max_length=100)

    def validate_curriculum_module_ids(self, value):
        if len(value) != len(set(value)):
            raise serializers.ValidationError("Curriculum module IDs must be unique.")
        return value


class StatusWrite(StrictSerializer):
    is_active = serializers.BooleanField()


class Query(StrictSerializer):
    page = serializers.IntegerField(min_value=1, default=1)
    page_size = serializers.IntegerField(min_value=1, max_value=100, default=20)
    search = serializers.CharField(max_length=200, required=False, allow_blank=True)
    term_id = serializers.CharField(required=False)
    term_program_id = serializers.CharField(required=False)
    term_program_semester_id = serializers.CharField(required=False)


CONFIG = {
    "term-programs": (TermProgram, TermProgramWrite, "TermProgram", "term_id"),
    "term-program-semesters": (TermProgramSemester, TermProgramSemesterWrite, "TermProgramSemester", "term_program_id"),
    "term-curriculum-modules": (TermCurriculumModule, TermCurriculumModuleWrite, "TermCurriculumModule", "term_program_semester_id"),
}


def data(kind, row):
    if kind == "term-programs":
        return {"id": str(row.pk), "term_id": str(row.term_id), "program_id": str(row.program_id), "is_active": row.is_active, "revision": row.revision}
    if kind == "term-program-semesters":
        return {"id": str(row.pk), "term_program_id": str(row.term_program_id), "program_semester_id": str(row.program_semester_id), "program_id": str(row.program_semester.program_id), "semester_number": row.program_semester.semester_number, "is_active": row.is_active, "revision": row.revision}
    return {"id": str(row.pk), "term_program_semester_id": str(row.term_program_semester_id), "curriculum_module_id": str(row.curriculum_module_id), "module_id": str(row.curriculum_module.module_id), "module_code": row.curriculum_module.module.code, "module_name": row.curriculum_module.module.name, "is_active": row.is_active, "revision": row.revision}


def term_for(kind, row):
    if kind == "term-programs":
        return row.term
    if kind == "term-program-semesters":
        return row.term_program.term
    return row.term_program_semester.term_program.term


def term_setup_collection(request, kind):
    if kind not in CONFIG:
        raise NotFound("Term setup catalog not found.")
    model, input_class, _, filter_name = CONFIG[kind]
    if request.method == "GET":
        query = Query(data=request.query_params)
        query.is_valid(raise_exception=True)
        parent_id = query.validated_data.get(filter_name, "").strip()
        if not parent_id:
            raise ValidationError({filter_name: "This query parameter is required."})
        try:
            parent_id = int(parent_id)
        except (TypeError, ValueError):
            raise ValidationError({filter_name: "This query parameter must be a positive integer ID."}) from None
        if parent_id < 1:
            raise ValidationError({filter_name: "This query parameter must be a positive integer ID."})
        rows = model.objects.all()
        if kind == "term-programs":
            rows = rows.filter(term_id=parent_id).select_related("term", "program")
        elif kind == "term-program-semesters":
            rows = rows.filter(term_program_id=parent_id).select_related("term_program__term", "term_program__program", "program_semester__program")
        else:
            rows = rows.filter(term_program_semester_id=parent_id).select_related("term_program_semester__term_program__term", "term_program_semester__program_semester", "curriculum_module__module")
        search = query.validated_data.get("search", "").strip()
        if search:
            if kind == "term-programs":
                rows = rows.filter(Q(program__code__icontains=search) | Q(program__name__icontains=search))
            elif kind == "term-program-semesters":
                rows = rows.filter(Q(term_program__program__code__icontains=search) | Q(term_program__program__name__icontains=search) | Q(program_semester__semester_number__icontains=search))
            else:
                rows = rows.filter(Q(curriculum_module__module__code__icontains=search) | Q(curriculum_module__module__name__icontains=search))
        total = rows.count()
        page = query.validated_data["page"]
        size = query.validated_data["page_size"]
        result = list(rows[(page - 1) * size:page * size])
        def link(number):
            params = request.query_params.copy()
            params["page"] = number
            return request.build_absolute_uri(f"{request.path}?{urlencode(params, doseq=True)}")
        return Response({"data": {"results": [data(kind, row) for row in result], "page": {"number": page, "size": size, "total": total, "next": link(page + 1) if page * size < total else None, "previous": link(page - 1) if page > 1 else None}}})

    serializer = input_class(data=request.data)
    serializer.is_valid(raise_exception=True)
    values = serializer.validated_data
    with transaction.atomic():
        reserved = reserve_idempotency(request, values)
        if isinstance(reserved, Response):
            return reserved
        key, digest = reserved
        try:
            if kind == "term-programs":
                term = Term.objects.select_for_update().get(pk=values["term_id"])
                program = Program.objects.get(pk=values["program_id"])
                if program.is_active is not True:
                    raise Conflict("inactive_parent", "Only active programs can be added to a term.")
                row = TermProgram(term=term, program=program)
            elif kind == "term-program-semesters":
                parent_term_id = TermProgram.objects.values_list("term_id", flat=True).get(pk=values["term_program_id"])
                term = Term.objects.select_for_update().get(pk=parent_term_id)
                parent = TermProgram.objects.select_for_update().select_related("program").get(pk=values["term_program_id"])
                program_semester = ProgramSemester.objects.select_related("program").get(pk=values["program_semester_id"])
                ensure_parent_active(term, parent.is_active, parent.program.is_active, program_semester.is_active, program_semester.program.is_active)
                if parent.program_id != program_semester.program_id:
                    raise ValidationError({"program_semester_id": "The program semester must belong to the selected term program."})
                row = TermProgramSemester(term_program=parent, program_semester=program_semester)
            else:
                parent_term_id = TermProgramSemester.objects.values_list("term_program__term_id", flat=True).get(pk=values["term_program_semester_id"])
                term = Term.objects.select_for_update().get(pk=parent_term_id)
                parent = TermProgramSemester.objects.select_for_update().select_related("term_program__program").get(pk=values["term_program_semester_id"])
                mapping = CurriculumModule.objects.select_related("program_semester", "module").get(pk=values["curriculum_module_id"])
                ensure_parent_active(term, parent.term_program.is_active, parent.is_active, parent.program_semester.is_active, parent.program_semester.program.is_active, mapping.is_active, mapping.module.is_active)
                row = TermCurriculumModule(term_program_semester=parent, curriculum_module=mapping)
        except (Term.DoesNotExist, Program.DoesNotExist, ProgramSemester.DoesNotExist, CurriculumModule.DoesNotExist, TermProgram.DoesNotExist, TermProgramSemester.DoesNotExist, ValueError, TypeError):
            raise NotFound("Term setup parent or catalog record not found.") from None
        ensure_term_editable(term_for(kind, row))
        try:
            row.full_clean()
            row.save()
        except DjangoValidationError as exc:
            if hasattr(exc, "message_dict"):
                raise ValidationError(exc.message_dict) from None
            raise ValidationError({"detail": exc.messages}) from None
        except IntegrityError:
            raise Conflict("term_setup_conflict", "This term setup relationship already exists.") from None
        bump_term_revision(term_for(kind, row))
        kind_code = kind.replace("-", "_")
        AuditEvent.objects.create(actor=request.user, action_code=f"{kind_code}_created", target_type=kind_code, target_id=str(row.pk))
        body = {"data": data(kind, row)}
        replay = record_idempotency(request, key, digest, body, 201)
        return replay or Response(body, status=201)


def ensure_term_editable(term):
    if term.state == "archived":
        raise Conflict("archived_term", "Archived term setup is read-only.")


def ensure_parent_active(term, *states):
    ensure_term_editable(term)
    if not all(states):
        raise Conflict("inactive_parent", "All parent and catalog records must be active.")


def bump_term_revision(term):
    locked_term = Term.objects.select_for_update().get(pk=term.pk)
    locked_term.setup_revision += 1
    locked_term.save(update_fields=["setup_revision", "updated_at"])


def reserve_idempotency(request, payload):
    key = request.headers.get("Idempotency-Key", "").strip()
    if not 16 <= len(key) <= 128:
        raise Conflict("idempotency_key_required", "A 16–128 character Idempotency-Key is required.")
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()
    old = IdempotencyRecord.objects.select_for_update().filter(actor=request.user, endpoint=request.path, key=key).first()
    if old:
        if old.request_hash != digest:
            raise Conflict("idempotency_conflict", "The Idempotency-Key was already used for a different request.")
        return Response(old.response_body, status=old.status_code)
    return key, digest


def record_idempotency(request, key, digest, body, status_code):
    try:
        IdempotencyRecord.objects.create(actor=request.user, endpoint=request.path, key=key, request_hash=digest, response_body=body, status_code=status_code)
    except IntegrityError:
        old = IdempotencyRecord.objects.get(actor=request.user, endpoint=request.path, key=key)
        if old.request_hash != digest:
            raise Conflict("idempotency_conflict", "The Idempotency-Key was already used for a different request.") from None
        return Response(old.response_body, status=old.status_code)
    return None


@api_view(["GET", "POST"])
@permission_classes([CatalogPermission])
def term_programs(request):
    return term_setup_collection(request, "term-programs")


@api_view(["GET", "POST"])
@permission_classes([CatalogPermission])
def term_program_semesters(request):
    return term_setup_collection(request, "term-program-semesters")


@api_view(["GET", "POST"])
@permission_classes([CatalogPermission])
def term_curriculum_modules(request):
    return term_setup_collection(request, "term-curriculum-modules")


@api_view(["POST"])
@permission_classes([CatalogPermission])
def term_curriculum_modules_bulk(request):
    serializer = TermCurriculumModuleBulkWrite(data=request.data)
    serializer.is_valid(raise_exception=True)
    values = serializer.validated_data
    with transaction.atomic():
        reserved = reserve_idempotency(request, values)
        if isinstance(reserved, Response):
            return reserved
        key, digest = reserved
        try:
            parent_term_id = TermProgramSemester.objects.values_list("term_program__term_id", flat=True).get(pk=values["term_program_semester_id"])
            term = Term.objects.select_for_update().get(pk=parent_term_id)
            parent = TermProgramSemester.objects.select_for_update().select_related("term_program__program").get(pk=values["term_program_semester_id"])
            ensure_term_editable(term)
            if not parent.is_active or not parent.term_program.is_active or not parent.program_semester.is_active or not parent.program_semester.program.is_active:
                raise Conflict("inactive_parent", "Term program and semester must be active.")
            mappings = list(CurriculumModule.objects.filter(pk__in=values["curriculum_module_ids"]).select_related("program_semester", "module"))
        except (TermProgramSemester.DoesNotExist, ValueError, TypeError):
            raise NotFound("Term program semester not found.") from None
        by_id = {str(row.pk): row for row in mappings}
        missing = set(values["curriculum_module_ids"]) - set(by_id)
        if missing:
            raise NotFound("One or more curriculum modules were not found.")
        for mapping in mappings:
            if not mapping.is_active or not mapping.module.is_active or not mapping.program_semester.is_active or not mapping.program_semester.program.is_active or mapping.program_semester_id != parent.program_semester_id:
                raise ValidationError({"curriculum_module_ids": "Every module must be active and belong to the selected program semester."})
        existing = set(TermCurriculumModule.objects.filter(term_program_semester=parent, curriculum_module_id__in=values["curriculum_module_ids"]).values_list("curriculum_module_id", flat=True))
        pending = [TermCurriculumModule(term_program_semester=parent, curriculum_module=by_id[item]) for item in values["curriculum_module_ids"] if item not in {str(value) for value in existing}]
        created_mapping_ids = [row.curriculum_module_id for row in pending]
        try:
            TermCurriculumModule.objects.bulk_create(pending)
        except IntegrityError:
            raise Conflict("term_setup_conflict", "Term curriculum setup changed during this request; retry with a new Idempotency-Key.") from None
        created_rows = list(TermCurriculumModule.objects.filter(term_program_semester=parent, curriculum_module_id__in=created_mapping_ids).select_related("curriculum_module__module"))
        if created_rows:
            bump_term_revision(parent.term_program.term)
        body = {"data": {"created": [data("term-curriculum-modules", row) for row in created_rows], "skipped_existing": [str(value) for value in sorted(existing, key=str)]}}
        for row in created_rows:
            AuditEvent.objects.create(actor=request.user, action_code="term_curriculum_module_created", target_type="term_curriculum_module", target_id=str(row.pk))
        replay = record_idempotency(request, key, digest, body, 201)
        return replay or Response(body, status=201)


@api_view(["PATCH"])
@permission_classes([CatalogPermission])
def term_setup_detail(request, kind, resource_id):
    if kind not in CONFIG:
        raise NotFound("Term setup catalog not found.")
    model = CONFIG[kind][0]
    qs = model.objects.all()
    if kind == "term-programs":
        qs = qs.select_related("term")
    elif kind == "term-program-semesters":
        qs = qs.select_related("term_program__term")
    else:
        qs = qs.select_related("term_program_semester__term_program__term")
    try:
        row = qs.get(pk=resource_id)
    except (model.DoesNotExist, ValueError, TypeError):
        raise NotFound("Term setup record not found.") from None
    raw = request.headers.get("If-Match", "").strip()
    if not raw.startswith('"') or not raw.endswith('"') or not raw[1:-1].isdigit() or int(raw[1:-1]) < 1:
        raise Conflict("if_match_required", "A quoted numeric If-Match revision is required.")
    if int(raw[1:-1]) != row.revision:
        raise Conflict("revision_conflict", "The resource changed after it was read.")
    serializer = StatusWrite(data=request.data)
    serializer.is_valid(raise_exception=True)
    with transaction.atomic():
        term = Term.objects.select_for_update().get(pk=term_for(kind, row).pk)
        locked = model.objects.select_for_update().get(pk=row.pk)
        if int(raw[1:-1]) != locked.revision:
            raise Conflict("revision_conflict", "The resource changed after it was read.")
        ensure_term_editable(term)
        if serializer.validated_data["is_active"]:
            if kind == "term-programs" and not locked.program.is_active:
                raise Conflict("inactive_parent", "Activate the global Program before its term link.")
            if kind == "term-program-semesters" and (
                not locked.term_program.is_active or not locked.term_program.program.is_active
                or not locked.program_semester.is_active or not locked.program_semester.program.is_active
            ):
                raise Conflict("inactive_parent", "Activate the term program and global program semester before this link.")
            if kind == "term-curriculum-modules" and (
                not locked.term_program_semester.is_active
                or not locked.term_program_semester.term_program.is_active
                or not locked.term_program_semester.program_semester.is_active
                or not locked.curriculum_module.is_active
                or not locked.curriculum_module.module.is_active
            ):
                raise Conflict("inactive_parent", "Activate the parent term setup and global curriculum records before this term curriculum module.")
        changed = locked.is_active != serializer.validated_data["is_active"]
        locked.is_active = serializer.validated_data["is_active"]
        locked.revision += 1
        try:
            locked.full_clean()
            locked.save(update_fields=["is_active", "revision", "updated_at"])
        except DjangoValidationError as exc:
            if hasattr(exc, "message_dict"):
                raise ValidationError(exc.message_dict) from None
            raise ValidationError({"detail": exc.messages}) from None
        if changed:
            bump_term_revision(term)
        kind_code = kind.replace("-", "_")
        AuditEvent.objects.create(actor=request.user, action_code=f"{kind_code}_status_changed", target_type=kind_code, target_id=str(locked.pk))
        return Response({"data": data(kind, locked)})
