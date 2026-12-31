import hashlib
import json

from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import BasePermission
from rest_framework.response import Response

from academics.models import (
    ModuleEnrollment,
    ModuleOffering,
    Program,
    ProgramSemester,
    TeachingAssignment,
    Term,
    TermCurriculumModule,
    TermPlacement,
    TermProgram,
    TermProgramSemester,
)
from accounts.models import IdempotencyRecord, LecturerProfile, StudentProfile
from accounts.permissions import PasswordChangeRequired
from audit.models import AuditEvent
from core.errors import Conflict
from results.evidence import require_open


class Strict(serializers.Serializer):
    def to_internal_value(self, data):
        extra = set(data) - set(self.fields)
        if extra:
            raise ValidationError({key: "Unknown field." for key in sorted(extra)})
        return super().to_internal_value(data)


class PlacementWrite(Strict):
    student_id = serializers.CharField()
    term_id = serializers.CharField()
    program_id = serializers.CharField()
    semester_number = serializers.IntegerField(min_value=1)
    roll_number = serializers.CharField(max_length=64, allow_blank=False, trim_whitespace=True)
    section_code = serializers.CharField(max_length=32, required=False, allow_blank=True, default="")


class AssignmentWrite(Strict):
    lecturer_id = serializers.CharField()
    responsibility_code = serializers.ChoiceField(choices=("responsible",))


class ReasonWrite(Strict):
    reason = serializers.CharField(min_length=1, max_length=1000, trim_whitespace=True)


class PlacementQuery(Strict):
    page = serializers.IntegerField(min_value=1, default=1)
    page_size = serializers.IntegerField(min_value=1, max_value=100, default=20)
    search = serializers.CharField(max_length=200, required=False, allow_blank=True)
    term_id = serializers.CharField()
    program_id = serializers.CharField(required=False)
    semester_number = serializers.IntegerField(min_value=1, required=False)
    section_code = serializers.CharField(max_length=32, required=False, allow_blank=True)


class OfferQuery(Strict):
    page = serializers.IntegerField(min_value=1, default=1)
    page_size = serializers.IntegerField(min_value=1, max_value=100, default=20)
    search = serializers.CharField(max_length=200, required=False, allow_blank=True)
    term_id = serializers.CharField(required=False)
    program_id = serializers.CharField(required=False)
    semester_number = serializers.IntegerField(min_value=1, required=False)
    section_code = serializers.CharField(max_length=32, required=False, allow_blank=True)


class PageQuery(Strict):
    page = serializers.IntegerField(min_value=1, default=1)
    page_size = serializers.IntegerField(min_value=1, max_value=100, default=20)
    search = serializers.CharField(max_length=200, required=False, allow_blank=True)


def placement_data(p):
    return {"id": str(p.pk), "student_id": str(p.student_id), "term_id": str(p.term_id), "program_id": str(p.program_id), "semester_number": p.semester_number, "roll_number": p.roll_number, "section_code": p.section_code, "state": p.state, "revision": p.revision}


def offering_data(o):
    mapping = o.curriculum_module
    return {"id": str(o.pk), "term_id": str(o.term_id), "curriculum_module_id": str(mapping.pk), "module_code": mapping.module.code, "module_name": mapping.module.name, "program_id": str(mapping.program_semester.program_id), "semester_number": mapping.program_semester.semester_number, "section_code": o.section_code, "state": o.state}


def enrollment_data(e):
    return {"id": str(e.pk), "module_offering_id": str(e.module_offering_id), "term_placement_id": str(e.term_placement_id), "membership_state": e.membership_state}


def assignment_data(a):
    return {"id": str(a.pk), "module_offering_id": str(a.module_offering_id), "lecturer_id": str(a.lecturer_id), "responsibility_code": a.responsibility_code, "assigned_at": a.assigned_at.isoformat(), "ended_at": a.ended_at.isoformat() if a.ended_at else None}


def paged(request, rows, serialize, query):
    data = query.validated_data
    total = rows.count()
    page, size = data["page"], data["page_size"]
    result = [serialize(row) for row in rows[(page - 1) * size:page * size]]
    def link(n):
        params = request.query_params.copy()
        params["page"] = n
        return request.build_absolute_uri(f"{request.path}?{params.urlencode()}")
    return Response({"data": {"results": result, "page": {"number": page, "size": size, "total": total, "next": link(page+1) if page*size < total else None, "previous": link(page-1) if page > 1 else None}}})


def idem(request, payload):
    key = request.headers.get("Idempotency-Key", "").strip()
    if not 16 <= len(key) <= 128:
        raise Conflict("idempotency_key_required", "A 16–128 character Idempotency-Key is required.")
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    old = IdempotencyRecord.objects.select_for_update().filter(actor=request.user, endpoint=request.path, key=key).first()
    if old:
        if old.request_hash != digest:
            raise Conflict("idempotency_conflict", "The Idempotency-Key was already used for a different request.")
        return Response(old.response_body, status=old.status_code)
    return key, digest


def record_idem(request, key, digest, body, status_code):
    IdempotencyRecord.objects.create(actor=request.user, endpoint=request.path, key=key, request_hash=digest, response_body=body, status_code=status_code)


class Phase06RolePermission(BasePermission):
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        if getattr(request.user, "password_change_required", False):
            raise PasswordChangeRequired()
        role = getattr(request.user, "active_role", None)
        path = request.path
        if path.endswith("/me/offerings"):
            allowed = {"lecturer"}
        elif path.endswith(("/students", "/lecturers")):
            allowed = {"administrator", "student_affairs"}
        elif path.endswith("/corrections") or path.endswith("/teaching-assignments") or path.endswith("/end"):
            allowed = {"administrator"}
        elif request.method == "POST" and (path.endswith("/term-placements") or path.endswith("/assignments")):
            allowed = {"administrator"}
        elif path.endswith("/term-placements") or "/term-placements/" in path:
            allowed = {"administrator", "student_affairs"}
        else:
            allowed = {"administrator", "student_affairs", "lecturer"}
        return role in allowed and (role != "lecturer" or hasattr(request.user, "lecturer_profile"))


@api_view(["GET", "POST"])
@permission_classes([Phase06RolePermission])
def term_placements(request):
    if request.method == "POST":
        s = PlacementWrite(data=request.data)
        s.is_valid(raise_exception=True)
        v = s.validated_data
        with transaction.atomic():
            replay = idem(request, v)
            if isinstance(replay, Response):
                return replay
            key, digest = replay
            try:
                student = StudentProfile.objects.select_for_update().get(pk=v["student_id"], profile_state="active")
                term = Term.objects.select_for_update().get(pk=v["term_id"])
                program = Program.objects.get(pk=v["program_id"], is_active=True)
                semester = ProgramSemester.objects.get(program=program, semester_number=v["semester_number"], is_active=True)
            except (StudentProfile.DoesNotExist, Term.DoesNotExist, Program.DoesNotExist, ProgramSemester.DoesNotExist, ValueError, TypeError):
                raise NotFound("Student, term, active program or configured program semester not found.") from None
            if term.state == "archived":
                raise Conflict("archived_term", "Archived terms do not accept placement changes.")
            if not TermProgram.objects.filter(term=term, program=program, is_active=True).exists():
                raise ValidationError({"program_id": "The program is not active in this term's setup."})
            term_semester = TermProgramSemester.objects.filter(term_program__term=term, term_program__program=program, term_program__is_active=True, is_active=True, program_semester=semester).first()
            if not term_semester:
                raise ValidationError({"semester_number": "The program semester is not active in this term's setup."})
            section = v.get("section_code", "").strip().upper()
            try:
                placement = TermPlacement.objects.create(student=student, term=term, program=program, semester_number=semester.semester_number, roll_number=v["roll_number"].strip(), section_code=section)
                for term_module in TermCurriculumModule.objects.filter(term_program_semester=term_semester, is_active=True, curriculum_module__is_active=True, curriculum_module__module__is_active=True).select_related("curriculum_module__module"):
                    mapping = term_module.curriculum_module
                    offering, _ = ModuleOffering.objects.get_or_create(term=term, curriculum_module=mapping, section_code=section)
                    require_open(offering.pk)
                    ModuleEnrollment.objects.get_or_create(module_offering=offering, term_placement=placement)
            except IntegrityError:
                raise Conflict("placement_conflict", "The student already has a placement in this term or a cohort row conflicts.") from None
            term.setup_revision += 1
            term.save(update_fields=["setup_revision", "updated_at"])
            body = {"data": placement_data(placement)}
            AuditEvent.objects.create(actor=request.user, action_code="term_placement_created", target_type="term_placement", target_id=str(placement.pk))
            record_idem(request, key, digest, body, 201)
            return Response(body, status=201)
    q = PlacementQuery(data=request.query_params)
    q.is_valid(raise_exception=True)
    rows = TermPlacement.objects.filter(term_id=q.validated_data["term_id"]).select_related("student", "student__user", "program").order_by("roll_number", "id")
    for name in ("program_id", "semester_number", "section_code"):
        if name in q.validated_data:
            rows = rows.filter(**{name: q.validated_data[name]})
    search=q.validated_data.get("search", "").strip()
    if search:
        rows=rows.filter(Q(roll_number__icontains=search)|Q(student__user__email__icontains=search)|Q(student__user__display_name__icontains=search))
    return paged(request, rows, placement_data, q)


@api_view(["GET"])
@permission_classes([Phase06RolePermission])
def term_placement_detail(request, placement_id):
    try:
        obj=TermPlacement.objects.get(pk=placement_id)
    except (TermPlacement.DoesNotExist, ValueError, TypeError):
        raise NotFound("Term placement not found.") from None
    return Response({"data": placement_data(obj)})


@api_view(["POST"])
@permission_classes([Phase06RolePermission])
def placement_correction(request, placement_id):
    raise Conflict("policy_gate", "Term placement correction is disabled until U06 correction authority and history policy is approved.")


@api_view(["GET"])
@permission_classes([Phase06RolePermission])
def module_offerings(request):
    q=OfferQuery(data=request.query_params)
    q.is_valid(raise_exception=True)
    v=q.validated_data
    rows=ModuleOffering.objects.filter(state="active").select_related("term", "curriculum_module__module", "curriculum_module__program_semester__program").order_by("term_id", "curriculum_module__module__code", "section_code", "id")
    for name, path in (("term_id","term_id"),("program_id","curriculum_module__program_semester__program_id"),("semester_number","curriculum_module__program_semester__semester_number"),("section_code","section_code")):
        if name in v:
            rows=rows.filter(**{path:v[name]})
    role=getattr(request.user,"active_role",None)
    if role=="lecturer":
        rows=rows.filter(teaching_assignments__lecturer=request.user.lecturer_profile,teaching_assignments__ended_at__isnull=True)
    search=v.get("search","").strip()
    if search:
        rows=rows.filter(Q(curriculum_module__module__code__icontains=search)|Q(curriculum_module__module__name__icontains=search))
    return paged(request, rows.distinct(), offering_data, q)


@api_view(["GET"])
@permission_classes([Phase06RolePermission])
def offering_roster(request, offering_id):
    try:
        offering=ModuleOffering.objects.get(pk=offering_id, state="active")
    except (ModuleOffering.DoesNotExist, ValueError, TypeError):
        raise NotFound("Module offering not found.") from None
    if getattr(request.user,"active_role",None)=="lecturer":
        cohort = ModuleOffering.objects.filter(term_id=offering.term_id, curriculum_module__program_semester_id=offering.curriculum_module.program_semester_id, curriculum_module__module_id=offering.curriculum_module.module_id)
        if not cohort.filter(teaching_assignments__lecturer=request.user.lecturer_profile, teaching_assignments__ended_at__isnull=True).exists():
            raise NotFound("Module offering not found.")
    q=PageQuery(data=request.query_params)
    q.is_valid(raise_exception=True)
    rows=ModuleEnrollment.objects.filter(module_offering=offering,membership_state="active",term_placement__state="active").select_related("module_offering","term_placement").order_by("term_placement__roll_number","id")
    search=q.validated_data.get("search","").strip()
    if search:
        rows=rows.filter(Q(term_placement__roll_number__icontains=search)|Q(term_placement__student__user__email__icontains=search))
    return paged(request,rows,enrollment_data,q)


@api_view(["GET","POST"])
@permission_classes([Phase06RolePermission])
def assignments(request, offering_id):
    if request.method=="POST":
        s=AssignmentWrite(data=request.data)
        s.is_valid(raise_exception=True)
        v=s.validated_data
        with transaction.atomic():
            replay=idem(request,v)
            if isinstance(replay,Response):
                return replay
            key,digest=replay
            try:
                offering=ModuleOffering.objects.select_for_update().get(pk=offering_id,state="active")
                lecturer=LecturerProfile.objects.get(pk=v["lecturer_id"],profile_state="active")
            except (ModuleOffering.DoesNotExist,LecturerProfile.DoesNotExist,ValueError,TypeError):
                raise NotFound("Offering or active lecturer not found.") from None
            if offering.teaching_assignments.filter(lecturer=lecturer, ended_at__isnull=True).exists():
                raise Conflict("duplicate_assignment","This lecturer already has an active assignment for the offering.")
            a=TeachingAssignment.objects.create(module_offering=offering,lecturer=lecturer,responsibility_code=v["responsibility_code"])
            body={"data":assignment_data(a)}
            AuditEvent.objects.create(actor=request.user,action_code="teaching_assignment_created",target_type="teaching_assignment",target_id=str(a.pk))
            record_idem(request,key,digest,body,201)
            return Response(body,status=201)
    try:
        offering=ModuleOffering.objects.get(pk=offering_id)
    except (ModuleOffering.DoesNotExist,ValueError,TypeError):
        raise NotFound("Module offering not found.") from None
    rows=offering.teaching_assignments.select_related("module_offering","lecturer").order_by("-assigned_at","id")
    if getattr(request.user,"active_role",None)=="lecturer":
        rows=rows.filter(lecturer=request.user.lecturer_profile)
    q=PageQuery(data=request.query_params)
    q.is_valid(raise_exception=True)
    search=q.validated_data.get("search","").strip()
    if search:
        rows=rows.filter(Q(lecturer__user__email__icontains=search)|Q(lecturer__user__display_name__icontains=search))
    return paged(request,rows,assignment_data,q)


@api_view(["POST"])
@permission_classes([Phase06RolePermission])
def end_assignment(request, assignment_id):
    s=ReasonWrite(data=request.data)
    s.is_valid(raise_exception=True)
    raw=request.headers.get("If-Match","").strip()
    if raw!='"1"':
        raise Conflict("if_match_required","A quoted assignment revision of 1 is required.")
    with transaction.atomic():
        try:
            assignment=TeachingAssignment.objects.select_for_update().get(pk=assignment_id)
        except (TeachingAssignment.DoesNotExist,ValueError,TypeError):
            raise NotFound("Teaching assignment not found.") from None
        replay=idem(request,s.validated_data)
        if isinstance(replay,Response):
            return replay
        key,digest=replay
        if assignment.ended_at:
            raise Conflict("revision_conflict","The assignment has already ended.")
        assignment.ended_at=timezone.now()
        assignment.save(update_fields=["ended_at"])
        AuditEvent.objects.create(actor=request.user,action_code="teaching_assignment_ended",target_type="teaching_assignment",target_id=str(assignment.pk),metadata={"reason":s.validated_data["reason"]})
        body={"data":assignment_data(assignment)}
        record_idem(request,key,digest,body,200)
        return Response(body)


@api_view(["GET"])
@permission_classes([Phase06RolePermission])
def directory(request, kind):
    from django.db.models import Prefetch

    from accounts.api import account_data
    from accounts.models import RoleAssignment

    query = PageQuery(data=request.query_params)
    query.is_valid(raise_exception=True)
    model = StudentProfile if kind == "student" else LecturerProfile
    roles = RoleAssignment.objects.filter(active=True).order_by("role")
    rows = model.objects.select_related("user").prefetch_related(
        Prefetch("user__role_assignments", queryset=roles, to_attr="directory_roles")
    ).order_by("user__display_name", "id")
    search = query.validated_data.get("search", "").strip()
    if search:
        rows = rows.filter(Q(user__email__icontains=search) | Q(user__display_name__icontains=search))

    def serialize(profile):
        return {"id": str(profile.pk), "profile_state": profile.profile_state,
                "account": account_data(profile.user)}

    return paged(request, rows, serialize, query)
